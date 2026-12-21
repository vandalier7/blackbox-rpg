@echo off
setlocal
where py >nul 2>&1
if errorlevel 1 (
    python "%~dp0wav_fx.py"
) else (
    py -3 "%~dp0wav_fx.py"
)
set "result=%errorlevel%"
pause
exit /b %result%
