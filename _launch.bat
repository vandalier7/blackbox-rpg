
@echo off
cd /d "%~dp0"
set "PY=python"
where python >nul 2>nul || set "PY=py"

:ask
echo.
set "choice="
set /p "choice=Demo (d), Game (g), Test build (t), Real-time fight (r), Item editor (i), Quest editor (e), Find images (f), Pull updates (p), or Quit (q)? "
if /i "%choice%"=="d" goto demo
if /i "%choice%"=="g" goto game
if /i "%choice%"=="t" goto test
if /i "%choice%"=="r" goto realtime
if /i "%choice%"=="i" goto items
if /i "%choice%"=="e" goto quests
if /i "%choice%"=="f" goto find
if /i "%choice%"=="p" goto pull
if /i "%choice%"=="q" exit /b
echo Type d, g, t, r, i, e, f, p or q.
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

:realtime
if not exist "realtime.py" (
    echo realtime.py not found.
    goto ask
)
set "kind="
set /p "kind=Mobile (m) or PC (p)? "
if /i "%kind%"=="m" (
    %PY% realtime.py mobile
) else (
    %PY% realtime.py
)
goto ask

:items
if not exist "item_editor.py" (
    echo item_editor.py not found.
    goto ask
)
%PY% item_editor.py
goto ask

:quests
if not exist "quest_editor.py" (
    echo quest_editor.py not found.
    goto ask
)
%PY% quest_editor.py
goto ask

:find
if not exist "image_search.py" (
    echo image_search.py not found.
    goto ask
)
%PY% image_search.py
goto ask
