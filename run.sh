#!/usr/bin/env bash
# Inicia o Radar de IA e Tecnologia em http://localhost:8000 (macOS / Linux)
set -e
cd "$(dirname "$0")"
if [ ! -d .venv ]; then
  python3 -m venv .venv
fi
source .venv/bin/activate
pip install -q -r requirements.txt
PORT="${PORT:-8000}"
echo "Abra http://localhost:$PORT no navegador (Ctrl+C para parar)"
( sleep 2; command -v open >/dev/null && open "http://localhost:$PORT" ) &
exec uvicorn app.main:app --host 127.0.0.1 --port "$PORT"
