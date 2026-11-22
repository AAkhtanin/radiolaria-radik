#!/bin/sh
set -eu
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd -P)
BUNDLE=$(dirname -- "$ROOT")
DATA="$BUNDLE/Green Station data"
if [ -L "$DATA" ]; then
    echo 'The preview data directory must be owned locally and cannot be a symbolic link.' >&2
    exit 2
fi
if [ ! -d "$DATA" ]; then
    (umask 077 && mkdir "$DATA")
fi
if [ ! -x "$ROOT/.venv-pilot/bin/python" ]; then
    "$ROOT/support/cpython/bin/python3.14" -I -S -B "$ROOT/config/pilot_cli.py" --prepare-browser
fi
exec "$ROOT/.venv-pilot/bin/python" -I -S -B "$ROOT/config/pilot_cli.py" \
    --browser --exhibition --data-root "$DATA" --max-attempts 9 \
    --expires-at "$(/bin/date -u -v+14d +%Y-%m-%dT%H:%M:%SZ)" "$@"
