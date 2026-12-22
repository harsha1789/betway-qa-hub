@echo off
title Betway QA Hub
if not exist "%~dp0app\server.js" goto notextracted
cd /d "%~dp0app"
set PORT=8080
where node >nul 2>nul
if errorlevel 1 goto nonode
curl -s -m 3 http://localhost:8080/api/status 2>nul | findstr /c:"ai" >nul
if not errorlevel 1 goto running
echo Starting Betway QA Hub. Keep this window open while you use it.
start "" /b cmd /c "ping -n 3 127.0.0.1 >nul & start http://localhost:8080"
node server.js
echo The hub has stopped.
pause
exit /b

:running
echo The hub is already running. Opening it...
start http://localhost:8080
exit /b

:nonode
echo Node.js is needed first. Opening the download page...
echo Install it, then double-click start-windows again.
start https://nodejs.org/en/download
pause
exit /b 1

:notextracted
echo Please extract the zip first: right-click the zip, choose Extract All,
echo then double-click start-windows in the extracted folder.
pause
exit /b 1
