#!/bin/sh
# Fetches tsrs, a fast TypeScript compiler, for this machine into build/tsrs. Games need it. https://github.com/oxc-project/tsrs
set -e
cd "$(dirname "$0")/.."
VERSION=7.1.0
case "${1:-$(uname -s)-$(uname -m)}" in
    Darwin-arm64) NAME=darwin-arm64; SUM=n+Wyajwi6dKXjlyUS7Qh3LVUbJTgUEi1y6C+/s0hMt+zzq/E5F0gtqC8WhUHbxhJeYFR7XFD3TzZVO/hC6n3Qg== ;;
    Linux-x86_64) NAME=linux-x64-gnu; SUM=V7kG7ZCcySzxBL5pGMbUhJjCkKvWqWLsnLijMHaaXMxTRl233RS2uezDWQEQPfn+fBtPSXDMCDmifLVh9G0Tvg== ;;
    windows) NAME=win32-x64; SUM=t8CVwCVu05ytGwcYdUv488VlPK/bOIiyO/6M/HCXVrW6vB/g8Yu2V82tpiqDzrOwb3C3BcCkEHTcIUFJfvgnKQ== ;;
    *) echo "there is no tsrs for $(uname -s) $(uname -m)"; exit 1 ;;
esac
mkdir -p build/tsrs
curl -sSfL -o build/tsrs/tsrs.tgz "https://registry.npmjs.org/@tsrs/$NAME/-/$NAME-$VERSION.tgz"
[ "$(openssl dgst -sha512 -binary build/tsrs/tsrs.tgz | openssl base64 -A)" = "$SUM" ] || { echo "the download of tsrs is not the one that is expected"; rm build/tsrs/tsrs.tgz; exit 1; }
tar -xzf build/tsrs/tsrs.tgz -C build/tsrs --strip-components 1
rm build/tsrs/tsrs.tgz
chmod +x build/tsrs/tsrs* 2>/dev/null || true
echo "tsrs $VERSION is in build/tsrs"
