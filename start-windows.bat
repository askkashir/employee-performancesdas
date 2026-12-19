@echo off
REM Double-click this file on Windows to start the website.
REM The first time it takes a few minutes (it installs what the app needs).
cd /d "%~dp0"

where py >nul 2>nul
if %errorlevel%==0 (set PY=py) else (set PY=python)
%PY% --version >nul 2>nul
if errorlevel 1 (
  echo Python is not installed. Get it from https://www.python.org/downloads/
  echo During install, tick "Add Python to PATH". Then double-click this file again.
  pause
  exit /b 1
)

if not exist venv (
  echo First run: setting things up, this takes a few minutes...
  %PY% -m venv venv
  if errorlevel 1 ( echo Setup failed. & pause & exit /b 1 )
  venv\Scripts\python -m pip install --upgrade pip
  venv\Scripts\python -m pip install -r requirements.txt
  if errorlevel 1 ( echo Install failed, check your internet. & rmdir /s /q venv & pause & exit /b 1 )
)

if not exist performance.db (
  echo Loading the sample data...
  venv\Scripts\python seed.py
)

echo.
echo The website is starting. Your browser will open at http://127.0.0.1:5050
echo To STOP the website, close this window.
start "" cmd /c "timeout /t 3 >nul & start http://127.0.0.1:5050"
venv\Scripts\python app.py
pause
