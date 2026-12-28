#!/bin/sh
# Fetches tsrs, a fast TypeScript compiler, for this machine into build/tsrs. Games need it. https://github.com/oxc-project/tsrs
# `fetch_tsrs.sh windows FOLDER` fetches the one for Windows into another folder.
set -e
cd "$(dirname "$0")/.."
VERSION=7.1.0
TO=${2:-build/tsrs}
case "${1:-$(uname -s)-$(uname -m)}" in
    Darwin-arm64) NAME=darwin-arm64; SUM=n+Wyajwi6dKXjlyUS7Qh3LVUbJTgUEi1y6C+/s0hMt+zzq/E5F0gtqC8WhUHbxhJeYFR7XFD3TzZVO/hC6n3Qg== ;;
    Linux-x86_64) NAME=linux-x64-gnu; SUM=V7kG7ZCcySzxBL5pGMbUhJjCkKvWqWLsnLijMHaaXMxTRl233RS2uezDWQEQPfn+fBtPSXDMCDmifLVh9G0Tvg== ;;
    windows) NAME=win32-x64; SUM=t8CVwCVu05ytGwcYdUv488VlPK/bOIiyO/6M/HCXVrW6vB/g8Yu2V82tpiqDzrOwb3C3BcCkEHTcIUFJfvgnKQ== ;;
    *) echo "there is no tsrs for $(uname -s) $(uname -m)"; exit 1 ;;
esac
mkdir -p "$TO"
curl -sSfL -o "$TO/tsrs.tgz" "https://registry.npmjs.org/@tsrs/$NAME/-/$NAME-$VERSION.tgz"
[ "$(openssl dgst -sha512 -binary "$TO/tsrs.tgz" | openssl base64 -A)" = "$SUM" ] || { echo "the download of tsrs is not the one that is expected"; rm "$TO/tsrs.tgz"; exit 1; }
tar -xzf "$TO/tsrs.tgz" -C "$TO" --strip-components 1
rm "$TO/tsrs.tgz"
chmod +x "$TO"/tsrs* 2>/dev/null || true
echo "tsrs $VERSION is in $TO"
