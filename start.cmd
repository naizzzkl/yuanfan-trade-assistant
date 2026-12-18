@echo off
cd /d "%~dp0"
if not exist dist\app.js (
  call npm.cmd ci --no-audit --no-fund || exit /b 1
  call npm.cmd run build || exit /b 1
)
..\learning_notes\langflow_from_zero\lesson_03\.venv\Scripts\python.exe -X utf8 local.py
if errorlevel 1 pause
