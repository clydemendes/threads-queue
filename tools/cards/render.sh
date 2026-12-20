#!/bin/zsh
# Render one card HTML to a 1080x1350 PNG with headless Chrome.
# usage: tools/cards/render.sh tools/cards/04-hook-swap.html days/2026-12-20/media/04-hook-swap.png
set -e
in="$(cd "$(dirname "$1")" && pwd)/$(basename "$1")"
"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" --headless=new --disable-gpu --hide-scrollbars \
  --force-device-scale-factor=1 --window-size=1080,1350 --allow-file-access-from-files \
  --virtual-time-budget=1500 --screenshot="$2" "file://$in" 2>/dev/null
echo "wrote $2"
