#!/bin/sh
# Blood's windows-x64 archive targets MSVC. Compile the same AWS-LC release
# with MinGW for our cross linker. Use the pinned archive's symbol namespace.
set -eu
headers=$1
base=$2
src=$base/source
hash=7580d3eae309b7215d3b73ac91f305c18bb87d82d854ed5b0846ad8e757b3e6e
rev=99ba05918ab9a80159d7404f8aefc2c21fb668ed
if [ ! -d "$src" ]; then
    if [ "${BLOOD_OFFLINE:-}" = 1 ]; then
        echo "Build the Windows AWS-LC libraries once before building offline" >&2
        exit 1
    fi
    mkdir -p "$base"
    work=$(mktemp -d "$base/tmp.XXXXXXXX")
    trap 'rm -rf "$work"' EXIT
    curl -fsSL --retry 3 "https://codeload.github.com/aws/aws-lc/tar.gz/$rev" -o "$work/src.tar.gz"
    echo "$hash  $work/src.tar.gz" | shasum -a 256 -c -
    mkdir "$work/src"
    tar -xf "$work/src.tar.gz" -C "$work/src" --strip-components=1
    mv "$work/src" "$src"
fi
# MSVC defines this Winsock helper inline. MinGW gets it from the runtime.
mkdir -p "$base/prefix/openssl"
sed '/^#define gai_strerrorA /d' "$headers/openssl/boringssl_prefix_symbols.h" >"$base/prefix/openssl/boringssl_prefix_symbols.h"
cp "$headers/openssl/boringssl_prefix_symbols_asm.h" "$headers/openssl/boringssl_prefix_symbols_nasm.inc" "$base/prefix/openssl/"
cc=$MINGW/bin/x86_64-w64-mingw32
cmake -G Ninja -S "$src" -B "$base/lib" -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_SYSTEM_NAME=Windows -DCMAKE_SYSTEM_PROCESSOR=AMD64 \
    -DCMAKE_C_COMPILER="$cc-clang" -DCMAKE_CXX_COMPILER="$cc-clang++" -DCMAKE_RC_COMPILER="$cc-windres" \
    -DBUILD_TESTING=OFF -DBUILD_TOOL=OFF -DBUILD_SHARED_LIBS=OFF \
    -DBORINGSSL_PREFIX=anomaly_awslc -DBORINGSSL_PREFIX_HEADERS="$base/prefix"
cmake --build "$base/lib" --target ssl --parallel "${CMAKE_BUILD_PARALLEL_LEVEL:-4}"
