@echo off
cd /d "%~dp0backend" || exit /b 1
".venv\Scripts\python.exe" setup_whatsapp.py
pause
