#!/bin/sh
# Downloads Intel's Open Image Denoise for NVIDIA cards on Linux to build/oidn, where the engine finds it on RTX cards. It
# is under the Apache License 2.0. DLSS enlarges what it cleans, so run tools/fetch_dlss.sh too. Needs a C++ compiler and the headers
# of Vulkan.
set -eu
cd "$(dirname "$0")/.."
VERSION=2.5.1
SUM=743c3e2aff8c220d5d70fe6cb970fb3d36f2702d2693c61d1d148e404cf37cd6
TO=build/oidn
mkdir -p $TO
NEW=$(mktemp -d build/oidn-new.XXXXXX)
trap 'rm -rf "$NEW"' EXIT
curl -fL --progress-bar -o "$NEW/all.tar.gz" https://github.com/RenderKit/oidn/releases/download/v$VERSION/oidn-$VERSION.x86_64.linux.tar.gz
echo "$SUM  $NEW/all.tar.gz" | sha256sum -c --quiet
tar xzf "$NEW/all.tar.gz" -C "$NEW" --strip-components=1
for f in libOpenImageDenoise.so.2 libOpenImageDenoise_core.so.$VERSION libOpenImageDenoise_device_cuda.so.$VERSION; do cp -L "$NEW/lib/$f" $TO/; done
cp -r "$NEW/include" $TO/
for f in LICENSE.txt third-party-programs.txt; do if [ -f "$NEW/doc/$f" ]; then cp "$NEW/doc/$f" "$TO/"; fi; done
sh tools/oidn/build.sh
