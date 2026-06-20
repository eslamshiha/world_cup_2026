@echo off
cd /d "%~dp0"
for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":8505" ^| findstr "LISTENING"') do taskkill /F /PID %%a >nul 2>nul
python -m streamlit run Dash.py --server.port 8505 --server.address 127.0.0.1 --server.headless true --browser.gatherUsageStats false
