#!/bin/sh
set -eu

stage=$1
work=$2
version=3.3.2
archive=eudev-$version.tar.gz
digest=ccd413076d331ca0e59a33e6f0e1613fba117af7d8a27d34530e88825ba24579

if [ -n "${PKGR_SOURCE_CACHE:-}" ] && [ -r "$PKGR_SOURCE_CACHE/$archive" ]; then
    archive_path="$PKGR_SOURCE_CACHE/$archive"
else
    archive_path="$work/$archive"
    curl -fLsS --max-time 90 \
        "https://github.com/eudev-project/eudev/releases/download/v$version/$archive" -o "$archive_path"
fi
printf '%s  %s\n' "$digest" "$archive_path" | sha256sum -c -
tar -xzf "$archive_path" -C "$work"
cd "$work/eudev-$version"

# Audio driver loading remains with the optional audio package's udev rules.
CFLAGS="${CFLAGS:--O2 -g0}" ./configure --prefix=/usr --libdir=/usr/lib \
    --sysconfdir=/etc --runstatedir=/run --disable-static --disable-selinux \
    --disable-tpm2 --disable-manpages --disable-kmod --disable-blkid --disable-systemd-hwdb
make -j"${PKGR_JOBS:-4}"
make DESTDIR="$work/install" install

upstream="$work/install/usr"
install -Dm755 -s "$upstream/sbin/udevd" "$stage/usr/lib/udev/udevd"
install -Dm755 -s "$upstream/bin/udevadm" "$stage/usr/lib/lunarix/desktop/bin/udevadm"
install -Dm755 -s "$upstream/lib/libudev.so.1" "$stage/usr/lib/lunarix/desktop/lib/libudev.so.1"
install -Dm644 "$upstream/lib/udev/rules.d/60-input-id.rules" "$stage/usr/lib/udev/rules.d/60-input-id.rules"

install -d "$stage/usr/lib/udev/hwdb.d"
for file in 60-input-id.hwdb 60-evdev.hwdb 60-keyboard.hwdb; do
    install -m644 "$upstream/lib/udev/hwdb.d/$file" "$stage/usr/lib/udev/hwdb.d/$file"
done
"$upstream/bin/udevadm" hwdb --update --strict --usr --root="$stage"

launcher() {
    install -d "$(dirname "$stage/$1")"
    cat > "$stage/$1" <<WRAPPER
#!/bin/sh
runtime=/usr/lib/lunarix/runtime
exec "\$runtime/ld-linux-x86-64.so.2" --library-path "\$runtime" "$2" "\$@"
WRAPPER
    chmod 755 "$stage/$1"
}
launcher usr/bin/udevadm /usr/lib/lunarix/desktop/bin/udevadm
launcher usr/sbin/udevd /usr/lib/udev/udevd

install -Dm644 COPYING "$stage/usr/share/licenses/udev/COPYING"
cp -a LICENSES "$stage/usr/share/licenses/udev/"
