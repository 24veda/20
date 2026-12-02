@echo off
cd /d "%~dp0gs_backend"
echo Starting GRAMSURAKSHA on http://localhost:8000  (Ctrl+C to stop)
python gs_stdlib_server.py 8000
pause
