#!/bin/bash
# Double-click to open the CutNine Host Console on this computer.
cd "$(dirname "$0")" || exit 1
if command -v python3 >/dev/null 2>&1; then
  python3 host_console.py
else
  echo "Python 3 is not installed. Get it from https://www.python.org/downloads/"
fi
echo
read -r -p "The Host Console has stopped. Organizations keep running. Press Return to close this window."
