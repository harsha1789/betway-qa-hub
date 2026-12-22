@echo off
cd /d "%~dp0"
if not exist .env (
  echo No .env file found. Copy .env.example to .env and add your GEMINI_API_KEY first.
  pause
  exit /b 1
)
node server.js
pause
