"""Cross-check the 7200 style files against their shared texture directory.

The slots below are candidate image IDs, inferred from the stock tables.
Checking them establishes structural consistency only.
"""
from collections import Counter
import struct

from firmware import skn_dump, theme_image


NAV = "STD4.NAM.HMC.260811.e7025f2"
IMAGE = "VIT_NA_STD4_THEME_IMAGE_7200.bin"
IMAGE_SLOTS = {
    0: (12, 24, 36), 1: (12,), 2: (24,), 3: (16,), 4: (12,),
    5: (12,), 6: (12,), 9: (40,),
}


def textures(buf):
    """Directory order, contiguous files and exact mip sizes, without decoding pixels."""
    if len(buf) < 16:
        raise ValueError("short texture directory")
    count, = struct.unpack_from("<I", buf)
    cursor = 16 + 64 * count
    if count == 0 or cursor > len(buf):
        raise ValueError("invalid texture count")
    counts = Counter()
    for i, (ident, size, pos) in enumerate(theme_image.entries(buf), 1):
        if ident != i or pos != cursor or size < 40 or pos + size > len(buf):
            raise ValueError(f"invalid texture entry {i}")
        a, b, w, h, channels, levels, fmt, target, length, c = theme_image.header(buf, pos)
        if ((a, b, c) != (48, 49, 50) or not w or not h or
                not 1 <= levels <= max(w, h).bit_length() or
                fmt != target or (channels, fmt) not in ((3, 0x1907), (4, 0x1908))):
            raise ValueError(f"unsupported texture header {ident}")
        if length != theme_image.mip_bytes(w, h, channels, levels) or size != 40 + length:
            raise ValueError(f"texture length mismatch {ident}")
        counts[channels] += 1
        cursor += size
    if cursor != len(buf):
        raise ValueError("trailing texture bytes")
    return dict(count=count, rgb=counts[3], rgba=counts[4], size=cursor)


def references(skin, count):
    if skn_dump.wname(skin.data, 0x60) != IMAGE:
        raise ValueError(f"unexpected texture file in {skin.name}")
    refs = Counter()
    roads = {}
    for ident, style in enumerate(skin.styles):
        for slot in IMAGE_SLOTS.get(style.kind, ()):
            value, = struct.unpack_from("<I", skin.data, style.offset + slot)
            if value > count:
                raise ValueError(f"texture index outside directory in {skin.name} #{ident}")
            if value:
                refs[value] += 1
                if style.kind == 2:
                    roads[ident] = value
    return dict(slots=sum(refs.values()), distinct=len(refs), roads=roads)


def inspect(nav, buf, skins):
    if nav != NAV:
        raise ValueError("unsupported G45 navigation version")
    result = textures(buf)
    result["file"] = IMAGE
    result["themes"] = {name: references(skin, result["count"]) for name, skin in skins.items()}
    return result
