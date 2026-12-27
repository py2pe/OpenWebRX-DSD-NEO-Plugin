#!/bin/bash
# Build only from the locally available pinned commit; do not touch global packages or original runtime.
set -euo pipefail
cd "$(dirname "$0")"
plugin="$PWD"
src="${1:-/opt/dsd-neo-src}"
deps="${2:-/opt/dsd-neo-runtime/deps}"
prefix="${3:-/opt/dsd-neo-control-runtime-v0.99.2}"
commit=d2f02d879de8e135577a4864c8c90cdcbb75eb0c
[[ "$prefix" == /* && "$prefix" != "/" && "$prefix" != "/opt/dsd-neo-runtime" ]] || { echo "Invalid isolated prefix"; exit 1; }
[[ ! -e "$prefix" && ! -L "$prefix" ]] || { echo "Refusing to overwrite existing prefix: $prefix"; exit 1; }
[[ -d "$deps" ]] || { echo "Missing existing dependency prefix: $deps"; exit 1; }
git -C "$src" cat-file -e "$commit^{commit}"
work=$(mktemp -d /opt/dsd-neo-control-build.XXXXXXXX)
echo "Separate build directory: $work"
mkdir "$work/source"
git -C "$src" archive "$commit" | tar -xf - -C "$work/source"
python3 "$plugin/patch_tetra_monitor.py" "$work/source"
python3 "$plugin/patch_tetra_network.py" "$work/source"
python3 "$plugin/patch_control_monitor.py" "$work/source"
python3 "$plugin/patch_voice_monitor.py" "$work/source"
export PKG_CONFIG_PATH="$deps/lib/pkgconfig:$deps/lib64/pkgconfig"
export CMAKE_PREFIX_PATH="$deps"
export LD_LIBRARY_PATH="$deps/lib:$deps/lib64"
cmake -S "$work/source" -B "$work/build" -G Ninja \
  -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=OFF \
  -DDSD_ENABLE_LTO=ON -DDSD_ENABLE_FAST_MATH=ON -DDSD_WARNINGS_AS_ERRORS=OFF \
  -DCMAKE_INSTALL_PREFIX="$prefix" -DCMAKE_INSTALL_RPATH_USE_LINK_PATH=ON \
  -DCMAKE_INSTALL_RPATH="$deps/lib;$deps/lib64;$prefix/lib;$prefix/lib64" \
  -DDSD_REQUIRE_CURL=ON -DDSD_REQUIRE_EXPAT=ON \
  -DDSD_FORCE_RADIO_PIPELINE=ON -DDSD_ENABLE_RTLSDR=OFF -DDSD_REQUIRE_RTLSDR=OFF \
  -DDSD_ENABLE_SOAPYSDR=OFF -DDSD_REQUIRE_SOAPYSDR=OFF \
  -DDSD_ENABLE_AIRSPY=OFF -DDSD_REQUIRE_AIRSPY=OFF \
  -DCMAKE_DISABLE_FIND_PACKAGE_CODEC2=ON -DDSD_REQUIRE_CODEC2=OFF
cmake --build "$work/build" -j "${JOBS:-2}"
cmake --install "$work/build"
binary="$prefix/bin/dsd-neo"
env -u LD_LIBRARY_PATH "$binary" -h >/dev/null 2>&1 || [[ $? == 1 ]]
python3 "$plugin/probe_tetra.py" "$binary"
python3 "$plugin/probe_tetra_monitor.py" "$binary"
python3 "$plugin/probe_control_monitor.py" "$binary"
python3 - "$binary" "$commit" <<'PYMARK'
from pathlib import Path
import sys,hashlib,json
p=Path(sys.argv[1])
p.with_name(p.name+".owrx-tetra.json").write_text(json.dumps({
    "sha256":hashlib.sha256(p.read_bytes()).hexdigest(),
    "commit":sys.argv[2], "schema":2
},indent=2)+"\n")
PYMARK
python3 - "$binary" "$commit" <<'PYCONTROL'
from pathlib import Path
import sys,hashlib,json
p=Path(sys.argv[1])
p.with_name(p.name+".owrx-control.json").write_text(json.dumps({"sha256":hashlib.sha256(p.read_bytes()).hexdigest(),"commit":sys.argv[2],"schema":1,"channels_schema":1},indent=2)+"\n")
PYCONTROL
echo "TETRA monitor binary ready: $binary"
echo "Original runtimes untouched. Build source remains under $work"
