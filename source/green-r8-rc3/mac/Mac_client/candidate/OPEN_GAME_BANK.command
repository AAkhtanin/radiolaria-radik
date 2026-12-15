#!/bin/zsh
set -eu
RADIK_GAME_KIT="$(cd -- "$(dirname -- "$0")" && pwd -P)"
cd -- "$RADIK_GAME_KIT"
if [[ ! -x .venv-pilot/bin/python ]]; then
  support/cpython/bin/python3.14 -I -S -B config/pilot_cli.py --prepare-browser
fi
RADIK_GAME_STORE="${RADIK_GAME_KIT:h}/game_browser_$(date -u +%Y%m%dT%H%M%SZ)_$$"
exec .venv-pilot/bin/python -I -S -B config/game_cli.py --browser "$RADIK_GAME_STORE"
