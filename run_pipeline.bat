@echo off
REM Launcher for Windows Task Scheduler. Passes any extra arguments to main.py.
REM Uses .venv\Scripts\python.exe if it exists, otherwise the "python" on PATH.
cd /d "%~dp0"
set PYTHONUTF8=1
if exist "%~dp0.venv\Scripts\python.exe" (
    "%~dp0.venv\Scripts\python.exe" "%~dp0src\main.py" %*
) else (
    python "%~dp0src\main.py" %*
)
exit /b %ERRORLEVEL%
