#!/bin/zsh
set -eu
RADIK_MENU_KIT="$(cd -- "$(dirname -- "$0")" && pwd -P)"
cd -- "$RADIK_MENU_KIT"
if [[ ! -x .venv-pilot/bin/python ]]; then
  support/cpython/bin/python3.14 -I -S -B config/pilot_cli.py --prepare-browser
fi
RADIK_MENU_STORE="${RADIK_MENU_KIT:h}/menu_browser_$(date -u +%Y%m%dT%H%M%SZ)_$$"
exec .venv-pilot/bin/python -I -S -B config/menu_cli.py --browser "$RADIK_MENU_STORE"
