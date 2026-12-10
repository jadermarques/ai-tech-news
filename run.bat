@echo off
REM Inicia o Radar de IA e Tecnologia em http://localhost:8000 (Windows)
cd /d %~dp0
if not exist .venv ( python -m venv .venv )
call .venv\Scripts\activate
pip install -q -r requirements.txt
start "" http://localhost:8000
uvicorn app.main:app --host 127.0.0.1 --port 8000
