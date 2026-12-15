#!/bin/zsh
set -eu
RADIK_TCP_KIT="$(cd -- "$(dirname -- "$0")" && pwd -P)"
cd -- "$RADIK_TCP_KIT"
if [[ $# != 1 ]]; then echo "Usage: $0 /absolute/experiment-directory" >&2; exit 2; fi
exec .venv-pilot/bin/python -I -S -B config/tcp_cli.py --experiment "$1" --role customer
