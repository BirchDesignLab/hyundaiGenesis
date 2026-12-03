#!/bin/bash
# Extract an ext4 image without mounting it (debugfs rdump), for WSL/Linux. Read-only on the image.
#   extract_ext4.sh <image> <out dir>
# Writes the tree to <out dir> and a listing with modes/owners/symlinks to <out dir>.list,
# because a Windows-backed folder does not keep Unix permissions or symlinks.
set -eu
img="$1"; out="$2"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
debugfs -R "rdump / $tmp" "$img" 2>"$out.debugfs.log" || true
( cd "$tmp" && find . -printf '%M %U %G %s %p -> %l\n' | sed 's/ -> $//' | sort -k5 ) > "$out.list"
mkdir -p "$out"
# symlinks cannot be copied onto a Windows folder reliably; they are in the listing
( cd "$tmp" && find . -type d -exec mkdir -p "$out/{}" \; && find . -type f -exec cp --no-preserve=all "{}" "$out/{}" \; )
echo "files: $(find "$tmp" -type f | wc -l)  symlinks: $(find "$tmp" -type l | wc -l)  setuid/setgid: $(find "$tmp" -type f -perm /6000 | wc -l)"
