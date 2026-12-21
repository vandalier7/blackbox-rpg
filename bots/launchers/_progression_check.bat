@echo off
setlocal
cd /d "%~dp0..\.." || exit /b 1
set "PY=python"
where python >nul 2>nul || set "PY=py"
%PY% -B bots\progression_check.py %*
if errorlevel 1 (
    echo Progression check failed. See the error above.
    pause
    exit /b 1
)
start "" "bots\results\progression_check.txt"

