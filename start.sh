#!/bin/sh
cd "$(dirname "$0")"
[ -f .env ] || { echo "No .env file found. Copy .env.example to .env and add your GEMINI_API_KEY first."; exit 1; }
exec node server.js
