@echo off
setlocal
set "PYTHONUTF8=1"
set "runtime=%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
if exist "%runtime%" (
    "%runtime%" "%~dp0clase_windows.py" %*
) else (
    py -3.12 "%~dp0clase_windows.py" %*
)
exit /b %errorlevel%
