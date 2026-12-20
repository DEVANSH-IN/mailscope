#!/bin/zsh
set -e
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
mkdir -p "$ROOT/work/logs"
if lsof -tiTCP:8000 -sTCP:LISTEN >/dev/null 2>&1; then echo "Port 8000 is already in use; not changing that process."; else (cd "$ROOT" && python3 backend/server.py > work/logs/backend.log 2>&1 & echo $! > work/backend.pid); fi
if lsof -tiTCP:3000 -sTCP:LISTEN >/dev/null 2>&1; then echo "Port 3000 is already in use; not changing that process."; else (cd "$ROOT/frontend" && python3 -m http.server 3000 > "$ROOT/work/logs/frontend.log" 2>&1 & echo $! > "$ROOT/work/frontend.pid"); fi
sleep 1
echo "MailScope frontend: http://localhost:3000"
echo "MailScope API:      http://localhost:8000"
echo "Swagger summary:    http://localhost:8000/docs"
