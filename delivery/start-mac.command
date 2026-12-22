#!/bin/sh
# Starts the Betway QA Hub and opens it in the browser.
cd "$(dirname "$0")/app" || exit 1
PATH="$PATH:/usr/local/bin:/opt/homebrew/bin"
PORT="${HUB_PORT:-8080}"; export PATH PORT
URL="http://localhost:$PORT"
show() { if [ "$(uname)" = Darwin ]; then open "$1"; else xdg-open "$1" >/dev/null 2>&1 || echo "Open this in your browser: $1"; fi; }

if ! command -v node >/dev/null 2>&1; then
  echo "Node.js is needed first. Opening the download page..."
  echo "Install it, then start the hub again."
  show https://nodejs.org/en/download
  printf "Press Enter to close. "; read -r _; exit 1
fi
if curl -s -m 3 "$URL/api/status" 2>/dev/null | grep -q '"ai"'; then
  echo "The hub is already running. Opening it..."
  show "$URL"; exit 0
fi
echo "Starting Betway QA Hub. Keep this window open while you use it."
(sleep 2; show "$URL") &
node server.js
echo "The hub has stopped."
printf "Press Enter to close. "; read -r _
