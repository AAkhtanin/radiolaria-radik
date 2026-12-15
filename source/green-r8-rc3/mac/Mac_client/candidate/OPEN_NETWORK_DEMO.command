#!/bin/zsh
set -eu
RADIK_TCP_KIT="$(cd -- "$(dirname -- "$0")" && pwd -P)"
cd -- "$RADIK_TCP_KIT"
if [[ ! -x .venv-pilot/bin/python ]]; then
  support/cpython/bin/python3.14 -I -S -B config/pilot_cli.py --prepare-browser
fi
RADIK_TCP_RUN="${RADIK_TCP_KIT:h}/tcp_demo_$(date -u +%Y%m%dT%H%M%SZ)_$$"
exec .venv-pilot/bin/python -I -S -B config/tcp_cli.py --demo "$RADIK_TCP_RUN"
