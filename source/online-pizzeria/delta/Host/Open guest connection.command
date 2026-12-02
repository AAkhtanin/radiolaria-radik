#!/bin/sh
set -eu
cd "$(dirname "$0")"
if [ "$#" -eq 1 ]; then
  offer=$1
else
  offer=$(/usr/bin/osascript -e 'POSIX path of (choose file with prompt "Choose the field-offer.json from your world operator")')
fi
exec '../Mac_client/candidate/support/cpython/bin/python3.14' -B field_gateway.py connect "$offer"
