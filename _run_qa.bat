@echo off
rem True progression completionist QA. No cheats, no changes to live saves.
setlocal
cd /d "%~dp0"
set "PY=python"
where python >nul 2>nul || set "PY=py"
if /i "%~1"=="diagnostic" goto diagnostic
%PY% -B bots\completionist.py %*
set "RC=%ERRORLEVEL%"
echo.
echo Reports: completionist_report.txt and completionist_report.json
echo Window will stay open. Type exit to close it.
cmd /k
exit /b %RC%
:diagnostic
%PY% -B bots\qa_runner.py
set "RC=%ERRORLEVEL%"
echo.
echo Reports: qa_report.txt and qa_report.json
echo Window will stay open. Type exit to close it.
cmd /k
exit /b %RC%
