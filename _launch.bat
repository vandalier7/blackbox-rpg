
@echo off
cd /d "%~dp0"
set "PY=python"
where python >nul 2>nul || set "PY=py"

:ask
echo.
set "choice="
set /p "choice=Demo (d), Game (g), Test build (t), Pull updates (p), or Quit (q)? "
if /i "%choice%"=="d" goto demo
if /i "%choice%"=="g" goto game
if /i "%choice%"=="t" goto test
if /i "%choice%"=="p" goto pull
if /i "%choice%"=="q" exit /b
echo Type d, g, t, p or q.
goto ask

:pull
echo.
echo Pulling latest updates...
git pull --ff-only
if errorlevel 1 (
    echo Pull failed. Check the Git output above.
) else (
    echo Repository is up to date.
)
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

:test
if not exist "testing.py" (
    echo testing.py not found.
    goto ask
)
%PY% testing.py
goto ask
