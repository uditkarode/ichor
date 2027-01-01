#!/bin/sh
# The C compiler that Blood calls for `--target windows-x64`. It compiles as asked, and links with the libraries of MinGW,
# since those of Microsoft cannot come along. The C files of this repository use the standard library, so they are compiled
# with the headers of MinGW. MINGW is the folder of https://github.com/mstorsjo/llvm-mingw.
set -eu
links= own=
here=$(dirname "$0")
aws=
for a in "$@"; do
    case "$a" in
        -L*/native/*/lib)
            native=${a#-L}
            if [ -f "$native/anomaly_awslc_ssl.lib" ]; then
                headers=${native%/lib}/include
                aws=${ICHOR_AWSLC_BUILD:-$here/../../build/windows/awslc-5.19.0}
                if [ ! -f "$aws/lib/ssl/libssl.a" ] || [ ! -f "$aws/lib/crypto/libcrypto.a" ]; then
                    sh "$here/awslc.sh" "$headers" "$aws" >&2
                fi
            fi ;;
    esac
done
for a in "$@"; do case "$a" in @*) links=yes ;; */pkg/*.c) own=yes ;; esac; done
[ -n "$links$own" ] || exec "$MINGW/bin/clang" "$@"
n=$#
while [ $n -gt 0 ]; do
    a=$1
    shift
    n=$((n - 1))
    case "$a" in
        --target=* | -fms-runtime-lib=* | -Wl,/* | -llegacy_stdio_definitions | -lmsvcrt | -lucrt | -lvcruntime) ;;
        -lanomaly_awslc_ssl) set -- "$@" "${aws:?missing AWS-LC archive}/lib/ssl/libssl.a" ;;
        -lanomaly_awslc_crypto) set -- "$@" "${aws:?missing AWS-LC archive}/lib/crypto/libcrypto.a" ;;
        *) set -- "$@" "$a" ;;
    esac
done
[ -n "$links" ] || exec "$MINGW/bin/x86_64-w64-mingw32-clang" "$@"
base=$(mktemp -d)
trap 'rm -r "$base"' EXIT
"$MINGW/bin/x86_64-w64-mingw32-clang" -O2 -c -o "$base/base.o" "$here/base.c"
"$MINGW/bin/x86_64-w64-mingw32-clang++" "$@" "$base/base.o" -static -Wl,--stack,8388608 -Wl,--gc-sections ${ICHOR_LINK:-}
