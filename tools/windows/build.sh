#!/bin/sh
# Cross-compile a game and the shared Windows graphics bridges on Linux or macOS.
# Run with MINGW=/path/to/llvm-mingw sh tools/windows/build.sh games/NAME.
#
# MINGW is the folder of https://github.com/mstorsjo/llvm-mingw. The bridges are built once tools/windows/fetch_dlss.sh has fetched what
# they need, or with DLSS, the folder of https://github.com/NVIDIA/DLSS, OIDN, that of the release of Open Image Denoise for Windows,
# and VULKAN, the headers of Vulkan.
set -eu
game=$(cd "${1:?pass the path to a game}" && pwd)
cd "$(dirname "$0")/../.."
root=$PWD
# Stage the exact workspace used by local play and packing.
./build/ichor build "game=$game"
native=$game/out/native
mkdir -p "$native/windows"
TO=build/windows
# Blood calls the compiler from folders of its own.
MINGW=$(cd "$MINGW" && pwd)
export MINGW
CXX="$MINGW/bin/x86_64-w64-mingw32-clang++ -std=c++20 -O2 -D_WIN32_WINNT=0x0A00"
mkdir -p $TO
if [ -z "${DLSS:-}" ] && [ -d $TO/sdk/vulkan ]; then DLSS=$TO/sdk/dlss OIDN=$TO/sdk/oidn VULKAN=$TO/sdk/vulkan/include; fi
if [ -n "${DLSS:-}" ]; then
    mkdir -p $TO/build/dlss $TO/build/oidn
    $CXX -I"$VULKAN" -shared -static -I"$DLSS/include" -o $TO/build/dlss/ichor_dlss.dll tools/dlss/bridge.cpp tools/windows/msvc.cpp "$DLSS/lib/Windows_x86_64/x64/nvsdk_ngx_d.lib" \
        -Wl,-Xlink=-nodefaultlib:oldnames,-Xlink=-nodefaultlib:msvcprt,-Xlink=-nodefaultlib:MSVCRT
    $CXX -I"$VULKAN" -shared -static -I"$OIDN/include" -o $TO/build/oidn/ichor_oidn.dll tools/oidn/bridge.cpp "$OIDN/lib/OpenImageDenoise.lib"
fi
$CXX -c -o $TO/desk.o tools/windows/desk.cpp
export ICHOR_LINK="$PWD/$TO/desk.o -luser32 -lgdi32 -lpthread"
trap 'rm -f "$root/$TO/desk.o"' EXIT
cd "$native/src"
BLOOD_CC="$root/tools/windows/cc.sh" blood build ichor.main --release --target windows-x64 -o "$native/windows/next.exe"
mv "$native/windows/next.exe" "$native/windows/ichor.exe"
