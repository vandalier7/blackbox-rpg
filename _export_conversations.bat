@echo off
rem Exports every story conversation to conversations.md (overwritten each run).
rem Includes the test build side quests. Remove --test for the main story only.
cd /d "%~dp0"
where python >nul 2>nul && (python export_conversations.py --test -o conversations.md) || (py export_conversations.py --test -o conversations.md)
echo.
pause
