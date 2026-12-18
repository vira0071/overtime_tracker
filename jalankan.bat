@echo off
cd /d "%~dp0"
echo ==========================================
echo       OVERTIME TRACKER - MENJALANKAN
echo ==========================================
where python >nul 2>nul
if errorlevel 1 (
  echo Python belum terpasang. Instal Python 3.10 atau lebih baru.
  pause
  exit /b
)
if not exist .venv (
  python -m venv .venv
)
call .venv\Scripts\activate
python -m pip install -r requirements.txt
start "" http://127.0.0.1:8000
python main.py
pause
