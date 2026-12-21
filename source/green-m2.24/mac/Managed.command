#!/bin/sh
set -eu
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd -P)
"$ROOT/candidate/support/cpython/bin/python3.14" -ISB "$ROOT/Green Managed.py" guard
exec "$ROOT/Home.sh" "$@"
