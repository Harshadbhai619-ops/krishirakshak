#!/usr/bin/env bash
# KrishiRakshak - one-shot setup for Linux / WSL / macOS
# Usage:  bash setup.sh
set -e

cd "$(dirname "$0")"

echo "==> Checking Python"
if ! command -v python3 >/dev/null 2>&1; then
  echo "python3 not found. Install it first:  sudo apt install python3 python3-venv python3-full"
  exit 1
fi
python3 --version

echo "==> Making sure venv support is installed"
if ! python3 -c "import venv" 2>/dev/null; then
  echo "    installing python3-venv (needs sudo)"
  sudo apt update && sudo apt install -y python3-venv python3-full
fi

echo "==> Creating virtual environment"
python3 -m venv venv

echo "==> Installing dependencies (this downloads PyTorch, ~2GB, be patient)"
./venv/bin/pip install --upgrade pip
./venv/bin/pip install -r requirements.txt

echo "==> Generating alarm sounds"
./venv/bin/python make_sounds.py

echo ""
echo "============================================"
echo " Setup complete."
echo ""
echo " Start the system with:"
echo "     ./venv/bin/python app.py"
echo ""
echo " Then open http://localhost:5000"
echo "============================================"
