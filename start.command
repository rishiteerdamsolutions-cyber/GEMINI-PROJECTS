#!/bin/zsh
set -e
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"
if [ -x "$SCRIPT_DIR/.venv/bin/python3" ]; then
  PY="$SCRIPT_DIR/.venv/bin/python3"
elif command -v python3 >/dev/null 2>&1; then
  PY="python3"
else
  echo "Python3 not found. Install it first."
  read -r; exit 1
fi
echo "Starting cusear™ Rekky-Lucky using: $PY"
"$PY" server.py
echo "Press Enter to close."
read -r
