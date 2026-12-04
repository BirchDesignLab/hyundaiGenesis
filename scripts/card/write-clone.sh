#!/usr/bin/env bash
# Write a saved map-card image onto a SPARE SD card, for a copy-card test.
#
# The car's own card must never be written. Before writing, this script reads
# the target's CID from sysfs and refuses if it matches any CID in the
# protected-ID files you pass (the card-ids.txt saved when the original was
# imaged), or if the CID cannot be read at all.
#
#   sudo scripts/card/write-clone.sh IMAGE DEVICE PROTECT_IDS [PROTECT_IDS...]
#
#   IMAGE        the card image to write
#   DEVICE       whole SD device in a built-in slot, e.g. /dev/mmcblk0
#   PROTECT_IDS  card-ids.txt file(s) with a "cid: <hex>" line for each card
#                that must never be written
#
# Optional environment:
#   SUMS=path/SHA256SUMS   check the image against this before anything else
#   OUT=dir                where the spare's registers go
#                          (default: private/card/<date>-spare/)
#
# Refuses if: not root; device not a whole disk; not a native SD device
# (mmcblkN with type SD); any partition holds this computer's system mounts;
# device smaller than the image; CID unreadable or protected; write-protected.
# Asks you to type the device name before writing.
#
# It does not back up the spare. Do that first if it holds anything you want.

set -euo pipefail

die()  { echo "STOP: $*" >&2; exit 1; }
note() { echo ">> $*"; }

[[ $EUID -eq 0 ]] || die "run with sudo"
[[ $# -ge 3 ]] || die "usage: $0 IMAGE DEVICE PROTECT_IDS [PROTECT_IDS...]"
for t in lsblk blockdev dd cmp sha256sum findmnt umount sync; do
  command -v "$t" >/dev/null || die "missing tool: $t"
done

IMG=$1; DEV=$2; shift 2
PROTECT=("$@")
NAME=$(basename "$DEV")
SYS="/sys/block/$NAME/device"
REPO=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
OUT=${OUT:-"$REPO/private/card/$(date +%F)-spare"}

# 1. The image.
[[ -f $IMG ]] || die "$IMG not found"
IMG_SIZE=$(stat -c %s "$IMG")
if [[ -n ${SUMS:-} ]]; then
  want=$(awk -v f="$(basename "$IMG")" '$2==f || $2=="*"f {print $1}' "$SUMS")
  [[ -n $want ]] || die "no entry for $(basename "$IMG") in $SUMS"
  note "hashing image against $SUMS"
  got=$(sha256sum "$IMG" | cut -d' ' -f1)
  [[ $got == "$want" ]] || die "image hash $got does not match $want"
  note "image hash matches"
fi

# 2. The device: a whole, native SD card.
[[ -b $DEV ]] || die "$DEV is not a block device"
[[ $(lsblk -dno TYPE "$DEV") == disk ]] || die "$DEV is not a whole disk"
[[ $NAME == mmcblk[0-9]* ]] || die "$DEV is not a built-in SD slot device (mmcblkN); a USB reader hides the CID"
[[ $(cat "$SYS/type" 2>/dev/null) == SD ]] || die "$DEV does not report type SD"

# 3. Never a disk this computer runs from.
while read -r mp; do
  case "$mp" in
    /|/boot|/boot/*|/home|/home/*|/usr|/var|"[SWAP]") die "$DEV holds $mp; that is this computer's disk" ;;
  esac
done < <(lsblk -nro MOUNTPOINTS "$DEV" | sed '/^$/d')
for m in / /boot /boot/efi /home; do
  src=$(findmnt -nno SOURCE "$m" 2>/dev/null || true)
  [[ -n $src ]] || continue
  pk=$(lsblk -nso NAME "$src" 2>/dev/null | tail -1 || true)
  [[ $pk == "$NAME" ]] && die "$m lives on $DEV"
done

# 4. Size.
DEV_SIZE=$(blockdev --getsize64 "$DEV")
(( DEV_SIZE >= IMG_SIZE )) || die "$DEV ($DEV_SIZE bytes) is smaller than the image ($IMG_SIZE bytes)"

# 5. CID: readable, and not a protected card.
[[ -r $SYS/cid ]] || die "cannot read the CID of $DEV"
CID=$(tr -d '[:space:]' < "$SYS/cid" | tr 'A-F' 'a-f')
[[ $CID =~ ^[0-9a-f]{32}$ ]] || die "CID of $DEV is unreadable or malformed"
for f in "${PROTECT[@]}"; do
  [[ -r $f ]] || die "cannot read protected-ID file $f"
  p=$(awk -F': *' '$1=="cid"{print $2}' "$f" | tr -d '[:space:]' | tr 'A-F' 'a-f')
  [[ $p =~ ^[0-9a-f]{32}$ ]] || die "no valid cid line in $f"
  [[ $p == "$CID" ]] && die "$DEV is a protected card ($f). Not writing."
done
note "CID read; not a protected card"

# 6. Write-protect (adapter lock tab).
[[ $(cat "/sys/block/$NAME/ro" 2>/dev/null || echo 1) == 0 ]] || die "$DEV is write-protected (lock tab on?)"
blockdev --getro "$DEV" | grep -qx 0 || die "$DEV is marked read-only in the kernel"

lsblk -o NAME,SIZE,TYPE,TRAN,MOUNTPOINTS "$DEV"
note "about to OVERWRITE $DEV ($DEV_SIZE bytes) with $IMG ($IMG_SIZE bytes)"
read -r -p "Type the device name ($NAME) to erase it: " a
[[ $a == "$NAME" ]] || die "not confirmed"

# 7. Unmount every partition, then write.
while read -r p; do
  while read -r mp; do
    [[ -n $mp ]] && { note "unmounting /dev/$p from $mp"; umount "/dev/$p"; }
  done < <(findmnt -rno TARGET -S "/dev/$p" || true)
done < <(lsblk -nro NAME "$DEV")
lsblk -nro MOUNTPOINTS "$DEV" | grep -q . && die "something on $DEV is still mounted"

note "writing (started $(date -Is))"
dd if="$IMG" of="$DEV" bs=4M conv=fsync status=progress
sync
note "write done $(date -Is)"

# 8. Verify: read back exactly the image's length. Drop caches so it comes from the card.
blockdev --flushbufs "$DEV"
echo 3 > /proc/sys/vm/drop_caches
note "verifying"
if cmp -n "$IMG_SIZE" "$IMG" "$DEV"; then
  RESULT=PASS
else
  RESULT=FAIL
fi
note "verify: $RESULT"

# 9. The spare's registers. Identifiers: they stay in private/.
mkdir -p "$OUT"
for f in cid csd scr ssr ocr name manfid oemid serial date hwrev fwrev type; do
  [[ -r $SYS/$f ]] && printf '%s: %s\n' "$f" "$(cat "$SYS/$f")"
done > "$OUT/spare-card-ids.txt"
{
  echo "Spare card written $(date -Is) from $(basename "$IMG") ($IMG_SIZE bytes)."
  echo "Spare capacity: $DEV_SIZE bytes. Verify: $RESULT."
  echo "Bytes past the image length were not touched."
} > "$OUT/spare-note.txt"
[[ -n ${SUDO_USER:-} ]] && chown -R "$SUDO_USER": "$OUT"
note "registers saved in $OUT"

# 10. Release the card. A built-in SD slot cannot be powered off or ejected
# from software, so: flush, make sure nothing (e.g. the desktop's automounter
# reacting to the new partition table) has mounted it, then say it is safe.
sync
blockdev --flushbufs "$DEV" || true
while read -r p; do
  while read -r mp; do
    [[ -n $mp ]] && { note "automounted again: /dev/$p on $mp; unmounting"; umount "/dev/$p"; }
  done < <(findmnt -rno TARGET -S "/dev/$p" || true)
done < <(lsblk -nro NAME "$DEV")
if lsblk -nro MOUNTPOINTS "$DEV" | grep -q .; then
  note "WARNING: something on $DEV is still mounted; unmount it before removing the card"
else
  note "flushed and unmounted. Safe to remove. Set the lock tab before handling the card."
fi
[[ $RESULT == PASS ]] || exit 2
