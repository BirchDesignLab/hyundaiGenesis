"""Build and read back only a new private, regular-file FAT32 guest image."""
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import time
import zlib

from card.fat_ls import Fat32
from gen4lab import compatibility, skins
from gen4lab.vm.host import LAB, tools_env


CARD = LAB / "media/stock.img"
SIZE = 32_000_000_000
START = 2048


def mbr():
    sector = bytearray(512)
    struct.pack_into("<B3sB3sII", sector, 446, 0, b"\x20\x21\0", 12,
                     b"\xfe\xff\xff", START, SIZE // 512 - START)
    sector[510:] = b"\x55\xaa"
    return bytes(sector)


class VirtualCard(Fat32):
    """Read long cluster chains in contiguous runs, bounded by the lab layout."""
    def __init__(self, image):
        if (image.resolve() != image or not image.is_file() or image.stat().st_size != SIZE):
            raise ValueError("expected a 32 GB private image file")
        super().__init__(image)
        try:
            if (self._read(0, 512) != mbr() or self.base != START * 512 or
                    self.bps != 512 or self.spc != 64 or
                    not self.base < self.fat_off < self.data_off < (32 << 20)):
                raise ValueError("unexpected guest partition or FAT geometry")
            self.clusters = (SIZE - self.data_off) // self.csize
            self.table = self._read(self.fat_off, (self.clusters + 2) * 4)
        except Exception:
            self.f.close()
            raise

    def chain(self, cluster):
        seen = set()
        while cluster < 0x0ffffff8:
            if cluster in seen or not 2 <= cluster < self.clusters + 2:
                raise ValueError("broken guest FAT chain")
            seen.add(cluster)
            yield cluster
            cluster = struct.unpack_from("<I", self.table, 4 * cluster)[0] & 0x0fffffff

    def read(self, first, size=None, limit=None):
        # Only used for directory entries and the release manifest.
        return super().read(first, size, min(limit or (1 << 20), 1 << 20))

    def extents(self, first, size):
        if size == 0 and first == 0:
            return
        start = count = 0
        for c in self.chain(first):
            if count and (c != start + count or count == 128):
                length = count * self.csize
                if size <= length:
                    raise ValueError("excess FAT chain")
                yield self.data_off + (start - 2) * self.csize, length
                size -= length
                count = 0
            if not count:
                start = c
            count += 1
        if not (count - 1) * self.csize < size <= count * self.csize or count == 0:
            raise ValueError("guest file and cluster count disagree")
        yield self.data_off + (start - 2) * self.csize, size

    def blocks(self, first, size, pool=None, stop=None):
        # DrvFS round trips dominate large files. Read ahead at most eight
        # 4 MiB runs. Only the caller walks the FAT and combines CRCs.
        pending = deque()
        for i, (offset, length) in enumerate(self.extents(first, size)):
            if i % 32 == 0 and stop is not None and stop.exists():
                raise InterruptedError("live session closed during card read-back")
            if pool is None or (not i and length == size):
                yield self._read(offset, length)
                continue
            pending.append(pool.submit(os.pread, self.f.fileno(), length, offset))
            if len(pending) == 8:
                yield pending.popleft().result()
        while pending:
            yield pending.popleft().result()

    def files(self, cluster, folder=""):
        if folder.count("/") > 12:
            raise ValueError("unexpected FAT directory depth")
        for name, directory, first, size, _ in self.listdir(cluster):
            if "/" in name or "\\" in name:
                raise ValueError("ambiguous guest name")
            path = folder + name.casefold()
            if directory:
                yield from self.files(first, path + "/")
            else:
                yield path, first, size


def inventory(pack):
    expected = {name.casefold(): entry for name, entry in pack.entries.items()}
    manifest = pack.manifest.read_bytes()
    manifest_name = pack.manifest.name.casefold()
    expected[manifest_name] = len(manifest), zlib.crc32(manifest)
    return expected, manifest_name, manifest


def verify(pack, path=CARD, stop=None, progress=None):
    expected, manifest_name, manifest = inventory(pack)
    checked = {}
    total = sum(length for length, _ in expected.values())
    consumed = reported = 0
    # Always drain in-flight reads before closing the card, including on cancellation.
    fs = VirtualCard(path)
    with fs.f, (ThreadPoolExecutor(6) if hasattr(os, "pread") else nullcontext()) as pool:
        for name, first, size in fs.files(fs.root):
            if stop is not None and stop.exists():
                raise InterruptedError("live session closed during card read-back")
            if name not in expected or size != expected[name][0]:
                raise ValueError(f"unexpected file, duplicate or length mismatch in virtual card: {name}")
            if name == manifest_name and fs.read(first, size) != manifest:
                raise ValueError("virtual card manifest changed")
            crc = length = 0
            for block in fs.blocks(first, size, pool, stop):
                length += len(block)
                crc = zlib.crc32(block, crc)
                if progress is not None:
                    consumed += len(block)
                    percent = min(99, consumed * 100 // max(total, 1))
                    if percent > reported:
                        progress(percent)
                        reported = percent
            if expected.pop(name) != (length, crc):
                raise ValueError(f"virtual card read-back mismatch: {name}")
            checked[name] = [length, crc]
        if expected:
            raise ValueError(f"missing {len(expected)} files on virtual card")
    if progress is not None:
        progress(100)
    print(f"Read back stock manifest and all {len(pack.entries)} payloads from FAT32.", flush=True)
    return checked


def card_stamp():
    info = CARD.stat()
    return [info.st_size, info.st_mtime_ns]


def send_readback(pack, stream, stop):
    """Read every payload natively. The one-use pipe terminates at the WSL runner."""
    def update(percent):
        if percent < 100:
            stream.write(f"{percent}\n".encode("ascii"))
            stream.flush()

    started = time.monotonic()
    stamp = card_stamp()
    checked = verify(pack, path=CARD, stop=stop, progress=update)
    if card_stamp() != stamp:
        raise ValueError("virtual card changed during read-back")
    message = dict(card=stamp, files=checked, epoch=time.time(), elapsed=time.monotonic() - started)
    stream.write(json.dumps(message).encode("ascii") + b"\n")
    stream.flush()


def receive_readback(pack, stream, stop, progress):
    """Cross-check Windows results against WSL's own release, FAT and card identity."""
    stamp = card_stamp()
    last = 0
    while True:
        line = stream.readline(1 << 20)
        if stop.exists():
            raise InterruptedError("live session closed during card read-back")
        if not line.endswith(b"\n"):
            raise ValueError("incomplete desktop read-back")
        if len(line) <= 3 and line[:-1].isdigit() and last < int(line) <= 99:
            last = int(line)
            progress(last)
        else:
            break
    result = json.loads(line)
    now = time.time()
    received = time.monotonic()
    if (last != 99 or not isinstance(result, dict) or result.get("card") != stamp or
            not isinstance(result.get("files"), dict) or type(result.get("epoch")) is not float or
            type(result.get("elapsed")) is not float or not 0 <= result["elapsed"] < 86400 or
            not abs(result["epoch"] - now) <= 300 or stream.read(1)):
        raise ValueError("invalid desktop read-back or PC clock out of range")
    expected, manifest_name, manifest = inventory(pack)
    files = result["files"]
    fs = VirtualCard(CARD)
    with fs.f:
        for name, first, size in fs.files(fs.root):
            measured = files.pop(name, None)
            entry = expected.pop(name, None)
            if (not entry or measured != list(entry) or size != entry[0] or
                    sum(n for _, n in fs.extents(first, size)) != size):
                raise ValueError(f"desktop read-back differs from release or FAT: {name}")
            if name == manifest_name and fs.read(first, size) != manifest:
                raise ValueError("virtual card manifest changed")
    if files or expected or card_stamp() != stamp:
        raise ValueError("incomplete inventory or virtual card changed")
    progress(100)
    print(f"Confirmed Windows read-back of manifest and {len(pack.entries)} payloads.", flush=True)
    return result["epoch"] - now, result["elapsed"] + (time.monotonic() - received)


def build(pack):
    if CARD.exists() or CARD.is_symlink():
        raise FileExistsError(f"will not overwrite {CARD}")
    if set(pack.entries) != set(pack.files):
        raise ValueError("unexpected download inventory")
    CARD.parent.mkdir(exist_ok=True)
    if CARD.parent.resolve() != CARD.parent or shutil.disk_usage(CARD.parent).free < SIZE + (1 << 30):
        raise OSError("expected a private media directory with at least 34 GB free")
    # No output path parameter, mount, loop device or block-device operation.
    with tempfile.TemporaryDirectory(dir=CARD.parent) as folder:
        image = Path(folder) / "new.img"
        with image.open("xb") as out:
            out.write(mbr())
            out.truncate(SIZE)
        subprocess.run(["mkfs.fat", f"--offset={START}", "-h", str(START),
                        "-F", "32", "-s", "64", "-S", "512", image], check=True)
        for item in sorted(pack.manifest.parent.iterdir()):
            print(f"Copying {item.name}", flush=True)
            subprocess.run([LAB / "build/usr/bin/mcopy", "-i", f"{image}@@{START * 512}",
                            "-smp", item, "::/"], check=True, stdin=subprocess.DEVNULL)
        verify(pack, image)
        CARD.hardlink_to(image)


def version_offset(path=CARD):
    """A deliberate guest shell read of this small file serves as a trace control."""
    fs = VirtualCard(path)
    try:
        first, _, _ = fs.find("BIN/G45/Navi_Version_New.txt")
        return fs.data_off + (first - 2) * fs.csize
    finally:
        fs.f.close()


def ranges(pack, recipe_path=None):
    """Resolve and compare the four unfragmented style files on this lab disk."""
    originals = pack.skins()
    changes = {}
    if recipe_path:
        recipe = skins.read_recipe(recipe_path)
        skins.experiment(LAB.parent, originals, recipe, check=True)
        changes, _ = skins.compile_recipe(originals, recipe)
        if set(changes) != {skin.name for skin in originals.values()}:
            raise ValueError("the VM experiment needs all four skins")
    spans = {}
    fs = VirtualCard(CARD)
    try:
        files = {name: (first, size) for name, first, size in fs.files(fs.root)}
        for skin in originals.values():
            first, size = files[f"{skins.SKIN_DIR}/{skin.name}".casefold()]
            chain = list(fs.chain(first))
            offset = fs.data_off + (first - 2) * fs.csize
            if (chain != list(range(first, first + len(chain))) or offset < compatibility.IMAGE_SIZE
                    or size != len(skin.data) or fs.read(first, size) != skin.data):
                raise ValueError("unexpected or fragmented guest style")
            spans[skin.name] = (offset, skin.data, changes.get(skin.name, skin.data))
    finally:
        fs.f.close()
    return spans


def overlay(run, spans):
    """Create a temporary QCOW2 child. Compare every materialized byte with its parent."""
    img = LAB / "vm/usr/bin/qemu-img"
    io = LAB / "vm/usr/bin/qemu-io"
    env = tools_env()
    child = run / "styles.qcow2"
    if child.exists() or child.is_symlink():
        raise FileExistsError(child)
    subprocess.run([img, "create", "-q", "-f", "qcow2", "-F", "raw", "-b", CARD, child],
                   env=env, check=True)
    expected = {}
    for i, (offset, original, edited) in enumerate(spans.values()):
        if len(original) != len(edited):
            raise ValueError("style size changed")
        expected.update({offset + k: value for k, value in enumerate(edited) if value != original[k]})
        name = f"style{i}"
        (run / name).write_bytes(edited)
        subprocess.run([io, "-f", "qcow2", "-c", f"write -q -s {name} {offset} {len(edited)}",
                        child], check=True, cwd=run, env=env)
    # No allocation outside the expected areas may introduce a difference.
    mapping = json.loads(subprocess.check_output([img, "map", "--output=json", "-f", "qcow2", child], env=env))
    actual = {}
    with CARD.open("rb") as base, child.open("rb") as edit:
        for row in mapping:
            if row["depth"] != 0:
                continue
            if not row["data"] or row["length"] > 2 << 20 or "offset" not in row:
                raise ValueError("unexpected QCOW2 extent")
            base.seek(row["start"])
            edit.seek(row["offset"])
            a, b = base.read(row["length"]), edit.read(row["length"])
            if len(a) != len(b) or len(b) != row["length"]:
                raise ValueError("short QCOW2 read")
            actual.update({row["start"] + i: val for i, val in enumerate(b) if a[i] != val})
    if not actual or actual != expected:
        raise ValueError("virtual disk differences do not match the RGB edits")
    print(f"Verified {len(actual)} edited bytes in a temporary QCOW2 overlay.", flush=True)
