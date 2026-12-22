@echo off
rem Launches Soul in the background with system tray, voice, companions, and HUD.
cd /d "%~dp0"
start "" ".venv\Scripts\pythonw.exe" -m ultron.ultron_desktop --open %*
