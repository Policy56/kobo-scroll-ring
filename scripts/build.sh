#!/bin/bash
# Build libbtpt.so and KoboRoot.tgz with the NickelTC toolchain, then the
# release files, into dist/. Run it inside NickelTC:
#
#   docker run --rm -v "$PWD:/src" ghcr.io/pgaskin/nickeltc:1 bash /src/scripts/build.sh
#   powershell -File scripts\build_wsl.ps1      (WSL distribution "nickeltc")
#
# VERSION defaults to "git describe" (for example v1.0.0).
set -e
export PATH="/tc/arm-nickel-linux-gnueabihf/bin:$PATH"
SRC="$(cd "$(dirname "$0")/.." && pwd)"

# Build in a Linux-side copy: faster on a Windows drive, and no file mode or
# ownership trouble with the mounted sources.
rm -rf /root/build && mkdir -p /root/build && cp -r "$SRC" /root/build/src
cd /root/build/src
git config --global --add safe.directory '*' 2>/dev/null || true
VERSION="${VERSION:-$(git describe --tags --always 2>/dev/null || echo dev)}"
echo "Building kobo-scroll-ring $VERSION"

make clean >/dev/null 2>&1 || true
make VERSION="$VERSION"
make koboroot
arm-nickel-linux-gnueabihf-readelf -d libbtpt.so | grep -E 'NEEDED|SONAME|RPATH'
tar -tzvf KoboRoot.tgz

mkdir -p "$SRC/dist"
cp KoboRoot.tgz libbtpt.so "$SRC/dist/"
python3 scripts/package.py "$SRC/dist" "$VERSION"
