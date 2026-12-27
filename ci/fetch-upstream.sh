#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Fetch public test sources only, never operational data.
set -euo pipefail
[[ $# == 2 ]] || { echo "Usage: $0 1.2.133|1.2.134 NEW_DIRECTORY"; exit 2; }
case "$1" in
  1.2.133) owrx=9bfc9212f51c2f6088052a2f114c8e34da4dc908;;
  1.2.134) owrx=ec5b4d81294b662042ed003da5d9eb6e9da0952f;;
  *) echo "Unsupported version" >&2; exit 2;;
esac
dsd=d2f02d879de8e135577a4864c8c90cdcbb75eb0c
mkdir "$2"
fetch() {
    local repo="$1" revision="$2" folder="$3"
    git init -q "$folder"
    git -C "$folder" fetch --depth 1 "$repo" "$revision"
    git -C "$folder" checkout --detach FETCH_HEAD
    [[ "$(git -C "$folder" rev-parse HEAD)" == "$revision" ]]
}
fetch https://github.com/luarvique/openwebrx.git "$owrx" "$2/openwebrx"
fetch https://github.com/arancormonk/dsd-neo.git "$dsd" "$2/dsd-neo"
