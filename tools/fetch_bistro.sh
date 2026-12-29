#!/bin/sh
# Downloads the Bistro scene, about 2.3 GB, to assets/bistro, and writes into it what its materials are. The folder is there once it is
# complete.
set -e
cd "$(dirname "$0")/.."
if [ ! -f assets/bistro/bistro.gltf ]; then
  part=assets/cache/bistro
  rm -rf $part
  git init -q $part
  git -C $part fetch --depth 1 https://github.com/zeux/niagara_bistro.git "$(cat assets/bistro.commit)"
  git -C $part checkout -q FETCH_HEAD
  rm -rf $part/.git assets/bistro
  mv $part assets/bistro
fi
uv run -q tools/facts.py street assets/bistro/bistro.gltf
