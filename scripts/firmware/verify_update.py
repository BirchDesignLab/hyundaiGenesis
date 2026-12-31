#!/usr/bin/env python3
"""Read-only consistency check for a Gen4 Navigation Updater download.

  python -I scripts/firmware/verify_update.py FOLDER [--reference ORIGINAL.ver]

Checks the exact file list, lengths and CRC32 values. A renamed download
directory is fine. A matching manifest alone cannot establish provenance,
compatibility with a particular car or acceptance by a head unit.
"""
import argparse
from pathlib import Path
import stat
import sys
import zlib


def parse_manifest(text, stem):
    lines = text.splitlines()
    header = lines[0].split("|") if lines else []
    if len(header) != 7 or header[0] != "+" or not header[2] or header[4] != stem:
        raise ValueError("invalid .ver header or package name")
    entries = {}
    seen = set()
    for number, line in enumerate(lines[1:], 2):
        fields = line.split("|")
        if len(fields) != 6:
            raise ValueError(f"line {number}: expected six fields")
        folder, name, file_id, crc, size, flag = fields
        root, *parts = folder.split("\\")
        parts.append(name)
        if root != stem or any(not p or p in (".", "..") or any(c in p for c in "/\\:")
                               for p in parts):
            raise ValueError(f"line {number}: invalid payload path")
        path = "/".join(parts)
        if path.casefold() in seen:
            raise ValueError(f"line {number}: duplicate payload {path}")
        seen.add(path.casefold())
        if not (file_id.isdecimal() and size.isdecimal() and flag == "1"
                and crc.removeprefix("-").isdecimal() and -(1 << 31) <= int(crc) < (1 << 32)):
            raise ValueError(f"line {number}: invalid file metadata")
        # This release stores CRC32 as a signed decimal integer.
        entries[path] = int(size), int(crc) & 0xffffffff
    if not entries:
        raise ValueError("empty manifest")
    return header[2], entries


def files_in(path):
    """Open only regular files discovered locally. Never follow a manifest path."""
    info = path.lstat()
    attributes = getattr(info, "st_file_attributes", 0)
    if stat.S_ISLNK(info.st_mode) or attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        raise ValueError(f"link or reparse point in update: {path}")
    if stat.S_ISREG(info.st_mode):
        yield path
    elif stat.S_ISDIR(info.st_mode):
        for child in path.iterdir():
            yield from files_in(child)
    else:
        raise ValueError(f"unexpected file type: {path}")


def check_file(path, size, crc):
    actual = path.stat().st_size
    if actual != size:
        return f"size {actual}, expected {size}"
    checksum = count = 0
    with path.open("rb") as stream:
        while block := stream.read(4 << 20):
            checksum = zlib.crc32(block, checksum)
            count += len(block)
    if count != size:
        return "file changed size during read"
    if checksum != crc:
        return f"CRC32 {checksum:08x}, expected {crc:08x}"
    return None


def inventory(folder, reference=None):
    files = {p.relative_to(folder).as_posix(): p for p in files_in(folder)}
    manifests = [s for s in files if "/" not in s and s.lower().endswith(".ver")]
    if len(manifests) != 1:
        raise ValueError(f"expected one .ver file at the root, found {len(manifests)}")
    manifest = files.pop(manifests[0])
    raw = manifest.read_bytes()
    if reference is not None and raw != reference.read_bytes():
        raise ValueError("manifest differs from the supplied reference")
    version, entries = parse_manifest(raw.decode("utf-8-sig"), manifest.stem)
    return manifest, version, entries, files


def verify(folder, reference=None):
    return verify_inventory(*inventory(folder, reference))


def verify_inventory(manifest, version, entries, files):
    print(f"Package {manifest.stem}  |  Software {version}", flush=True)
    extra = files.keys() - entries.keys()
    for name in sorted(extra):
        print(f"unlisted: {name}")
    passed = 0
    for name, (size, crc) in entries.items():
        error = check_file(files[name], size, crc) if name in files else "missing"
        if error:
            print(f"{name}: {error}")
        else:
            passed += 1
            if name == "Data/Nation/NA/Map/SDMODULE.bin":
                with files[name].open("rb") as stream:
                    print("Map", stream.read(128).rstrip(b"\0\r\n").decode("ascii"))
    print(f"Verified {passed}/{len(entries)} payloads by size and CRC32, {len(extra)} unlisted")
    return passed == len(entries) and not extra


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--reference", type=Path, help="require a byte-identical .ver file")
    args = parser.parse_args()
    try:
        return 0 if verify(args.folder, args.reference) else 1
    except (OSError, ValueError) as error:
        print(f"Cannot verify update: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
