#!/bin/zsh
set -eu
RADIK_NETWORK_GAME_KIT="$(cd -- "$(dirname -- "$0")" && pwd -P)"
cd -- "$RADIK_NETWORK_GAME_KIT"
if [[ ! -x "$RADIK_NETWORK_GAME_KIT/.venv-pilot/bin/python" ]]; then
  "$RADIK_NETWORK_GAME_KIT/support/cpython/bin/python3.14" -I -S -B "$RADIK_NETWORK_GAME_KIT/config/pilot_cli.py" --prepare-browser
fi
exec "$RADIK_NETWORK_GAME_KIT/.venv-pilot/bin/python" -I -S -B "$RADIK_NETWORK_GAME_KIT/config/network_game_cli.py" "$@"
