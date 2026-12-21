#!/bin/zsh
set -eu
RADIK_PORTABLE_KIT="$(cd -- "$(dirname -- "$0")" && pwd -P)"
cd -- "$RADIK_PORTABLE_KIT"
if [[ ! -x "$RADIK_PORTABLE_KIT/.venv-pilot/bin/python" ]]; then
  "$RADIK_PORTABLE_KIT/support/cpython/bin/python3.14" -I -S -B "$RADIK_PORTABLE_KIT/config/pilot_cli.py" --prepare-browser
fi
exec "$RADIK_PORTABLE_KIT/.venv-pilot/bin/python" -I -S -B "$RADIK_PORTABLE_KIT/config/portable_cli.py" "$@"
