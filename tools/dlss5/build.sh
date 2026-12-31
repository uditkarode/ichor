#!/bin/sh
# Builds the helper of DLSS 5 and the library that talks to it into build/dlss5. Needs a C++ compiler for Linux and one for Windows, the
# headers of Vulkan, which are in VULKAN when they are not in /usr/include, and those of DLSS from tools/fetch_dlss.sh.
set -eu
cd "$(dirname "$0")/../.."
TO=build/dlss5
VULKAN=${VULKAN:-/usr/include}
WINDOWS=${WINDOWS:-$(command -v x86_64-w64-mingw32-clang++ || command -v x86_64-w64-mingw32-g++)}
mkdir -p $TO/include
for f in vulkan vk_video; do ln -sfn "$VULKAN/$f" $TO/include/$f; done
# The helper has no UI. The console subsystem lets Proton open a terminal and take focus before main runs.
"$WINDOWS" -std=c++17 -O2 -static -mwindows -I$TO/include -Ibuild/dlss/include -o $TO/ichor_dlss5.exe tools/dlss5/helper.cpp -lws2_32
${CXX:-c++} -std=c++17 -O2 -fPIC -fvisibility=hidden -shared -I$TO/include -o $TO/libichor_dlss5.so tools/dlss5/host.cpp -lpthread
echo "built $TO/ichor_dlss5.exe and $TO/libichor_dlss5.so"
