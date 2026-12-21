#!/bin/sh
set -eu
if [ "$(/usr/bin/uname -m)" != arm64 ]; then
    printf '%s\n' 'Open in native mode on Apple Silicon. If Terminal uses Rosetta, turn that off.' >&2
    exit 2
fi
version=$(/usr/bin/sw_vers -productVersion)
if [ "${version%%.*}" -lt 11 ]; then
    printf '%s\n' 'This release requires macOS 11 or later.' >&2
    exit 2
fi
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd -P)
exec "$ROOT/candidate/OPEN_RADIK.command" --portable-pizzeria "$@"
