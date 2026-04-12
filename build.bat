@echo off
echo Building GameLauncher Pro...
echo.

cd /d "%~dp0"

echo Installing requirements...
pip install -r requirements.txt

echo.
echo Building executable with PyInstaller...
pyinstaller --onefile --icon app.ico --name GameLauncherPro server.py

echo Building updater executable...
pyinstaller --onefile --name updater updater.py

echo.
echo Build complete! Check the 'dist' folder for GameLauncherPro.exe and updater.exe
echo.
pause