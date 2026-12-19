@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  py -3.12 -m venv .venv || goto :failed
)
if not exist ".venv\deps-ok" (
  .venv\Scripts\python.exe -m pip install -r requirements.txt || goto :failed
  echo installed > .venv\deps-ok
)
if not exist "frontend\dist\index.html" (
  pushd frontend
  call npm ci && call npm run build
  if errorlevel 1 (popd & goto :failed)
  popd
)
.venv\Scripts\python.exe scripts\launch.py
if errorlevel 1 goto :failed
exit /b 0
:failed
echo Installation or startup failed. Check the messages above and README.md.
pause
exit /b 1

