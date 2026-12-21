#!/bin/sh
set -eu
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd -P)
exec "$ROOT/Mac_client/candidate/support/cpython/bin/python3.14" -ISB "$ROOT/record.py" "$ROOT/Mac_client"
