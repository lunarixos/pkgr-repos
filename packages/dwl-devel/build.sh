#!/bin/sh
set -eu

stage=$1
work=$2
sdk=/usr/lib/lunarix/base-devel
sysroot="$stage$sdk/sysroot"
desktop=/usr/lib/lunarix/desktop/lib
archive=wlroots0.20-0.20.2-1-x86_64.pkg.tar.zst
digest=8b1da3fbf29cc45908d8de771bd22a5813b298a9049462df5b8952f23c3ffb8f

if [ -n "${PKGR_SOURCE_CACHE:-}" ]; then
    archive_path="$PKGR_SOURCE_CACHE/$archive"
else
    archive_path="$work/$archive"
    curl -fLsS --max-time 60 \
        "https://archive.archlinux.org/packages/w/wlroots0.20/$archive" -o "$archive_path"
fi
printf '%s  %s\n' "$digest" "$archive_path" | sha256sum -c -
bsdtar -xf "$archive_path" -C "$work" usr/include/wlroots-0.20 usr/share/licenses

install -d "$sysroot/usr/include" "$sysroot/usr/lib/pkgconfig" "$sysroot/usr/share" "$sysroot/usr/bin"
cp -a "$work/usr/include/wlroots-0.20" "$sysroot/usr/include/"
cp -a /usr/include/libdrm /usr/include/pixman-1 /usr/include/xkbcommon /usr/include/wayland-protocols "$sysroot/usr/include/"
cp /usr/include/wayland*.h /usr/include/libinput.h /usr/include/libudev.h /usr/include/xf86drm*.h "$sysroot/usr/include/"
cp -a /usr/share/wayland /usr/share/wayland-protocols "$sysroot/usr/share/"

for name in libdrm libinput pixman-1 wayland-client wayland-server xkbcommon; do
    # The SDK links shared libraries. The private requirements describe static linking.
    sed '/^Requires\.private:/d' "/usr/lib/pkgconfig/$name.pc" > "$sysroot/usr/lib/pkgconfig/$name.pc"
done
install -m644 /usr/share/pkgconfig/wayland-protocols.pc "$sysroot/usr/lib/pkgconfig/wayland-protocols.pc"
install -m644 /usr/lib/pkgconfig/wayland-scanner.pc "$sysroot/usr/lib/pkgconfig/wayland-scanner.pc"

for entry in drm:2 input:10 pixman-1:0 wayland-client:0 wayland-server:0 xkbcommon:0; do
    library="lib${entry%:*}.so"
    ln -s "$desktop/$library.${entry##*:}" "$sysroot/usr/lib/$library"
done
ln -s "$desktop/libwlroots-0.20.so" "$sysroot/usr/lib/libwlroots-0.20.so"

cat > "$sysroot/usr/lib/pkgconfig/wlroots-0.20.pc" <<'PC'
prefix=/usr
libdir=${prefix}/lib
includedir=${prefix}/include

Name: wlroots-0.20
Description: Wayland compositor library
Version: 0.20.2
Requires: wayland-server, libdrm, pixman-1, xkbcommon, libinput
Libs: -L${libdir} -lwlroots-0.20 -Wl,-rpath-link,/usr/lib/lunarix/desktop/lib -Wl,--disable-new-dtags,-rpath,/usr/lib/lunarix/desktop/lib
Cflags: -I${includedir}/wlroots-0.20
PC

install -Dm755 /usr/bin/wayland-scanner "$stage$sdk/libexec/wayland-scanner"
cat > "$sysroot/usr/bin/wayland-scanner" <<'WRAPPER'
#!/bin/sh
sdk=/usr/lib/lunarix/base-devel
runtime="$sdk/sysroot/usr/lib"
exec "$runtime/ld-linux-x86-64.so.2" --library-path "$runtime" "$sdk/libexec/wayland-scanner" "$@"
WRAPPER
chmod 755 "$sysroot/usr/bin/wayland-scanner"

install -d "$stage/usr/share/licenses/dwl-devel"
cp -a "$work/usr/share/licenses/." "$stage/usr/share/licenses/dwl-devel/"
for package in libdrm libinput libxkbcommon pixman wayland wayland-protocols; do
    if [ -d "/usr/share/licenses/$package" ]; then
        cp -a "/usr/share/licenses/$package" "$stage/usr/share/licenses/dwl-devel/"
    fi
done
