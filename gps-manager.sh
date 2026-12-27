#!/bin/bash
set -e
exec python3 "$(dirname "$(readlink -f "$0")")/gps-manager.py" "$@"
