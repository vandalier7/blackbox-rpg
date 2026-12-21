@echo off
setlocal
cd /d "%~dp0..\.." || exit /b 1
set "PY=python"
where python >nul 2>nul || set "PY=py"
%PY% -B bots\spear_check.py %*
if errorlevel 1 (
    echo Spear check failed. See the error above.
    pause
    exit /b 1
)
start "" "bots\results\spear_check.txt"


