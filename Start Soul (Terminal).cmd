@echo off
rem Runs the full Soul desktop service (voice, companions, API, HUD) with live logs in this terminal.
cd /d "%~dp0"
title Soul Console
".venv\Scripts\python.exe" -m ultron.ultron_desktop --console --open %*
