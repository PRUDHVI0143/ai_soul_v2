@echo off
cd /d "%~dp0"
if "%~1"=="" (
    title Soul Terminal
)
".venv\Scripts\python.exe" -m ultron.cli.soul_cmd %*
