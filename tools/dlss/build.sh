#!/bin/sh
# Builds build/dlss/libichor_dlss.so from the bridge and what tools/fetch_dlss.sh got. Needs a C++ compiler and the headers of Vulkan.
set -eu
cd "$(dirname "$0")/../.."
TO=build/dlss
${CXX:-c++} -O2 -fPIC -fvisibility=hidden -shared ${CXXFLAGS:-} -I$TO/include -o $TO/libichor_dlss.so tools/dlss/bridge.cpp -Wl,--exclude-libs,ALL $TO/libnvsdk_ngx.a -ldl
echo "built $TO/libichor_dlss.so"
