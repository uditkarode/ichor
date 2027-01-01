#!/bin/sh
# Downloads NVIDIA's DLSS for Linux to build/dlss, where the engine finds it on RTX cards. Needs a C++ compiler and the headers of Vulkan.
#
# DLSS comes under NVIDIA's own license, which is then in build/dlss/LICENSE.txt, and whoever runs this accepts it. It asks for a
# notice to NVIDIA before a commercial release and for NVIDIA's marks in products that ship DLSS, and forbids passing it on by itself.
set -eu
cd "$(dirname "$0")/.."
VERSION=${VERSION:-v310.9.16}
FROM=https://raw.githubusercontent.com/NVIDIA/DLSS/$VERSION
FILES=https://github.com/NVIDIA/DLSS/raw/$VERSION
TO=build/dlss
mkdir -p $TO/include
for f in nvsdk_ngx.h nvsdk_ngx_defs.h nvsdk_ngx_defs_dlssd.h nvsdk_ngx_defs_dlssg.h nvsdk_ngx_defs_vk.h nvsdk_ngx_helpers.h nvsdk_ngx_helpers_vk.h nvsdk_ngx_helpers_dlssd_vk.h \
    nvsdk_ngx_helpers_dlssg_vk.h nvsdk_ngx_params.h nvsdk_ngx_params_dlssd.h nvsdk_ngx_params_dlssg.h nvsdk_ngx_vk.h; do curl -fsSL -o $TO/include/$f $FROM/include/$f; done
curl -fsSL -o $TO/LICENSE.txt $FROM/LICENSE.txt || true
curl -fsSL -o $TO/libnvsdk_ngx.a $FILES/lib/Linux_x86_64/libnvsdk_ngx.a
for f in dlss dlssd dlssg; do curl -fsSL -o $TO/libnvidia-ngx-$f.so.${VERSION#v} $FILES/lib/Linux_x86_64/rel/libnvidia-ngx-$f.so.${VERSION#v}; done
sh tools/dlss/build.sh
