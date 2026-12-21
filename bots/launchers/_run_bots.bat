@echo off
rem Runs 100 headless bots (default) through the TEST BUILD (bots\testplay.py journey).
rem Each bot plays a fresh game on its own seed, walking the areas in order,
rem fighting, levelling Pine and buying gear. Nothing is saved to your game.
rem Usage: _run_bots.bat [bots] [days]   e.g. _run_bots.bat 100 60
rem Results print here and go to bots\results\bots_report.txt and bots\results\bots_report.json.
setlocal
cd /d "%~dp0..\.." || exit /b 1
if not exist "bots\results" mkdir "bots\results"
set "PY=python"
where python >nul 2>nul || set "PY=py"

set "BOTS=100"
set "DAYS=60"
if not "%~1"=="" set "BOTS=%~1"
if not "%~2"=="" set "DAYS=%~2"

echo Running %BOTS% bots for up to %DAYS% in-game days each...
echo (progress shows below every 25 bots; e.g. _run_bots.bat 2000 100 for a big run)
echo (Ctrl+C stops early and still saves the finished bots; then answer N to see the report)
echo.
%PY% bots\testplay.py journey --bots %BOTS% --days %DAYS% --json bots\results\bots_report.json > bots\results\bots_report.txt
type bots\results\bots_report.txt
echo.
echo Saved: bots\results\bots_report.txt and bots\results\bots_report.json
pause
