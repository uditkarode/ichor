#!/bin/sh
# The C compiler that Blood calls for `--target windows-x64`. It compiles as asked, and links with the libraries of MinGW,
# since those of Microsoft cannot come along. MINGW is the folder of https://github.com/mstorsjo/llvm-mingw.
set -eu
links=
for a in "$@"; do case "$a" in @*) links=yes ;; esac; done
[ -n "$links" ] || exec "$MINGW/bin/clang" "$@"
n=$#
while [ $n -gt 0 ]; do
    a=$1
    shift
    n=$((n - 1))
    case "$a" in
        --target=* | -fms-runtime-lib=* | -Wl,/* | -llegacy_stdio_definitions | -lmsvcrt | -lucrt | -lvcruntime) ;;
        *) set -- "$@" "$a" ;;
    esac
done
here=$(dirname "$0")
base=$(mktemp -d)
trap 'rm -r "$base"' EXIT
"$MINGW/bin/x86_64-w64-mingw32-clang" -O2 -c -o "$base/base.o" "$here/base.c"
"$MINGW/bin/x86_64-w64-mingw32-clang++" "$@" "$base/base.o" -static -Wl,--stack,8388608 -Wl,--gc-sections ${ICHOR_LINK:-}
