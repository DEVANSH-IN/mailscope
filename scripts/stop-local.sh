#!/bin/zsh
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
for f in "$ROOT/work/backend.pid" "$ROOT/work/frontend.pid"; do if [ -f "$f" ]; then pid=$(cat "$f"); kill "$pid" 2>/dev/null || true; rm -f "$f"; fi; done
echo "MailScope local services stopped (only recorded processes)."
