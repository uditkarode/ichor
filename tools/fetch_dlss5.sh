#!/bin/sh
# Downloads NVIDIA's DLSS 5 and what runs it on Linux to build/dlss5, where the engine finds it on RTX cards: 1.2 GB, and 2.3 GB on the
# disk. Run tools/fetch_dlss.sh first. Needs python3, a C++ compiler, the headers of Vulkan, and driver 615 or newer.
#
# NVIDIA has DLSS 5 for Windows only. The network comes out of NVIDIA's RTX Remix, and Proton runs it. The network is under NVIDIA's own
# license for its RTX SDKs, and whoever runs this accepts that: https://github.com/NVIDIA/DLSS/blob/main/LICENSE.txt
#
# PROTON=FOLDER takes a Proton that is there already, and NETWORK=FILE such an nvngx_dlssnr.dll.
set -eu
cd "$(dirname "$0")/.."
REMIX=remix-1.6.1
PROTON_NAME=GE-Proton11-20-x86_64
MINGW=llvm-mingw-20261215-ucrt-ubuntu-22.04-x86_64
TO=build/dlss5
[ -d build/dlss/include ] || { echo "run tools/fetch_dlss.sh first"; exit 1; }
mkdir -p $TO/data
NEW=$(mktemp -d build/dlss5-new.XXXXXX)
trap 'rm -rf "$NEW"' EXIT

# get URL SHA256 FILE
get() {
    curl -fL --progress-bar -o "$3" "$1"
    echo "$2  $3" | sha256sum -c --quiet
}

if [ -n "${NETWORK:-}" ]; then ln -sfn "$(realpath "$NETWORK")" $TO/nvngx_dlssnr.dll; elif [ ! -e $TO/nvngx_dlssnr.dll ]; then
    get https://github.com/NVIDIAGameWorks/rtx-remix/releases/download/$REMIX/rtx-remix-for-x64-games-release-$REMIX.zip 7dd1d44492a609050e44b0e3581cec31135d1ed88b4a91123b4faae91955716a $NEW/remix.zip
    python3 -I -c 'import sys, zipfile; zipfile.ZipFile(sys.argv[1]).extract("nvngx_dlssnr.dll", sys.argv[2])' $NEW/remix.zip $TO
    rm $NEW/remix.zip
fi
if [ -n "${PROTON:-}" ]; then ln -sfn "$(realpath "$PROTON")" $TO/proton; elif [ ! -e $TO/proton ]; then
    get https://github.com/GloriousEggroll/proton-ge-custom/releases/download/${PROTON_NAME%-x86_64}/$PROTON_NAME.tar.gz 7a5212a5ef8329daebd726afa45db6281f8e9d7d7b1f9da17db3020f8c22bff1 $NEW/proton.tar.gz
    tar -xzf $NEW/proton.tar.gz -C $NEW
    mv $NEW/$PROTON_NAME $TO/proton
fi
if [ -z "${WINDOWS:-}" ] && ! command -v x86_64-w64-mingw32-clang++ x86_64-w64-mingw32-g++ > $NEW/found; then
    get https://github.com/mstorsjo/llvm-mingw/releases/download/20261215/$MINGW.tar.xz 7f4e94c4c3a22644d55d161c15c3c0cb4aae2373a83af87e460bb8c0af7058be $NEW/mingw.tar.xz
    tar -xJf $NEW/mingw.tar.xz -C $NEW
    WINDOWS=$PWD/$NEW/$MINGW/bin/x86_64-w64-mingw32-clang++
    export WINDOWS
fi
sh tools/dlss5/build.sh
