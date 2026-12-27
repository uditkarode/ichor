#!/bin/sh
# Downloads the Bistro scene, about 2.3 GB, to assets/bistro.
set -e
cd "$(dirname "$0")/.."
git init -q assets/bistro
git -C assets/bistro fetch --depth 1 https://github.com/zeux/niagara_bistro.git "$(cat assets/bistro.commit)"
git -C assets/bistro checkout -q FETCH_HEAD
rm -rf assets/bistro/.git
