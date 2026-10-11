@echo off
rem Starts the Smart Compound demo. Rebuild the app first if you changed Flutter code:
rem   cd app ^&^& flutter build web --release
cd /d "%~dp0"
if not exist "app\build\web\index.html" (
  echo Building the web app for the first time...
  pushd app
  call flutter build web --release || (popd & pause & exit /b 1)
  popd
)
python backend\demo_server\app.py
pause
