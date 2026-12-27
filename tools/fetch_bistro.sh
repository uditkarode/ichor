#!/bin/sh
# Downloads the Bistro scene, about 2.3 GB, to assets/bistro. The folder is there once it is complete.
set -e
cd "$(dirname "$0")/.."
if [ -f assets/bistro/bistro.gltf ]; then exit 0; fi
part=assets/cache/bistro
rm -rf $part
git init -q $part
git -C $part fetch --depth 1 https://github.com/zeux/niagara_bistro.git "$(cat assets/bistro.commit)"
git -C $part checkout -q FETCH_HEAD
rm -rf $part/.git assets/bistro
mv $part assets/bistro
