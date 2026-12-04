#!/usr/bin/env bash
# Read-only image of the car's map card, with the card's own ID registers.
#
# Why: Hyundai's update rewrites this card and the head unit only accepts the
# car's own card. A whole-card image plus the CID is the only way back.
#
# This script never writes to the card. It marks the device read-only in the
# kernel before reading anything, and stops if that does not take.
#
# Use a built-in SD slot (device shows as /dev/mmcblkN). A USB reader
# (/dev/sdX) hides the CID; the script will still image but says so.
#
#   sudo scripts/card/image-card.sh                 # list candidate devices
#   sudo scripts/card/image-card.sh /dev/mmcblk0    # image it
#   sudo scripts/card/image-card.sh /dev/mmcblk0 /some/out/dir
#
# Before inserting: card in a micro-to-SD adapter, adapter's tab slid to LOCK.
# If the desktop offers to open the card, decline.

set -euo pipefail

die()  { echo "STOP: $*" >&2; exit 1; }
note() { echo ">> $*"; }

[[ $EUID -eq 0 ]] || die "run with sudo"
for t in lsblk blockdev dd sha256sum fdisk findmnt; do
  command -v "$t" >/dev/null || die "missing tool: $t"
done

if [[ $# -lt 1 ]]; then
  echo "Whole disks on this machine (pick the ~16 GB removable one):"
  lsblk -d -o NAME,SIZE,RO,RM,TRAN,MODEL
  echo
  echo "Then: sudo $0 /dev/<name>"
  exit 0
fi

DEV=$1
NAME=$(basename "$DEV")
REPO=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
OUT=${2:-"$REPO/private/card/$(date +%F)"}

[[ -b $DEV ]] || die "$DEV is not a block device"
[[ $(lsblk -dno TYPE "$DEV") == disk ]] || die "$DEV is a partition; give the whole card (e.g. /dev/mmcblk0)"

# Never the machine's own disk.
while read -r mp; do
  case "$mp" in
    /|/boot|/boot/*|/home|/usr|/var|"[SWAP]") die "$DEV holds $mp; that is this computer's disk" ;;
  esac
done < <(lsblk -nro MOUNTPOINT "$DEV" | sed '/^$/d')

SIZE=$(blockdev --getsize64 "$DEV")
GB=$((SIZE / 1000000000))
note "$DEV is $SIZE bytes (~${GB} GB)"
if (( GB < 14 || GB > 17 )); then
  read -r -p "Expected a 16 GB card. Continue with this device? [y/N] " a
  [[ $a == y || $a == Y ]] || die "not the card"
fi

mkdir -p "$OUT"
LOG="$OUT/imaging.log"
exec > >(tee -a "$LOG") 2>&1
note "started $(date -Is) on $(hostname), kernel $(uname -r)"
note "output: $OUT"

# 1. Read-only first, before anything reads the card.
blockdev --setro "$DEV"
for p in $(lsblk -nro NAME "$DEV" | tail -n +2); do blockdev --setro "/dev/$p" || true; done
[[ $(blockdev --getro "$DEV") == 1 ]] || die "could not mark $DEV read-only"
note "kernel read-only flag set"
note "reader's write-protect sense (1 = adapter tab locked): $(cat "/sys/block/$NAME/ro" 2>/dev/null || echo unknown)"

# 2. If the desktop already mounted it, record how, then unmount.
MOUNTED_RW=no
while read -r src mp opts; do
  [[ -n ${src:-} ]] || continue
  note "was mounted: $src on $mp ($opts)"
  [[ ",$opts," == *",rw,"* ]] && MOUNTED_RW=yes
  umount "$src" || die "could not unmount $src"
done < <(findmnt -rno SOURCE,TARGET,OPTIONS | grep -E "^${DEV}p?[0-9]* " || true)
if [[ $MOUNTED_RW == yes ]]; then
  note "WARNING: the card was mounted read-write before this script ran."
  note "         The filesystem may have been touched. Recorded here; imaging continues."
fi

# 3. The card's own registers. These are identifiers: they stay in private/.
IDS="$OUT/card-ids.txt"
SYS="/sys/block/$NAME/device"
if [[ $NAME == mmcblk* && -r $SYS/cid ]]; then
  for f in cid csd scr ssr ocr name manfid oemid serial date hwrev fwrev type; do
    [[ -r $SYS/$f ]] && printf '%s: %s\n' "$f" "$(cat "$SYS/$f")"
  done > "$IDS"
  note "card registers saved ($(wc -l < "$IDS") lines), CID included"
else
  echo "no CID: $DEV is not a native SD/MMC device (USB reader?)" > "$IDS"
  note "WARNING: no CID available through this reader. Image is still worth having;"
  note "         the CID needs a built-in slot."
fi

# 4. The image. No conv=noerror: a read error should stop us, not hide in the file.
IMG="$OUT/genesis-map-card.img"
[[ -e $IMG ]] && die "$IMG already exists; move it or pass another output dir"
note "reading the whole card (expect several minutes)"
dd if="$DEV" of="$IMG" bs=4M conv=fsync status=progress
[[ $(stat -c %s "$IMG") == "$SIZE" ]] || die "image size does not match the card"

# 5. Hash the file, then hash the card again. Equal means a stable, complete read.
note "hashing image"
H_IMG=$(sha256sum "$IMG" | cut -d' ' -f1)
note "hashing card (second full read)"
H_DEV=$(sha256sum "$DEV" | cut -d' ' -f1)
printf '%s  %s\n' "$H_IMG" "$(basename "$IMG")" > "$OUT/SHA256SUMS"
if [[ $H_IMG == "$H_DEV" ]]; then
  note "verified: image and card agree ($H_IMG)"
else
  note "MISMATCH: image $H_IMG vs card $H_DEV"
  note "Keep the image, do not trust it yet. Likely a flaky reader or a failing card."
fi

# 6. Layout, hidden partitions included.
fdisk -l "$IMG" > "$OUT/partitions.txt" 2>&1 || true
cat "$OUT/partitions.txt"

chmod a-w "$IMG"
if [[ -n ${SUDO_USER:-} ]]; then
  chown -R "$SUDO_USER": "$OUT"
  # mkdir -p ran as root: hand back the parents it may have created too.
  for d in "$REPO/private" "$REPO/private/card"; do
    [[ -d $d && $OUT == "$d"/* ]] && chown "$SUDO_USER": "$d"
  done
fi

note "done $(date -Is)"
note "Eject, take the card out of the adapter, and put it back in the car."
[[ $H_IMG == "$H_DEV" ]] || exit 2
