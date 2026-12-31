#!/usr/bin/env python3
"""Inspect Gen4 VIT_NA_Rendering_{MILK,LATTE,MOCHA}.hafmma resources.

  python -I scripts/firmware/rendering.py STD45_DIR [--html private/junctions.html]

Read the 01.04.04 index, check each record against the next offset, then
compare by numeric ID and chunk tag. The optional offline viewer contains
the original WebP bytes. Keep it private. No map geometry is rendered.
"""
import argparse
import base64
import json
from pathlib import Path
import struct


VARIANTS = ("MILK", "LATTE", "MOCHA")
IMAGE = 0x00078000
NIGHT = 0x10078000
METADATA = {0x80000000, 0x90000000}


def parse(buf):
    """Return {entry ID: {chunk tag: (absolute payload offset, bytes)}}."""
    if len(buf) < 256 or not buf.startswith(b"FORMAT_VERSION_01.04.04\0"):
        raise ValueError("expected a 01.04.04 rendering archive")
    # The file header uses 4-byte words. Record offsets are in 2-byte
    # units relative to the data section. Chunk lengths are byte counts.
    slots, start_words = struct.unpack_from("<II", buf, 116)
    end_words, footer_size = struct.unpack_from("<II", buf, 132)
    start, end = start_words * 4, end_words * 4
    if start != 256 + slots * 4 or start >= end or end + footer_size != len(buf):
        raise ValueError("inconsistent index, data or footer bounds")
    index = struct.unpack_from(f"<{slots}I", buf, 256)
    offsets = [(i, start + 2 * n) for i, n in enumerate(index) if n != 0xffffffff]
    if not offsets or offsets[0][1] != start:
        raise ValueError("missing initial record")
    entries = {}
    for k, (ident, pos) in enumerate(offsets):
        last = k + 1 == len(offsets)
        limit = end if last else offsets[k + 1][1]
        if not pos + 4 <= limit <= end:
            raise ValueError(f"entry {ident} has invalid bounds")
        words, name_len, size_bytes = struct.unpack_from("<HBB", buf, pos)
        cursor = pos + 2 * words
        name = pos + 4 + size_bytes
        if not size_bytes or size_bytes % 4 or cursor > limit or not 0 <= cursor - name - name_len <= 1:
            raise ValueError(f"entry {ident} has invalid record header")
        if buf[name:name + name_len] != str(ident).encode("ascii"):
            raise ValueError(f"entry {ident} disagrees with its index slot")
        lengths = struct.unpack_from(f"<{size_bytes // 4}I", buf, pos + 4)
        chunks = {}
        for length in lengths:
            if length < 8 or cursor + length > limit:
                raise ValueError(f"entry {ident} has an out-of-bounds chunk")
            tag, count = struct.unpack_from("<II", buf, cursor)
            if count != length - 8 or tag in chunks:
                raise ValueError(f"entry {ident} has an invalid chunk length or duplicate tag")
            payload = buf[cursor + 8:cursor + length]
            if tag in (IMAGE, NIGHT):
                if (len(payload) < 20 or payload[:4] != b"RIFF" or payload[8:12] != b"WEBP"
                        or struct.unpack_from("<I", payload, 4)[0] + 8 != count):
                    raise ValueError(f"entry {ident} has an invalid WebP wrapper")
            elif tag not in METADATA or count not in (8, 12):
                raise ValueError(f"entry {ident} has an unknown chunk 0x{tag:x}")
            chunks[tag] = cursor + 8, payload
            cursor += length
        # The last record may have a zero halfword before the aligned footer.
        if cursor != limit and not (last and limit - cursor == 2 and buf[cursor:limit] == b"\0\0"):
            raise ValueError(f"entry {ident} has unaccounted bytes")
        if IMAGE not in chunks:
            raise ValueError(f"entry {ident} has no primary image")
        entries[ident] = chunks
    return entries


def compare(archives):
    """Collapse shared images only after checking byte equality."""
    first = archives[0]
    if any(a.keys() != first.keys() for a in archives):
        raise ValueError("entry IDs differ across rendering archives")
    for ident, entry in first.items():
        group = [a[ident] for a in archives]
        if any(g.keys() != entry.keys() for g in group):
            raise ValueError(f"entry {ident} has different chunk tags across archives")
        scene = NIGHT in entry
        shared_tag = NIGHT if scene else IMAGE
        if any(g[shared_tag][1] != entry[shared_tag][1] for g in group):
            raise ValueError(f"entry {ident} has unexpected night or overlay differences")
        images = [g[IMAGE] for g in group] if scene else []
        images.append(entry[shared_tag])
        yield ident, images


def viewer_html(rows):
    template = Path(__file__).with_name("rendering.html").read_text(encoding="utf-8")
    data = [[ident, [[off, base64.b64encode(raw).decode("ascii")] for off, raw in images]]
            for ident, images in rows]
    return template.replace("/*RECORDS*/", json.dumps(data))


def write_viewer(out, rows):
    if out.suffix.lower() != ".html":
        raise ValueError("choose an .html output path")
    html = viewer_html(rows)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("x", encoding="utf-8") as stream:
        stream.write(html)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("directory", type=Path, help="STD45 or STD40 directory from the current download")
    ap.add_argument("--html", type=Path, help="create a new private, self-contained viewer")
    args = ap.parse_args()
    try:
        archives = [parse((args.directory / f"VIT_NA_Rendering_{v}.hafmma").read_bytes())
                    for v in VARIANTS]
        rows = list(compare(archives))
        scenes = [images for _, images in rows if len(images) > 1]
        distinct = sum(len({raw for _, raw in images[:-1]}) == len(VARIANTS) for images in scenes)
        print(f"{len(archives)} archives, {len(rows)} matching IDs, {len(scenes)} day/night pairs "
              f"per archive, {len(rows) - len(scenes)} shared overlays")
        print(f"{distinct} scenes with three distinct day images, all night images byte-identical")
        if args.html:
            write_viewer(args.html, rows)
            print(f"Private viewer: {args.html}")
    except (OSError, ValueError) as error:
        ap.error(str(error))


if __name__ == "__main__":
    main()
