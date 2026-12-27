#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Fresh Debian 13 only; never overwrite existing runtime or plugin.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
apply=0
owrx_version=""
jobs=2
while (($#)); do
    case "$1" in
        --apply) apply=1; shift;;
        --dry-run) apply=0; shift;;
        --owrx-package-version) owrx_version="${2:?missing exact apt package version}"; shift 2;;
        --jobs) jobs="${2:?missing jobs}"; shift 2;;
        -h|--help) echo "Usage: bash bootstrap.sh [--dry-run|--apply] [--jobs 1..32] [--owrx-package-version EXACT_APT_VERSION]"; exit 0;;
        *) echo "Unknown option: $1" >&2; exit 2;;
    esac
done
[[ "$jobs" =~ ^([1-9]|[12][0-9]|3[012])$ ]] || { echo "Invalid jobs" >&2; exit 2; }
[[ -z "$owrx_version" || "$owrx_version" =~ ^[0-9a-zA-Z.+:~_-]+$ ]] || { echo "Invalid apt version" >&2; exit 2; }
src=/opt/dsd-neo-src
base=/opt/dsd-neo-runtime
deps="$base/deps"
commit=d2f02d879de8e135577a4864c8c90cdcbb75eb0c
root=/usr/lib/python3/dist-packages
state=/var/lib/openwebrx-dsd-neo-plugin
registry=/etc/openwebrx-dsd-neo/gps_radios.json
prefixes=("$src" "$base" /opt/dsd-neo-stereo-runtime /opt/dsd-neo-p25p2-runtime /opt/dsd-neo-tetra-runtime-v0.9.3 /opt/dsd-neo-control-runtime-v0.99.1 "$state")
echo "Fresh installation plan, DSD-NEO commit $commit, jobs=$jobs"
echo "1. Verify Debian 13, OpenWebRX+ 1.2.133/1.2.134, and unused runtime paths."
if [[ -n "$owrx_version" ]]; then
    echo "   If OpenWebRX+ is absent: apt install openwebrx=$owrx_version from already configured trusted repositories."
else
    echo "   OpenWebRX+ must already be installed from its official source."
fi
echo "2. Install upstream build dependencies and compile pinned source into $base (including isolated mbelib)."
echo "3. Build isolated stereo, P25 Phase 2, TETRA and control-monitor runtimes."
echo "4. Preserve existing GPS registry or initialize an empty one; verify installer dry-run."
echo "5. Stop OpenWebRX only if active, apply reversible plugin, restore prior service state."
if (( ! apply )); then echo "Dry run: no network, package or file changes."; exit 0; fi
[[ $EUID -eq 0 ]] || { echo "Run as root" >&2; exit 1; }
. /etc/os-release
[[ "${ID:-}" == debian && "${VERSION_ID:-}" == 13 ]] || { echo "Debian 13 required" >&2; exit 1; }
for p in "${prefixes[@]}"; do
    [[ ! -e "$p" && ! -L "$p" ]] || { echo "Refusing existing path: $p; use the normal upgrade workflow." >&2; exit 1; }
done
# Serialize bootstrap executions. Installer also has its own transaction lock.
exec 9>/run/lock/owrx-dsdneo-bootstrap.lock
flock -n 9 || { echo "Another bootstrap running" >&2; exit 1; }
for p in "${prefixes[@]}"; do [[ ! -e "$p" && ! -L "$p" ]] || exit 1; done
validate_owrx() {
    python3 - "$root" <<'PY'
import sys
from pathlib import Path
from installer import version_check
print("OpenWebRX+:",version_check(Path(sys.argv[1])))
PY
}
if [[ ! -e "$root/owrx" ]]; then
    [[ -n "$owrx_version" ]] || { echo "Install supported official OpenWebRX+ first" >&2; exit 1; }
    apt-get update
    apt-get install -y "openwebrx=$owrx_version"
fi
validate_owrx
# git may be absent on minimal installations.
apt-get update
apt-get install -y --no-install-recommends git ca-certificates
mkdir "$src"
git -C "$src" init
git -C "$src" remote add origin https://github.com/arancormonk/dsd-neo.git
git -C "$src" fetch --depth 1 origin "$commit"
git -C "$src" checkout --detach FETCH_HEAD
[[ "$(git -C "$src" rev-parse HEAD)" == "$commit" ]]
export JOBS="$jobs" DSD_NEO_BUILD_JOBS="$jobs"
(cd "$src"; bash tools/install_linux.sh --yes --prefix "$base" --deps-prefix "$deps" --radio off --codec2 off)
bash build-stereo.sh "$src" "$deps"
bash build-p25p2.sh "$src" "$deps"
bash build-tetra-monitor.sh "$src" "$deps"
bash build-control-monitor.sh "$src" "$deps"
if [[ ! -e "$registry" && ! -L "$registry" ]]; then bash gps-manager.sh init; fi
bash gps-manager.sh status
bash install.sh
previous=$(systemctl show openwebrx.service --property=ActiveState --value)
case "$previous" in active) systemctl stop openwebrx.service;; inactive) ;; *) echo "Unexpected service state: $previous"; exit 1;; esac
if ! bash install.sh --apply; then
    if [[ "$previous" == active && ! -e "$state" ]]; then systemctl start openwebrx.service; fi
    echo "Plugin installation failed; inspect output and backup before proceeding." >&2
    exit 1
fi
bash check.sh
if [[ "$previous" == active ]]; then systemctl start openwebrx.service; else echo "Service previously inactive; systemctl start openwebrx when ready."; fi
echo "Bootstrap completed. Keep build directories and run bash doctor.sh."
