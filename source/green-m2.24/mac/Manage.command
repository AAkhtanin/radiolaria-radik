#!/bin/sh
set -eu
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd -P)
if [ "$#" = 0 ]; then
    printf '%s' 'Choose verify, upgrade, rollback or restore: '
    read -r action
    set -- "$action"
fi
exec "$ROOT/Mac_client/candidate/support/cpython/bin/python3.14" -ISB "$ROOT/manage.py" "$@"
