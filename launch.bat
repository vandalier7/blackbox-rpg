@echo off
cd /d "%~dp0"
set "PY=python"
where python >nul 2>nul || set "PY=py"

:ask
echo.
set "choice="
set /p "choice=Launch demo (d), game (g), or quit (q)? "
if /i "%choice%"=="d" goto demo
if /i "%choice%"=="g" goto game
if /i "%choice%"=="q" exit /b
echo Type d, g or q.
goto ask

:demo
if not exist "demo.py" (
    echo demo.py not found.
    goto ask
)
%PY% demo.py
goto ask

:game
if not exist "main.py" (
    echo The game is not available yet ^(main.py not found^).
    goto ask
)
%PY% main.py
goto ask
