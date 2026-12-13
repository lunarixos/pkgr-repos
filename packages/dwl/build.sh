#!/bin/sh
set -eu

stage=$1
work=$2
recipe=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
revision=98bea2c27f99c549023fb394bfd983a439d8ccb9
checksum=635c1c352c32f2e69d7acf95053ed6178e8614b51485f221bae78255b0bf3e3d
archive=dwl-0.9.tar.gz

if [ -n "${PKGR_SOURCE_CACHE:-}" ]; then
    source_archive=$PKGR_SOURCE_CACHE/$archive
else
    source_archive=$work/$archive
    curl -fLsS --max-time 60 "https://codeberg.org/dwl/dwl/archive/$revision.tar.gz" \
        -o "$source_archive"
fi
printf '%s  %s\n' "$checksum" "$source_archive" | sha256sum -c -
tar -xzf "$source_archive" -C "$work"
cd "$work/dwl"
if [ -f "$recipe/config.h" ]; then
    cp "$recipe/config.h" config.h
fi

runtime=/usr/lib/lunarix/runtime
make -j"${PKGR_JOBS:-2}" VERSION=0.9 \
    LDFLAGS="-Wl,--dynamic-linker=$runtime/ld-linux-x86-64.so.2,-rpath,$runtime"
make VERSION=0.9 PREFIX=/usr DESTDIR="$stage" install
install -Dm644 LICENSE "$stage/usr/share/licenses/dwl/LICENSE"
