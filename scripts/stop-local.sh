#!/bin/zsh
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
for f in "$ROOT/work/backend.pid" "$ROOT/work/frontend.pid"; do if [ -f "$f" ]; then pid=$(cat "$f"); kill "$pid" 2>/dev/null || true; rm -f "$f"; fi; done

# Clean up an older MailScope process if its pid file was deleted or stale.
# Only this project's server commands are eligible for termination.
for port in 8000 3000; do
  for pid in $(lsof -tiTCP:"$port" -sTCP:LISTEN 2>/dev/null || true); do
    command_line="$(ps -p "$pid" -o command= 2>/dev/null || true)"
    case "$command_line" in
      *"backend/server.py"*|*"http.server 3000"*) kill "$pid" 2>/dev/null || true ;;
    esac
  done
done
sleep 1
echo "MailScope local services stopped."
