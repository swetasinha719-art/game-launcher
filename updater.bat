@echo off
echo ========================================
echo GameLauncherPro Auto Updater
echo ========================================
echo.

cd /d "%~dp0"

REM Check if updater.exe exists
if not exist "updater.exe" (
    echo ERROR: updater.exe not found!
    echo Please run build.bat first to create the updater executable.
    echo.
    pause
    exit /b 1
)

echo Checking for updates...
echo.

REM Run the updater
updater.exe

echo.
echo Update check complete.
echo.

pause