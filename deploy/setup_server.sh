#!/usr/bin/env bash
# Prepares a fresh Ubuntu 22.04/24.04 server. Run from the project folder:
#   sudo bash deploy/setup_server.sh
set -euo pipefail

APP_DIR="$(cd "$(dirname "$0")/.." && pwd)"

apt-get update
apt-get install -y python3 python3-venv python3-pip wget curl git

if ! command -v google-chrome >/dev/null 2>&1; then
    wget -q -O /tmp/chrome.deb https://dl.google.com/linux/direct/google-chrome-stable_current_amd64.deb
    apt-get install -y /tmp/chrome.deb
    rm /tmp/chrome.deb
fi

cd "$APP_DIR"
python3 -m venv .venv
.venv/bin/pip install --upgrade pip
.venv/bin/pip install -r requirements.txt
mkdir -p logs

if [ ! -f .env ]; then
    cp .env.example .env
    echo "Created .env from template. Fill in BOT_TOKEN and DATABASE_URL before starting."
fi

timedatectl set-timezone Asia/Tashkent || true

echo "Done. Chrome version: $(google-chrome --version)"
