#!/bin/sh
set -eu
name=$(sed -n 's/^name=//p' "$(dirname "$0")/package.info")
install -d "$1/usr/share/doc/$name"
printf 'Provided by the Lunarix mango-desktop package.\n' > "$1/usr/share/doc/$name/package.txt"
