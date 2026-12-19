#!/bin/bash
# Double-click this file on a Mac to start the website.
# The first time it takes a few minutes (it installs what the app needs).
cd "$(dirname "$0")"

if ! command -v python3 >/dev/null 2>&1; then
  echo "Python is not installed. Get it from https://www.python.org/downloads/ then double-click this file again."
  read -p "Press Enter to close."
  exit 1
fi

if [ ! -d venv ]; then
  echo "First run: setting things up (this takes a few minutes)..."
  python3 -m venv venv || { read -p "Setup failed. Press Enter to close."; exit 1; }
  ./venv/bin/python -m pip install --upgrade pip
  ./venv/bin/python -m pip install -r requirements.txt || { read -p "Install failed (check your internet). Press Enter to close."; rm -rf venv; exit 1; }
fi

if [ ! -f performance.db ]; then
  echo "Loading the sample data..."
  ./venv/bin/python seed.py
fi

echo ""
echo "The website is starting. Your browser will open at http://127.0.0.1:5050"
echo "To STOP the website, close this window."
(sleep 3; open "http://127.0.0.1:5050") &
./venv/bin/python app.py
read -p "The website stopped. Press Enter to close."
