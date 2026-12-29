@echo off
cd /d "%~dp0"
set "PY=python"
where python >nul 2>nul || set "PY=py"
set "kind="
set /p "kind=Mobile (m) or PC (p)? "
if /i "%kind%"=="m" (
    %PY% realtime.py mobile
) else (
    %PY% realtime.py
)
if errorlevel 1 pause
