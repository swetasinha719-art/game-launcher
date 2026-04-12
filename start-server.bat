@echo off
echo Starting Game Launcher Server...
echo.
powershell -ExecutionPolicy Bypass -File "%~dp0start-server.ps1"
echo.
echo Press any key to exit...
pause > nul