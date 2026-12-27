#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
set -euo pipefail
[[ $# == 4 ]] || { echo "Usage: $0 OWRX_SOURCE DSD_TETRA_SOURCE DSD_AUDIO_C DSD_P25P2_C"; exit 2; }
export OWRX_TEST_UPSTREAM="$(realpath "$1")"
export DSD_TEST_TETRA_TREE="$(realpath "$2")"
export DSD_TEST_AUDIO_SOURCE="$(realpath "$3")"
export DSD_TEST_P25P2_SOURCE="$(realpath "$4")"
[[ -f "$OWRX_TEST_UPSTREAM/owrx/version.py" && -d "$DSD_TEST_TETRA_TREE/src" && -f "$DSD_TEST_AUDIO_SOURCE" && -f "$DSD_TEST_P25P2_SOURCE" ]]
cd "$(dirname "$(readlink -f "$0")")/.."
export PYTHONDONTWRITEBYTECODE=1
for file in *.sh ci/*.sh; do bash -n "$file"; done
python3 - <<'PY'
import pathlib, unittest, sys
suite=unittest.defaultTestLoader.discover("tests")
result=unittest.TextTestRunner(verbosity=1).run(suite)
if result.skipped:
    print("Unexpected skipped tests:", result.skipped, file=sys.stderr)
sys.exit(0 if result.wasSuccessful() and not result.skipped else 1)
PY
for file in tests/test_*.js; do node "$file"; done
