#!/usr/bin/env sh
set -e

uvicorn app.main:app --host 127.0.0.1 --port 8000 &
UVICORN_PID=$!

# Wait until FastAPI responds on /health
for _ in $(seq 1 30); do
  if python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health')" >/dev/null 2>&1; then
    break
  fi
  sleep 1
done

streamlit run /app/ui/app.py \
  --server.port="${PORT:-8501}" \
  --server.address=0.0.0.0 \
  --server.headless=true

kill "$UVICORN_PID" 2>/dev/null || true