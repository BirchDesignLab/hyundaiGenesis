"""Correlate the three G45 menu images with the 7200 palettes, offline."""
import base64
from collections import Counter
from itertools import permutations
import math
import re
import struct
import zlib

from firmware import theme_image
from gen4lab.skins import THEMES

PACKAGE = "BIN/G45/DH_45NA.expkg"


def resources(data):
    if len(data) < 20:
        raise ValueError("truncated GKPG header")
    magic, version, count, size, _ = struct.unpack_from("<4sIIII", data)
    cursor = 20 + count * 72
    if (magic, version) != (b"GKPG", 1) or cursor + size != len(data):
        raise ValueError("inconsistent GKPG header")
    result = {}
    for i in range(count):
        raw, start, length = struct.unpack_from("<64sII", data, 20 + i * 72)
        name = raw.partition(b"\0")[0].decode("ascii").replace("\\", "/")
        if not name or name in result or start != cursor or start + length > len(data):
            raise ValueError("invalid GKPG resource index")
        result[name] = data[start:start + length]
        cursor += length
    if cursor != len(data):
        raise ValueError("unaccounted GKPG data")
    return result


def language(data):
    if len(data) < 4:
        raise ValueError("truncated language header")
    count, units = struct.unpack_from("<HH", data)
    base = 4 + count * 36
    if base + units * 2 != len(data):
        raise ValueError("invalid language table length")
    labels = {}
    for i in range(count):
        field, pos, size = struct.unpack_from("<32sHH", data, 4 + i * 36)
        key = field.partition(b"\0")[0].decode("ascii")
        if not key.startswith("LID_SET_"):
            continue
        if not size or pos + size > units or key in labels:
            raise ValueError("invalid language entry")
        text = data[base + 2 * pos:base + 2 * (pos + size)].decode("utf-16le")
        if not text.endswith("\0"):
            raise ValueError("unterminated label")
        labels[key] = text[:-1]
    return labels


def layout(data):
    """Join captions to preview controls by both horizontal bounds and record spacing."""
    if data[:4] != b"LIUX":
        raise ValueError("unexpected menu layout")
    pictures, labels = {}, {}
    for match in re.finditer(rb"map_st[0-9]+\0", data):
        pos = match.start()
        if pos < 12:
            raise ValueError("truncated map preview")
        x, y, w, h = struct.unpack_from("<4H", data, pos - 8)
        if x in pictures or (y, w, h) != (202, 212, 224):
            raise ValueError("unexpected map preview geometry")
        pictures[x] = (match[0][:-1].decode("ascii"), pos)
    for match in re.finditer(rb"LID_SET_(?:MILK|CAFFE_LATTE|MOCHA)\0", data):
        pos = match.start()
        if pos < 44:
            raise ValueError("truncated map caption")
        x, y, w, h = struct.unpack_from("<4H", data, pos - 40)
        if x in labels or (y, w, h) != (160, 212, 26):
            raise ValueError("unexpected map caption geometry")
        labels[x] = (match[0][:-1].decode("ascii"), pos)
    if len(pictures) != 3 or pictures.keys() != labels.keys():
        raise ValueError("missing or ambiguous preview pairing")
    rows = []
    for x in sorted(pictures):
        picture, pos = pictures[x]
        label, label_pos = labels[x]
        if label_pos != pos + 308 or (rows and pos != rows[-1]["offset"] + 636):
            raise ValueError("inconsistent map menu record pitch")
        rows.append(dict(asset=picture, offset=pos, labelKey=label, x=x))
    if len({r["labelKey"] for r in rows}) != 3 or len({r["asset"] for r in rows}) != 3:
        raise ValueError("duplicate map menu labels or images")
    return rows


def atlas(data, wanted):
    """Decode only requested RGBA rectangles from a G45 eXUI sprite sheet."""
    if len(data) < 4:
        raise ValueError("truncated atlas header")
    count = struct.unpack_from("<I", data)[0]
    start = 4 + count * 104
    if start + 16 > len(data):
        raise ValueError("truncated atlas index")
    w, h, bpp, size = struct.unpack_from("<4I", data, start)
    if not (0 < w <= 2048 and 0 < h <= 2048 and bpp == 4 and start + 16 + size == len(data)):
        raise ValueError("invalid atlas dimensions or payload size")
    boxes = {}
    for i in range(count):
        p = 4 + i * 104
        name = data[p:p + 32].partition(b"\0")[0].decode("ascii")
        if name not in wanted:
            continue
        x, y, width, height = struct.unpack_from("<4H", data, p + 32)
        if name in boxes or x + width > w or y + height > h or not width or not height:
            raise ValueError("invalid atlas rectangle")
        boxes[name] = (x, y, width, height)
    if not boxes:
        return
    stream = zlib.decompressobj()
    try:
        pixels = stream.decompress(data[start + 16:], w * h * 4 + 1)
    except zlib.error as exc:
        raise ValueError("invalid compressed atlas") from exc
    if len(pixels) != w * h * 4 or not stream.eof or stream.unused_data:
        raise ValueError("incomplete or oversized atlas pixels")
    for name, (x, y, width, height) in boxes.items():
        raw = b"".join(pixels[4*(j*w+x):4*(j*w+x+width)] for j in range(y, y + height))
        yield name, width, height, raw


def previews(package):
    parts = resources(package)
    labels = language(parts["Res/English.exlag"])
    rows = layout(parts["Res/eXUI.exlyt"])
    wanted = {row["asset"]: row for row in rows}
    for name, blob in parts.items():
        if not name.endswith(".exats"):
            continue
        for asset, w, h, raw in atlas(blob, wanted):
            row = wanted[asset]
            if (w, h) != (212, 224) or "image" in row:
                raise ValueError("ambiguous menu preview")
            counts = Counter(raw[i:i+3] for i in range(0, len(raw), 4) if raw[i+3] == 255)
            top = counts.most_common(3)
            if len(top) < 3:
                raise ValueError("not enough distinct preview colours")
            row.update(label=labels[row["labelKey"]], atlas=name,
                       colours=["#" + rgb.hex() for rgb, _ in top],
                       counts=[n for _, n in top],
                       image=base64.b64encode(theme_image.png(w, h, raw)).decode("ascii"))
    if any("image" not in row for row in rows):
        raise ValueError("missing map previews")
    return rows


def base_colours(skins):
    """Rows identify a shared key, not necessarily a unique feature in a map."""
    groups = []
    for name in THEMES:
        skin = skins[name]
        table = {}
        for s in skin.styles:
            if s.kind != 1 or s.count != 1:
                continue
            p = s.field(0)
            if skin.data[p+3] == 255:
                table[skin.identity(s)] = skin.data[p:p+3]
        groups.append(table)
    common = set.intersection(*(set(group) for group in groups))
    if not common:
        raise ValueError("no shared opaque area style keys")
    return [[group[key] for group in groups] for key in sorted(common)]


def rank(preview, shared, channels=(0, 1, 2)):
    """Score every injective assignment. One common key per colour rank.

    No fitted gain, colour correction, tuning on names or assumed style IDs.
    Samples and results are per-channel RMS units from 0 to 255.
    """
    scores = []
    for order in permutations(range(len(THEMES)), len(preview)):
        total = 0
        for samples in zip(*preview):
            total += min(sum((row[idx][ch] - rgb[ch]) ** 2
                             for idx, rgb in zip(order, samples) for ch in channels)
                         for row in shared)
        scores.append((math.sqrt(total / (len(preview) * len(preview[0]) * len(channels))),
                       tuple(THEMES[i] for i in order)))
    return sorted(scores)


def infer(rows, skins):
    samples = [[bytes.fromhex(colour[1:]) for colour in row["colours"]] for row in rows]
    if len(samples) != 3 or any(len(group) != 3 for group in samples):
        raise ValueError("expected three colours for each of three map previews")
    shared = base_colours(skins)
    scores = rank(samples, shared)
    error, best = scores[0]
    # Cross-check each independent choice without enforcing one theme per label.
    choices = []
    for row, sample, theme in zip(rows, samples, best):
        first, second = rank([sample], shared)[:2]
        if first[1] != (theme,) or first[0] >= second[0]:
            raise ValueError("ambiguous independent map colour match")
        choices.append(dict(row, theme=theme, error=round(first[0], 2),
                            nextTheme=second[1][0], nextError=round(second[0], 2)))
    # Check whether any single channel favours a different assignment.
    for channels in ((0,), (1,), (2,)):
        first, second = rank(samples, shared, channels)[:2]
        if first[1] != best or first[0] >= second[0]:
            raise ValueError("ambiguous per-channel map colour match")
    night, = set(THEMES) - set(best)
    # Compare brightness on the same keys, separately from the assignment.
    dimmer = sum(sum(row[THEMES.index(night)]) < min(sum(row[THEMES.index(theme)]) for theme in best)
                 for row in shared)
    if error >= scores[1][0] or night != "SIMPLENIGHT" or dimmer <= len(shared) / 2:
        raise ValueError("ambiguous day/night palettes")
    return {"choices": choices, "shared": len(shared), "trials": len(scores), "error": round(error, 2),
            "runnerUp": round(scores[1][0], 2), "night": night, "dimmer": dimmer}
