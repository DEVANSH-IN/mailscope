#!/usr/bin/env python3
"""Dependency-light MailScope local API for development demonstrations."""
import csv, hashlib, io, json, os, re, socket, time, uuid
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse
from urllib.request import Request, urlopen

HOST=os.getenv('MAILSCOPE_HOST','127.0.0.1'); PORT=int(os.getenv('MAILSCOPE_PORT','8000')); STORE={}
EMAIL_RE=re.compile(r'^[^@\s]+@[^@\s]+\.[^@\s]+$')
def now(): return datetime.now(timezone.utc).isoformat().replace('+00:00','Z')
def fetch_json(url, headers=None):
    try:
        req=Request(url,headers={'User-Agent':'MailScope-local/0.1',**(headers or {})})
        with urlopen(req,timeout=4) as r: return json.loads(r.read().decode()),None
    except Exception as e: return None,str(e)
def investigate(email,sources):
    email=email.strip().lower(); domain=email.split('@',1)[1]; evidence=[]; runs=[]; results={}; created=now()
    def run(name,category,fn):
        started=time.monotonic()
        try: result=fn(); status=result.pop('_status','complete')
        except Exception as e: result={'message':str(e)}; status='error'
        runs.append({'source':name,'category':category,'status':status,'duration_ms':round((time.monotonic()-started)*1000),'retrieved_at':now()})
        evidence.extend(result.pop('evidence',[])); return result
    if 'dns' in sources:
        def dns():
            try:
                addresses=sorted(set(socket.gethostbyname_ex(domain)[2]))
                return {'domain':domain,'addresses':addresses,'mx':'DNS resolution available; MX lookup requires dnspython in production.','spf':'Not evaluated in local mode','dmarc':'Not evaluated in local mode','_status':'complete','evidence':[{'type':'domain_resolution','value':', '.join(addresses),'url':'https://'+domain,'confidence':'high','method':'DNS A record resolution'}]}
            except Exception as e: return {'domain':domain,'message':f'No DNS resolution: {e}','_status':'no_result'}
        results['dns']=run('DNS & MX','domain',dns)
    if 'gravatar' in sources:
        def gravatar():
            h=hashlib.md5(email.encode()).hexdigest(); _,err=fetch_json(f'https://gravatar.com/{h}.json')
            if not err: return {'hash':h,'profile_url':f'https://gravatar.com/{h}','avatar_url':f'https://www.gravatar.com/avatar/{h}?d=404','_status':'complete','evidence':[{'type':'public_profile','value':'Public Gravatar profile found','url':f'https://gravatar.com/{h}','confidence':'medium','method':'Gravatar email hash'}]}
            return {'hash':h,'profile_url':f'https://gravatar.com/{h}','message':'No public Gravatar profile returned or network unavailable.','_status':'no_result'}
        results['gravatar']=run('Gravatar','profile',gravatar)
    if 'github' in sources:
        def github():
            data,err=fetch_json('https://api.github.com/search/commits?q='+email,{'Accept':'application/vnd.github+json'})
            if err: return {'message':'GitHub public API unavailable in local environment.','detail':err,'_status':'unavailable'}
            count=data.get('total_count',0); items=data.get('items',[])[:5]
            return {'matches':count,'items':[{'message':i.get('commit',{}).get('message','').splitlines()[0],'url':i.get('html_url'),'repository':i.get('repository',{}).get('full_name')} for i in items],'_status':'complete' if count else 'no_result','evidence':[{'type':'commit_observation','value':f'{count} public commit observations','url':'https://github.com/search?q='+email,'confidence':'low','method':'Public commit author email search'}] if count else []}
        results['github']=run('GitHub','public activity',github)
    if 'rdap' in sources:
        def rdap():
            data,err=fetch_json(f'https://rdap.org/domain/{domain}')
            if err: return {'message':'RDAP unavailable in local environment.','detail':err,'_status':'unavailable'}
            return {'handle':data.get('handle'),'ldh_name':data.get('ldhName',domain),'status':data.get('status',[]),'_status':'complete','evidence':[{'type':'domain_registration','value':data.get('ldhName',domain),'url':f'https://rdap.org/domain/{domain}','confidence':'high','method':'RDAP domain lookup'}]}
        results['rdap']=run('RDAP','domain registration',rdap)
    return {'id':str(uuid.uuid4()),'email':email,'domain':domain,'created_at':created,'completed_at':now(),'status':'complete','sources':results,'source_runs':runs,'evidence':evidence,'metrics':{'coverage':round(sum(1 for r in runs if r['status']=='complete')/max(len(runs),1)*100),'evidence_confidence':'moderate' if evidence else 'none','domain_health':'observed'},'notice':'Public observations are not proof of identity. Commit email matches can be spoofed or outdated.'}
class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def send_json(self,status,data):
        raw=json.dumps(data).encode(); self.send_response(status); self.send_header('Content-Type','application/json'); self.send_header('Content-Length',str(len(raw))); self.send_header('Access-Control-Allow-Origin','*'); self.end_headers(); self.wfile.write(raw)
    def send_csv(self, data):
        raw=data.encode(); self.send_response(200); self.send_header('Content-Type','text/csv; charset=utf-8'); self.send_header('Content-Disposition','attachment; filename="mailscope-report.csv"'); self.send_header('Content-Length',str(len(raw))); self.send_header('Access-Control-Allow-Origin','*'); self.end_headers(); self.wfile.write(raw)
    def do_OPTIONS(self): self.send_response(204); self.send_header('Access-Control-Allow-Origin','*'); self.send_header('Access-Control-Allow-Headers','Content-Type'); self.send_header('Access-Control-Allow-Methods','GET,POST,OPTIONS'); self.end_headers()
    def do_GET(self):
        path=urlparse(self.path).path
        if path=='/api/v1/health': return self.send_json(200,{'status':'ok','service':'mailscope-api','mode':'local','time':now()})
        if path=='/api/v1/investigations': return self.send_json(200,{'items':list(STORE.values())[::-1],'total':len(STORE)})
        if path=='/docs': return self.send_json(200,{'service':'MailScope API','openapi':'/openapi.json','endpoints':['POST /api/v1/investigations','GET /api/v1/investigations','GET /api/v1/health','GET /api/v1/investigations/{id}/report.csv']})
        if path=='/api/v1/integrations/github': return self.send_json(200,{'provider':'github','mode':'public-commit-search','authorized_account_configured':bool(os.getenv('GITHUB_TOKEN')),'message':'Add GITHUB_TOKEN only for owner-authorized account details; public commit search does not require it.'})
        if path=='/openapi.json': return self.send_json(200,{'openapi':'3.0.0','info':{'title':'MailScope API','version':'0.1.0'},'paths':{'/api/v1/investigations':{'post':{},'get':{}},'/api/v1/health':{'get':{}}}})
        if path.startswith('/api/v1/investigations/'):
            parts=path.split('/'); item=STORE.get(parts[4])
            if not item: return self.send_json(404,{'error':'Investigation not found'})
            if len(parts)>5 and parts[5]=='report.csv':
                out=io.StringIO(); writer=csv.writer(out); writer.writerow(['source','category','status','retrieved_at','duration_ms']); writer.writerows([[r['source'],r['category'],r['status'],r['retrieved_at'],r['duration_ms']] for r in item['source_runs']]); writer.writerow([]); writer.writerow(['evidence_type','value','source_url','confidence','association_method']); writer.writerows([[e['type'],e['value'],e['url'],e['confidence'],e['method']] for e in item['evidence']]); return self.send_csv(out.getvalue())
            return self.send_json(200,item)
        return self.send_json(404,{'error':'Not found'})
    def do_POST(self):
        if urlparse(self.path).path!='/api/v1/investigations': return self.send_json(404,{'error':'Not found'})
        try: body=json.loads(self.rfile.read(int(self.headers.get('Content-Length','0')) or 0))
        except Exception: return self.send_json(400,{'error':'Invalid JSON'})
        email=body.get('email','').strip().lower()
        if not EMAIL_RE.match(email): return self.send_json(422,{'error':'Enter a valid email address.'})
        item=investigate(email,body.get('sources') or ['dns','gravatar','github','rdap']); STORE[item['id']]=item; return self.send_json(201,item)
if __name__=='__main__':
    print(f'MailScope API listening on http://{HOST}:{PORT}',flush=True); ThreadingHTTPServer((HOST,PORT),Handler).serve_forever()
