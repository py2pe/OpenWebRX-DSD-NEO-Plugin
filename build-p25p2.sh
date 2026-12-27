#!/bin/bash
# Build only from the locally available pinned commit; do not touch global packages or original runtime.
set -euo pipefail
cd "$(dirname "$0")"
plugin="$PWD"
src="${1:-/opt/dsd-neo-src}"
deps="${2:-/opt/dsd-neo-runtime/deps}"
prefix="${3:-/opt/dsd-neo-p25p2-runtime}"
commit=d2f02d879de8e135577a4864c8c90cdcbb75eb0c
[[ "$prefix" == /* && "$prefix" != "/" && "$prefix" != "/opt/dsd-neo-runtime" ]] || { echo "Invalid isolated prefix"; exit 1; }
[[ ! -e "$prefix" && ! -L "$prefix" ]] || { echo "Refusing to overwrite existing prefix: $prefix"; exit 1; }
[[ -d "$deps" ]] || { echo "Missing existing dependency prefix: $deps"; exit 1; }
git -C "$src" cat-file -e "$commit^{commit}"
work=$(mktemp -d /opt/dsd-neo-p25p2-build.XXXXXXXX)
echo "Separate build directory: $work"
mkdir "$work/source"
git -C "$src" archive "$commit" | tar -xf - -C "$work/source"
python3 "$plugin/patch_p25p2.py" "$work/source/src/core/audio/p25p2_playout.c"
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
env -u LD_LIBRARY_PATH "$binary" --no-config --frontend none -f2 -i iqtcp:127.0.0.1:12345:48000:cf32 -o - -V 3 -z 2 --print-config > "$work/probe.txt"
grep -E '^decode[[:space:]]*=[[:space:]]*("p25p2"|p25p2)' "$work/probe.txt"
python3 "$plugin/probe_p25p2.py" "$binary"
python3 - "$binary" "$commit" <<'PYMARK'
from pathlib import Path
import sys,hashlib,json
p=Path(sys.argv[1])
p.with_name(p.name+".owrx-stereo.json").write_text(json.dumps({
    "sha256":hashlib.sha256(p.read_bytes()).hexdigest(),
    "commit":sys.argv[2], "routing":"P25P2_S1_LEFT_S2_RIGHT", "input":"IQTCP_CF32"
},indent=2)+"\n")
PYMARK
echo "P25 Phase 2 IQ stereo binary ready: $binary"
echo "Original DSD-NEO untouched. Build log/source remains under $work"
