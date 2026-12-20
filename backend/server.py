#!/usr/bin/env python3
"""MailScope local API: persistent, parallel, evidence-first investigations."""
import csv, hashlib, io, json, os, re, socket, threading, time, uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import quote, urlencode, urlparse
from urllib.request import Request, urlopen

HOST=os.getenv('MAILSCOPE_HOST','127.0.0.1'); PORT=int(os.getenv('MAILSCOPE_PORT','8000'))
DATA_FILE=os.getenv('MAILSCOPE_DATA_FILE',os.path.join(os.path.dirname(__file__),'..','work','data','investigations.json'))
STORAGE=os.getenv('MAILSCOPE_STORAGE','json').lower(); SUPABASE_URL=os.getenv('SUPABASE_URL','').rstrip('/'); SUPABASE_KEY=os.getenv('SUPABASE_SERVICE_ROLE_KEY',''); SUPABASE_ANON_KEY=os.getenv('SUPABASE_ANON_KEY','')
EMAIL_RE=re.compile(r'^[^@\s]+@[^@\s]+\.[^@\s]+$'); STORE_LOCK=threading.Lock()
def now(): return datetime.now(timezone.utc).isoformat().replace('+00:00','Z')
def normalized_email(value): return str(value or '').strip().lower()
def load_store():
    try:
        with open(DATA_FILE,encoding='utf-8') as handle: return json.load(handle)
    except (FileNotFoundError,json.JSONDecodeError): return {}
def save_store(store):
    os.makedirs(os.path.dirname(DATA_FILE),exist_ok=True); temp=DATA_FILE+'.tmp'
    with open(temp,'w',encoding='utf-8') as handle: json.dump(store,handle,indent=2)
    os.replace(temp,DATA_FILE)
def hosted_storage(): return STORAGE=='supabase' and bool(SUPABASE_URL and SUPABASE_KEY)
def supabase_request(method,path,payload=None,query=None):
    url=f'{SUPABASE_URL}/rest/v1/{path}'
    if query: url += '?' + urlencode(query)
    raw=json.dumps(payload).encode() if payload is not None else None
    req=Request(url,data=raw,method=method,headers={'apikey':SUPABASE_KEY,'Authorization':f'Bearer {SUPABASE_KEY}','Content-Type':'application/json','Prefer':'return=representation'})
    with urlopen(req,timeout=8) as response: return json.loads(response.read().decode() or '[]')
def supabase_user(token):
    if not token or not SUPABASE_URL or not SUPABASE_ANON_KEY:return None
    try:
        req=Request(f'{SUPABASE_URL}/auth/v1/user',headers={'apikey':SUPABASE_ANON_KEY,'Authorization':f'Bearer {token}'})
        with urlopen(req,timeout=6) as response:return json.loads(response.read().decode())
    except Exception:return None
def hosted_items(user_id=None):
    query={'select':'*','deleted_at':'is.null','order':'created_at.desc'}
    if user_id:query['workspace_id']=f'eq.{user_id}'
    rows=supabase_request('GET','investigations',query=query)
    items=[]
    for row in rows:
        runs=supabase_request('GET','source_runs',query={'select':'*','investigation_id':f'eq.{row["id"]}','order':'retrieved_at.asc'})
        evidence=supabase_request('GET','evidence',query={'select':'*','investigation_id':f'eq.{row["id"]}','order':'retrieved_at.asc'})
        source_results={run['source_key']:run.get('summary',{}) for run in runs}
        items.append({'id':row['id'],'email':row['email'],'domain':row['domain'],'created_at':row['created_at'],'completed_at':row.get('completed_at'),'status':row['status'],'sources':source_results,'source_runs':[{'source':r['source_name'],'source_key':r['source_key'],'category':r['category'],'status':r['status'],'duration_ms':r.get('duration_ms'),'retrieved_at':r['retrieved_at']} for r in runs],'evidence':[{'type':e['evidence_type'],'value':e['value'],'url':e.get('source_url'),'confidence':e['confidence'],'method':e['association_method']} for e in evidence],'metrics':row.get('metrics') or {},'notice':row['notice']})
    return items
def save_hosted(item,user_id):
    row=supabase_request('POST','investigations',{'id':item['id'],'workspace_id':user_id,'email':item['email'],'normalized_email':item['email'],'domain':item['domain'],'status':item['status'],'authorized':True,'metrics':item['metrics'],'notice':item['notice'],'created_at':item['created_at'],'completed_at':item['completed_at']})
    for run in item['source_runs']:
        summary=item['sources'].get(run['source_key'],{})
        supabase_request('POST','source_runs',{'investigation_id':item['id'],'source_key':run['source_key'],'source_name':run['source'],'category':run['category'],'status':run['status'],'duration_ms':run['duration_ms'],'retrieved_at':run['retrieved_at'],'summary':summary})
    for ev in item['evidence']:
        supabase_request('POST','evidence',{'investigation_id':item['id'],'evidence_type':ev['type'],'value':ev['value'],'source_url':ev.get('url'),'confidence':ev['confidence'],'association_method':ev['method']})
    return item
def fetch_json(url,headers=None):
    try:
        req=Request(url,headers={'User-Agent':'MailScope-local/0.2',**(headers or {})})
        with urlopen(req,timeout=4) as response: return json.loads(response.read().decode()),None
    except Exception as exc: return None,str(exc)
def provider_dns(domain):
    try:
        addresses=sorted(set(socket.gethostbyname_ex(domain)[2]))
        return {'domain':domain,'addresses':addresses,'mx':'DNS A resolution available; full MX/SPF/DMARC requires dnspython in production.','spf':'Not evaluated in local mode','dmarc':'Not evaluated in local mode','_status':'complete','evidence':[{'type':'domain_resolution','value':', '.join(addresses),'url':'https://'+domain,'confidence':'high','method':'DNS A record resolution'}]}
    except Exception as exc: return {'domain':domain,'message':f'No DNS resolution: {exc}','_status':'no_result'}
def provider_gravatar(email):
    digest=hashlib.sha256(normalized_email(email).encode()).hexdigest(); data,err=fetch_json(f'https://gravatar.com/{digest}.json')
    if not err:
        entry=(data.get('entry') or [{}])[0] if isinstance(data,dict) else {}
        profile={'name':entry.get('displayName') or entry.get('name',{}).get('formatted'),'location':entry.get('currentLocation'),'profile_url':entry.get('profileUrl') or f'https://gravatar.com/{digest}','photo':entry.get('thumbnailUrl') or f'https://www.gravatar.com/avatar/{digest}?d=404','urls':[u.get('value') for u in entry.get('urls',[]) if u.get('value')]}
        return {'hash':digest,'profile_url':profile['profile_url'],'avatar_url':profile['photo'],'profile':profile,'_status':'complete','evidence':[{'type':'public_profile','value':'Public Gravatar profile found','url':profile['profile_url'],'confidence':'medium','method':'Gravatar email hash'}]}
    return {'hash':digest,'profile_url':f'https://gravatar.com/{digest}','message':'No public Gravatar profile returned or network unavailable.','_status':'no_result'}
def provider_github(email):
    token=os.getenv('GITHUB_TOKEN','')
    if token:
        headers={'Accept':'application/vnd.github+json','Authorization':f'Bearer {token}'}
        profile,profile_err=fetch_json('https://api.github.com/user',headers)
        owned_emails,email_err=fetch_json('https://api.github.com/user/emails',headers)
        verified={normalized_email(x.get('email')) for x in (owned_emails or []) if x.get('verified')}
        if not profile_err and not email_err and email in verified:
            item={'message':profile.get('bio') or 'Owner-authorized GitHub profile','url':profile.get('html_url'),'repository':None,'username':profile.get('login'),'avatar_url':profile.get('avatar_url'),'name':profile.get('name'),'date':profile.get('created_at'),'location':profile.get('location'),'company':profile.get('company'),'followers':profile.get('followers'),'following':profile.get('following'),'public_repos':profile.get('public_repos'),'website':profile.get('blog')}
            return {'matches':1,'authorized_profile':True,'items':[item],'profile':item,'_status':'complete','evidence':[{'type':'authorized_profile','value':f'Owner-authorized GitHub profile: {profile.get("login") or "account"}','url':profile.get('html_url'),'confidence':'high','method':'GitHub OAuth/token plus verified account email'}]}
    candidates=[email]
    local,domain=email.split('@',1)
    if domain in ('gmail.com','googlemail.com'):
        base=local.split('+',1)[0]
        for candidate in (base.replace('.',''),base):
            normalized=normalized_email(candidate+'@'+domain)
            if normalized not in candidates:candidates.append(normalized)
    headers={'Accept':'application/vnd.github+json'}
    if token:headers['Authorization']=f'Bearer {token}'
    shaped=[]; seen=set(); total=0
    for candidate in candidates:
        data,err=fetch_json('https://api.github.com/search/commits?q='+quote(candidate,safe=''),headers)
        if err:
            if not shaped:return {'message':'GitHub public API unavailable in local environment.','detail':err,'_status':'unavailable'}
            continue
        total=max(total,data.get('total_count',0))
        for i in data.get('items',[])[:8]:
            key=i.get('sha') or i.get('html_url')
            if key in seen:continue
            seen.add(key); commit=i.get('commit',{}); author=i.get('author') or {}
            shaped.append({'message':commit.get('message','').splitlines()[0],'url':i.get('html_url'),'repository':i.get('repository',{}).get('full_name'),'username':author.get('login'),'avatar_url':author.get('avatar_url'),'name':commit.get('author',{}).get('name'),'date':commit.get('author',{}).get('date'),'matched_email':candidate})
    if shaped:
        return {'matches':len(shaped),'items':shaped[:8],'searched_emails':candidates,'_status':'complete','evidence':[{'type':'commit_observation','value':f'{len(shaped)} public commit observations','url':'https://github.com/search?q='+quote(email,safe=''),'confidence':'low','method':'Public commit author email search, including Gmail alias variants'}]}
    message='No public GitHub commit match for this address.'
    if token:message+=' A GitHub token is configured, but it only authorizes the token owner; it cannot reveal another account’s private email association.'
    return {'matches':0,'items':[],'searched_emails':candidates,'message':message,'_status':'no_result','evidence':[]}
def provider_rdap(domain):
    data,err=fetch_json(f'https://rdap.org/domain/{domain}')
    if err:return {'message':'RDAP unavailable in local environment.','detail':err,'_status':'unavailable'}
    return {'handle':data.get('handle'),'ldh_name':data.get('ldhName',domain),'status':data.get('status',[]),'_status':'complete','evidence':[{'type':'domain_registration','value':data.get('ldhName',domain),'url':f'https://rdap.org/domain/{domain}','confidence':'high','method':'RDAP domain lookup'}]}
def provider_breaches(email):
    key=os.getenv('HIBP_API_KEY','')
    if not key:return {'message':'HIBP_API_KEY is not configured.','_status':'requires_provider'}
    data,err=fetch_json('https://haveibeenpwned.com/api/v3/breachedaccount/'+quote(normalized_email(email),safe=''),{'hibp-api-key':key,'user-agent':'MailScope-local/0.3'})
    if err:
        if 'HTTP Error 404' in err:return {'breaches':[],'_status':'no_result'}
        return {'message':'Exposure provider unavailable.','detail':err,'_status':'unavailable'}
    breaches=[{'name':x.get('Name'),'title':x.get('Title'),'domain':x.get('Domain'),'date':x.get('BreachDate'),'data_classes':x.get('DataClasses',[])} for x in (data or [])]
    return {'breaches':breaches,'_status':'complete' if breaches else 'no_result','evidence':[{'type':'breach_observation','value':f'{len(breaches)} exposure records returned','url':'https://haveibeenpwned.com/','confidence':'high','method':'Have I Been Pwned Breach Account API'}] if breaches else []}
def provider_xposedornot(email):
    data,err=fetch_json('https://api.xposedornot.com/v1/check-email/'+quote(normalized_email(email),safe=''))
    if err:
        if 'HTTP Error 404' in err:return {'breaches':[],'_status':'no_result'}
        return {'message':'XposedOrNot unavailable or rate-limited.','detail':err,'_status':'unavailable'}
    raw=data.get('breaches') or data.get('exposedBreaches') or data.get('Breaches') or []
    if isinstance(raw,dict):raw=raw.get('breaches') or raw.get('data') or []
    breaches=[{'name':x if isinstance(x,str) else x.get('breachID') or x.get('name') or x.get('Name'),'title':x if isinstance(x,str) else x.get('title') or x.get('Title'),'date':None,'data_classes':[]} for x in raw]
    return {'breaches':breaches,'_status':'complete' if breaches else 'no_result','evidence':[{'type':'breach_observation','value':f'{len(breaches)} exposure records returned','url':'https://xposedornot.com/','confidence':'medium','method':'XposedOrNot public breach API'}] if breaches else []}
PROVIDERS={'dns':('DNS & MX','domain',provider_dns),'gravatar':('Gravatar','profile',provider_gravatar),'github':('GitHub','public activity',provider_github),'rdap':('RDAP','domain registration',provider_rdap),'breaches':('Exposure records','breach exposure',provider_breaches),'xposed':('XposedOrNot','breach exposure',provider_xposedornot)}
PROVIDER_CATALOG=[
    {'key':'github','name':'GitHub','mode':'public + owner-authorized','status':'ready','credential':'GITHUB_TOKEN for the owner profile'},
    {'key':'gravatar','name':'Gravatar','mode':'public','status':'ready','credential':'none'},
    {'key':'dns','name':'DNS / MX','mode':'public','status':'ready','credential':'none'},
    {'key':'rdap','name':'RDAP','mode':'public','status':'ready','credential':'none'},
    {'key':'google','name':'Google','mode':'owner-authorized OAuth','status':'planned','credential':'Google OAuth provider'},
    {'key':'microsoft','name':'Microsoft','mode':'owner-authorized OAuth','status':'planned','credential':'Microsoft Graph OAuth'},
    {'key':'linkedin','name':'LinkedIn','mode':'official/partner API','status':'requires-provider','credential':'LinkedIn API approval'},
    {'key':'adobe','name':'Adobe','mode':'licensed enrichment','status':'requires-provider','credential':'licensed data provider'},
    {'key':'breaches','name':'Exposure records','mode':'licensed/consented API','status':'ready' if os.getenv('HIBP_API_KEY') else 'requires-provider','credential':'HIBP_API_KEY or equivalent API key'},
    {'key':'xposed','name':'XposedOrNot','mode':'public breach API','status':'ready','credential':'none; respect public rate limits'},
]
def investigate(email,source_names,user_id=None):
    email=normalized_email(email); domain=email.split('@',1)[1]; created=now(); results={}; runs=[]; evidence=[]; jobs={}
    with ThreadPoolExecutor(max_workers=min(4,len(source_names) or 1)) as pool:
        for source in source_names:
            if source in PROVIDERS:
                name,category,fn=PROVIDERS[source]; target=domain if source in ('dns','rdap') else email; jobs[pool.submit(fn,target)]=(source,name,category,time.monotonic())
        for future in as_completed(jobs):
            source,name,category,started=jobs[future]
            try: result=future.result(); status=result.pop('_status','complete')
            except Exception as exc: result={'message':str(exc)}; status='error'
            runs.append({'source':name,'source_key':source,'category':category,'status':status,'duration_ms':round((time.monotonic()-started)*1000),'retrieved_at':now()}); evidence.extend(result.pop('evidence',[])); results[source]=result
    runs.sort(key=lambda item:item['source_key'])
    item={'id':str(uuid.uuid4()),'email':email,'domain':domain,'created_at':created,'completed_at':now(),'status':'complete','sources':results,'source_runs':runs,'evidence':evidence,'metrics':{'coverage':round(sum(1 for r in runs if r['status']=='complete')/max(len(runs),1)*100),'evidence_confidence':'moderate' if evidence else 'none','domain_health':'observed'},'notice':'Public observations are not proof of identity. Commit email matches can be spoofed or outdated.'}
    with STORE_LOCK:
        if hosted_storage(): save_hosted(item,user_id)
        else: store=load_store(); store[item['id']]=item; save_store(store)
    return item
class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def send_json(self,status,data):
        raw=json.dumps(data).encode(); self.send_response(status); self.send_header('Content-Type','application/json'); self.send_header('Content-Length',str(len(raw))); self.send_header('Access-Control-Allow-Origin','*'); self.end_headers(); self.wfile.write(raw)
    def send_csv(self,data):
        raw=data.encode(); self.send_response(200); self.send_header('Content-Type','text/csv; charset=utf-8'); self.send_header('Content-Disposition','attachment; filename="mailscope-report.csv"'); self.send_header('Content-Length',str(len(raw))); self.send_header('Access-Control-Allow-Origin','*'); self.end_headers(); self.wfile.write(raw)
    def do_OPTIONS(self): self.send_response(204); self.send_header('Access-Control-Allow-Origin','*'); self.send_header('Access-Control-Allow-Headers','Content-Type, Authorization'); self.send_header('Access-Control-Allow-Methods','GET,POST,DELETE,OPTIONS'); self.end_headers()
    def current_user(self):
        auth=self.headers.get('Authorization',''); return supabase_user(auth[7:].strip()) if auth.lower().startswith('bearer ') else None
    def do_GET(self):
        path=urlparse(self.path).path; user=self.current_user() if hosted_storage() else None
        if hosted_storage() and path not in ('/api/v1/health','/api/v1/config') and not user:return self.send_json(401,{'error':'Sign in required for hosted investigations.'})
        items=hosted_items(user['id']) if hosted_storage() and user else list(load_store().values()); store={x['id']:x for x in items}
        if path=='/api/v1/health': return self.send_json(200,{'status':'ok','service':'mailscope-api','mode':'local','time':now(),'persistence':'supabase' if hosted_storage() else 'json'})
        if path=='/api/v1/config': return self.send_json(200,{'supabase_url':SUPABASE_URL,'supabase_configured':bool(SUPABASE_URL and SUPABASE_ANON_KEY)})
        if path=='/api/v1/providers': return self.send_json(200,{'items':PROVIDER_CATALOG,'ready':sum(1 for p in PROVIDER_CATALOG if p['status']=='ready'),'total':len(PROVIDER_CATALOG)})
        if path=='/api/v1/stats':
            return self.send_json(200,{'total_investigations':len(items),'total_evidence':sum(len(x.get('evidence',[])) for x in items),'last_coverage':items[0]['metrics']['coverage'] if items else None,'sources':{k:sum(1 for x in items for r in x.get('source_runs',[]) if r['source_key']==k and r['status']=='complete') for k in PROVIDERS}})
        if path=='/api/v1/investigations': return self.send_json(200,{'items':items,'total':len(items)})
        if path=='/api/v1/integrations/github': return self.send_json(200,{'provider':'github','mode':'public-commit-search','authorized_account_configured':bool(os.getenv('GITHUB_TOKEN')),'message':'Add GITHUB_TOKEN only for owner-authorized account details; public commit search does not require it.'})
        if path=='/api/v1/usage': return self.send_json(200,{'plan':'Free','used':len(items),'limit':25,'remaining':max(25-len(items),0)})
        if path=='/docs': return self.send_json(200,{'service':'MailScope API','openapi':'/openapi.json','endpoints':['POST /api/v1/investigations','GET /api/v1/investigations','GET /api/v1/stats','GET /api/v1/investigations/{id}/report.csv','GET /api/v1/health']})
        if path=='/openapi.json': return self.send_json(200,{'openapi':'3.0.0','info':{'title':'MailScope API','version':'0.2.0'},'paths':{'/api/v1/investigations':{'post':{},'get':{}},'/api/v1/stats':{'get':{}},'/api/v1/health':{'get':{}}}})
        if path.startswith('/api/v1/investigations/'):
            parts=path.split('/'); item=store.get(parts[4])
            if not item:return self.send_json(404,{'error':'Investigation not found'})
            if len(parts)>5 and parts[5]=='report.csv':
                out=io.StringIO(); writer=csv.writer(out); writer.writerow(['source','category','status','retrieved_at','duration_ms']); writer.writerows([[r['source'],r['category'],r['status'],r['retrieved_at'],r['duration_ms']] for r in item['source_runs']]); writer.writerow([]); writer.writerow(['evidence_type','value','source_url','confidence','association_method']); writer.writerows([[e['type'],e['value'],e['url'],e['confidence'],e['method']] for e in item['evidence']]); return self.send_csv(out.getvalue())
            if len(parts)>5 and parts[5]=='evidence': return self.send_json(200,{'items':item['evidence'],'total':len(item['evidence'])})
            if len(parts)>5 and parts[5]=='sources': return self.send_json(200,{'items':item['source_runs'],'total':len(item['source_runs'])})
            return self.send_json(200,item)
        return self.send_json(404,{'error':'Not found'})
    def do_POST(self):
        if urlparse(self.path).path!='/api/v1/investigations': return self.send_json(404,{'error':'Not found'})
        try: body=json.loads(self.rfile.read(int(self.headers.get('Content-Length','0')) or 0))
        except Exception: return self.send_json(400,{'error':'Invalid JSON'})
        email=normalized_email(body.get('email'))
        if not EMAIL_RE.match(email): return self.send_json(422,{'error':'Enter a valid email address.'})
        user=self.current_user() if hosted_storage() else None
        if hosted_storage() and not user:return self.send_json(401,{'error':'Sign in required for hosted investigations.'})
        item=investigate(email,body.get('sources') or list(PROVIDERS),user['id'] if user else None); return self.send_json(201,item)
    def do_DELETE(self):
        parts=urlparse(self.path).path.split('/')
        if len(parts)!=5 or parts[3]!='investigations': return self.send_json(404,{'error':'Not found'})
        with STORE_LOCK:
            if hosted_storage():
                user=self.current_user() if hosted_storage() else None
                if not user:return self.send_json(401,{'error':'Sign in required for hosted investigations.'})
                existing=hosted_items(user['id']); existed=next((x for x in existing if x['id']==parts[4]),None)
                if existed: supabase_request('PATCH',f'investigations?id=eq.{quote(parts[4])}',{'deleted_at':now()})
            else:
                store=load_store(); existed=store.pop(parts[4],None); save_store(store)
        return self.send_json(200,{'deleted':bool(existed)}) if existed else self.send_json(404,{'error':'Investigation not found'})
if __name__=='__main__': print(f'MailScope API listening on http://{HOST}:{PORT}',flush=True); ThreadingHTTPServer((HOST,PORT),Handler).serve_forever()
