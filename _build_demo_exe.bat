@echo off
rem Builds ClestAndPineDemo.exe (a folder: dist\ClestAndPineDemo\) with PyInstaller.
rem This is demo.py, the game in its own window. _build_exe.bat builds main.py,
rem the terminal game. Run this on Windows. The result runs without Python installed.
setlocal
cd /d "%~dp0"
set "PY=python"
where python >nul 2>nul || set "PY=py"
set "NAME=ClestAndPineDemo"
set "OUT=dist\%NAME%"
set "NEW=dist\_demo_new"

echo Checking build tools...
%PY% -c "import PyInstaller" >nul 2>nul || %PY% -m pip install pyinstaller
if errorlevel 1 goto pipfailed
%PY% -c "import pygame" >nul 2>nul || %PY% -m pip install pygame
if errorlevel 1 goto pipfailed

echo.
echo Building...
rem Built in a folder of its own first: a failed build leaves the last good one
rem alone, and the saves next to the exe are never touched.
%PY% -m PyInstaller --noconfirm --clean --distpath "%NEW%" %NAME%.spec
if errorlevel 1 goto buildfailed
if not exist "%NEW%\%NAME%\%NAME%.exe" goto buildfailed

if not exist "%OUT%" mkdir "%OUT%"
if exist "%OUT%\%NAME%.exe" del /q "%OUT%\%NAME%.exe" 2>nul
if exist "%OUT%\%NAME%.exe" goto inuse
if exist "%OUT%\_internal" rmdir /s /q "%OUT%\_internal" 2>nul
if exist "%OUT%\_internal" goto inuse
move "%NEW%\%NAME%\_internal" "%OUT%\_internal" >nul
if errorlevel 1 goto inuse
move "%NEW%\%NAME%\%NAME%.exe" "%OUT%\%NAME%.exe" >nul
if errorlevel 1 goto inuse
rmdir /s /q "%NEW%"

echo.
echo Done: %OUT%\%NAME%.exe
echo Share the whole %OUT% folder, not just the exe.
echo Saves are kept in %OUT%\saves. Building again keeps them.
echo Leave that saves folder out if you share the game.
pause
exit /b 0

:pipfailed
echo pip failed. Check the messages above.
pause
exit /b 1

:buildfailed
echo Build failed. Check the messages above.
pause
exit /b 1

:inuse
echo.
echo Couldn't replace the old build. Close the game if it is running,
echo then run this again. Your saves were not touched.
pause
exit /b 1
