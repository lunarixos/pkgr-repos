#!/bin/sh
set -eu

stage=$1
work=$2
recipe=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
revision=c9831d29ac1796375192ee4b9dddcc3c09ef1e44
archive="openrc-$revision.tar.gz"
checksum=f4b40712844a901467bcc1fe03bab1dbc1797bd9dec86a06d5647e80141eb651
libcap=${LUNARIX_LIBCAP:-/usr/lib/libcap.so.2}
libcap_checksum=5a9cb7758c22aee29eb8d5ee5ca1e887bceb3fb399272ffb9fbbfd44dc36c6a1
patchelf=${PATCHELF:-patchelf}

if [ -n "${PKGR_SOURCE_CACHE:-}" ]; then
    cp -- "$PKGR_SOURCE_CACHE/$archive" "$work/$archive"
else
    curl --fail --location --proto '=https' --retry 2 \
        "https://codeload.github.com/OpenRC/openrc/tar.gz/$revision" -o "$work/$archive"
fi
printf '%s  %s\n' "$checksum" "$work/$archive" | sha256sum -c -
printf '%s  %s\n' "$libcap_checksum" "$libcap" | sha256sum -c -
tar -xzf "$work/$archive" -C "$work"
source="$work/openrc-$revision"
output="$work/install"

meson setup "$work/build" "$source" --prefix=/usr --sysconfdir=/etc --bindir=/usr/bin --sbindir=bin \
    --libexecdir=/usr/libexec --default-library=static --strip \
    -Dpam=false -Daudit=disabled -Dselinux=disabled -Dsysvinit=false -Dpkgconfig=false
meson compile -C "$work/build" -j "${PKGR_JOBS:-2}"
DESTDIR="$output" meson install -C "$work/build" --no-rebuild

for program in openrc openrc-run rc-service rc-status rc-update start-stop-daemon supervise-daemon; do
    install -Dm755 "$output/usr/bin/$program" "$stage/usr/bin/$program"
done
install -d "$stage/usr/libexec" "$stage/usr/lib/lunarix/openrc"
cp -a "$output/usr/libexec/rc" "$stage/usr/libexec/"
install -m644 "$libcap" "$stage/usr/lib/lunarix/openrc/libcap.so.2"
for executable in "$stage/usr/bin/"* "$stage/usr/libexec/rc/bin/"* "$stage/usr/libexec/rc/sbin/"*; do
    if [ ! -L "$executable" ] && "$patchelf" --print-interpreter "$executable" >/dev/null 2>&1; then
        "$patchelf" --set-interpreter /usr/lib/lunarix/runtime/ld-linux-x86-64.so.2 \
            --set-rpath /usr/lib/lunarix/runtime:/usr/lib/lunarix/openrc "$executable"
    fi
done

install -Dm644 "$source/LICENSE" "$stage/usr/share/licenses/openrc/LICENSE"
for license in /usr/share/licenses/libcap/*; do
    [ ! -f "$license" ] || install -Dm644 "$license" "$stage/usr/share/licenses/openrc/libcap/${license##*/}"
done
install -Dm644 "$recipe/session/rc.conf" "$stage/etc/rc.conf"
install -Dm755 "$recipe/session/lunarix-session" "$stage/usr/bin/lunarix-session"
install -Dm755 "$recipe/session/session-services" "$stage/usr/libexec/lunarix/session-services"
for service in "$recipe/session/init.d/"*; do
    install -Dm755 "$service" "$stage/etc/user/init.d/${service##*/}"
done
