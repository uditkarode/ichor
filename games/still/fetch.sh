#!/bin/sh
# Downloads the finished alley and the people who stand in it, 1.1 GB, and writes into the alley what is in it. tools/alley.py and
# tools/standing.py made them, and can make them again out of 5.6 GB of downloads.
set -eu
cd "$(dirname "$0")"
NEW=$(mktemp -d)
trap 'rm -rf "$NEW"' EXIT
curl -fL --progress-bar -o "$NEW/models.tar.gz" https://github.com/uditkarode/ichor/releases/download/still-models/still-models.tar.gz
echo "783b8eb283c1dacd097bf27a4ab93bedac9190bd93b86c7f7eeb9cd1532e80a0  $NEW/models.tar.gz" > "$NEW/sum"
sha256sum -c "$NEW/sum" > /dev/null
tar -xzf "$NEW/models.tar.gz" -C assets
uv run -q ../../tools/scenery.py alley assets/alley/alley.gltf
