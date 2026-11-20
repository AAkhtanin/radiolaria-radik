#!/bin/sh
set -eu
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd -P)
BUNDLE=$(dirname -- "$ROOT")
PYTHON=/opt/homebrew/Cellar/python@3.14/3.14.5/Frameworks/Python.framework/Versions/3.14/bin/python3.14
if [ ! -x "$ROOT/.venv-pilot/bin/python" ]; then
    "$PYTHON" -I -S -B "$ROOT/config/pilot_cli.py" --prepare-browser
fi
exec "$ROOT/.venv-pilot/bin/python" -I -S -B "$ROOT/config/pilot_cli.py" \
    --browser --data-root "$BUNDLE/Radik Green Workspace" --max-attempts 18 \
    --expires-at "$(/bin/date -u -v+14d +%Y-%m-%dT%H:%M:%SZ)" "$@"
