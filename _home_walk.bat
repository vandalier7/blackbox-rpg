@echo off
cd /d "%~dp0"
set "PY=python"
where python >nul 2>nul || set "PY=py"
%PY% home_walk.py
if errorlevel 1 pause
