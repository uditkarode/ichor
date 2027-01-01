#!/bin/sh
# Downloads what the engine uses on NVIDIA cards under Windows, 0.8 GB: DLSS, DLSS 5 and Open Image Denoise. The libraries go into
# build/windows/build, where `ichor pack` takes them from, and what tools/windows/build.sh needs into build/windows/sdk. Run that one
# after this. Works on a Mac and on Linux, and needs curl and python3.
#
# DLSS and DLSS 5 are under NVIDIA's own license, which is then in build/windows/build/dlss/LICENSE.txt, and whoever runs this accepts
# it. NVIDIA has no SDK with DLSS 5 yet, so that comes out of NVIDIA's RTX Remix. NETWORK=FILE takes an nvngx_dlssnr.dll that is there.
set -eu
cd "$(dirname "$0")/../.."
DLSS=v310.9.16
OIDN=2.5.1
VULKAN=1.4.370.0
REMIX=remix-1.6.1
SDK=build/windows/sdk
TO=build/windows/build
mkdir -p $SDK/dlss/include $SDK/dlss/lib/Windows_x86_64/x64 $TO/dlss $TO/dlss5 $TO/oidn
NEW=$(mktemp -d build/windows/new.XXXXXX)
trap 'rm -rf "$NEW"' EXIT

# get URL SHA256 FILE
get() {
    curl -fL --progress-bar -o "$3" "$1"
    echo "$2  $3" > "$NEW/sum"
    sha256sum -c "$NEW/sum" > /dev/null
}

FROM=https://github.com/NVIDIA/DLSS/raw/$DLSS
for f in nvsdk_ngx.h nvsdk_ngx_defs.h nvsdk_ngx_defs_dlssd.h nvsdk_ngx_defs_dlssg.h nvsdk_ngx_defs_vk.h nvsdk_ngx_helpers.h nvsdk_ngx_helpers_vk.h nvsdk_ngx_helpers_dlssd_vk.h \
    nvsdk_ngx_helpers_dlssg_vk.h nvsdk_ngx_params.h nvsdk_ngx_params_dlssd.h nvsdk_ngx_params_dlssg.h nvsdk_ngx_vk.h; do curl -fsSL -o $SDK/dlss/include/$f $FROM/include/$f; done
curl -fsSL -o $SDK/dlss/lib/Windows_x86_64/x64/nvsdk_ngx_d.lib $FROM/lib/Windows_x86_64/x64/nvsdk_ngx_d.lib
for f in dlss dlssd dlssg; do curl -fsSL -o $TO/dlss/nvngx_$f.dll $FROM/lib/Windows_x86_64/rel/nvngx_$f.dll; done
curl -fsSL -o $TO/dlss/LICENSE.txt $FROM/LICENSE.txt || true

get https://github.com/RenderKit/oidn/releases/download/v$OIDN/oidn-$OIDN.x64.windows.zip f11f91bc072a5e3a564515724cb72ab8fcfbc445c84a84c197ff9b16cc01396f "$NEW/oidn.zip"
python3 -I -c 'import sys, zipfile; zipfile.ZipFile(sys.argv[1]).extractall(sys.argv[2])' "$NEW/oidn.zip" "$NEW"
rm -rf $SDK/oidn
mv "$NEW/oidn-$OIDN.x64.windows" $SDK/oidn
for f in OpenImageDenoise OpenImageDenoise_core OpenImageDenoise_device_cuda; do cp $SDK/oidn/bin/$f.dll $TO/oidn/; done
for f in LICENSE.txt third-party-programs.txt; do if [ -f "$SDK/oidn/doc/$f" ]; then cp "$SDK/oidn/doc/$f" "$TO/oidn/"; fi; done

mkdir -p $SDK/vulkan
curl -fsSL -o "$NEW/vulkan.tar.gz" https://github.com/KhronosGroup/Vulkan-Headers/archive/refs/tags/vulkan-sdk-$VULKAN.tar.gz
tar -xzf "$NEW/vulkan.tar.gz" -C $SDK/vulkan --strip-components 1

if [ -n "${NETWORK:-}" ]; then cp "$NETWORK" $TO/dlss5/nvngx_dlssnr.dll; elif [ ! -e $TO/dlss5/nvngx_dlssnr.dll ]; then
    get https://github.com/NVIDIAGameWorks/rtx-remix/releases/download/$REMIX/rtx-remix-for-x64-games-release-$REMIX.zip 7dd1d44492a609050e44b0e3581cec31135d1ed88b4a91123b4faae91955716a "$NEW/remix.zip"
    python3 -I -c 'import sys, zipfile; zipfile.ZipFile(sys.argv[1]).extract("nvngx_dlssnr.dll", sys.argv[2])' "$NEW/remix.zip" $TO/dlss5
fi
echo "DLSS, DLSS 5 and Open Image Denoise are in $TO. Now build the engine: MINGW=FOLDER sh tools/windows/build.sh"
