#!/bin/sh
# Builds build/oidn/libichor_oidn.so from the bridge and what tools/fetch_oidn.sh got. Needs a C++ compiler and the headers of Vulkan.
set -eu
cd "$(dirname "$0")/../.."
TO=build/oidn
# With the older kind of path the libraries of Open Image Denoise find each other too.
${CXX:-c++} -std=c++17 -O2 -fPIC -fvisibility=hidden -shared ${CXXFLAGS:-} -I$TO/include -o $TO/libichor_oidn.so tools/oidn/bridge.cpp $TO/libOpenImageDenoise.so.2 -Wl,--disable-new-dtags,-rpath,'$ORIGIN' -lpthread
echo "built $TO/libichor_oidn.so"
