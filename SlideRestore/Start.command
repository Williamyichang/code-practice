#!/bin/bash
cd "$(dirname "$0")" || exit 1
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
if ! command -v python3 >/dev/null; then
  echo "請先安裝 Python 3.9 以上版本。"
  read -r -p '按 Enter 結束。'
  exit 1
fi
exec python3 app.py
