#!/bin/sh
set -eu
stage=$1
work=$2
archive=vulkan-nouveau-1:26.3.1-3-x86_64.pkg.tar.zst
if [ -n "${PKGR_SOURCE_CACHE:-}" ]; then
    cp "$PKGR_SOURCE_CACHE/$archive" "$work/nvk.zst"
else
    curl -fsSL --proto '=https' "https://archive.archlinux.org/packages/v/vulkan-nouveau/$archive" -o "$work/nvk.zst"
fi
echo "46b5b115a15afa5357099e207694cd5dd57d32dc5259e3146d88a584555b38d5  $work/nvk.zst" | sha256sum -c -
bsdtar -xf "$work/nvk.zst" -C "$work"
desktop="$stage/usr/lib/lunarix/desktop"
install -Dm755 "$work/usr/lib/libvulkan_nouveau.so" "$desktop/lib/libvulkan_nouveau.so"
install -Dm755 /usr/lib/libxcb-keysyms.so.1 "$desktop/lib/libxcb-keysyms.so.1"
install -Dm644 "$work/usr/share/vulkan/icd.d/nouveau_icd.json" "$stage/usr/share/vulkan/icd.d/nouveau_icd.json"
mkdir -p "$desktop/dri"
for driver in nouveau zink; do
    ln -s libdril_dri.so "$desktop/dri/${driver}_dri.so"
done
firmware=/usr/lib/firmware/nvidia/ga104
for file in "$firmware"/gsp/*-570.144.bin.zst "$firmware"/acr/* "$firmware"/gr/* "$firmware"/sec2/* "$firmware"/nvdec/*; do
    install -Dm644 "$file" "$stage/lib/firmware/nvidia/ga104/${file#"$firmware"/}"
done
licenses="$stage/usr/share/licenses/nouveau"
install -Dm644 /usr/share/licenses/linux-firmware-nvidia/LICENCE.nvidia "$licenses/LICENCE.nvidia"
install -Dm644 /usr/share/licenses/xcb-util-keysyms/LICENSE "$licenses/xcb-util-keysyms"
install -Dm644 "$work/usr/share/licenses/vulkan-nouveau/license.rst" "$licenses/mesa.rst"
mkdir -p "$stage/etc/modules-load.d"
echo nouveau > "$stage/etc/modules-load.d/nouveau.conf"
