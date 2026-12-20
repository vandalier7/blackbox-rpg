@echo off
rem Builds ClestAndPine.exe (a folder: dist\ClestAndPine\) with PyInstaller.
rem Run this on Windows. The result runs without Python installed.
cd /d "%~dp0"
set "PY=python"
where python >nul 2>nul || set "PY=py"

echo Installing build tools (pyinstaller, pygame for sound)...
%PY% -m pip install --upgrade pyinstaller pygame
if errorlevel 1 (
    echo pip failed. Check the messages above.
    pause
    exit /b 1
)

echo.
echo Building...
%PY% -m PyInstaller --noconfirm --clean --onedir --name ClestAndPine ^
    --hidden-import enchanting ^
    --collect-submodules testcontent ^
    --add-data "images;images" ^
    --add-data "music;music" ^
    --add-data "ambience;ambience" ^
    --add-data "sounds;sounds" ^
    main.py
if errorlevel 1 (
    echo Build failed. Check the messages above.
    pause
    exit /b 1
)

echo.
echo Done: dist\ClestAndPine\ClestAndPine.exe
echo Share the whole dist\ClestAndPine folder, not just the exe.
echo Saves are kept in dist\ClestAndPine\saves.
pause
