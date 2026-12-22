@echo off
cd /d "%~dp0"
where npm.cmd >nul 2>nul
if errorlevel 1 (
 echo Install Node.js LTS from https://nodejs.org then reopen Start.cmd
 pause
 exit /b 1
)
if not exist node_modules\electron\dist\electron.exe (
 call npm.cmd install --include=dev
 if errorlevel 1 (
  pause
  exit /b 1
 )
)
call npm.cmd start
if errorlevel 1 pause
