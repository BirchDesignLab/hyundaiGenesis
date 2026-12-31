"""Read a small level-7 road sample from the verified North American map.

Local coordinates, feature codes and first display names stay in the private
snapshot. The desktop renderer approximates scale, paint and text placement.
"""
from math import cos, floor, isfinite, radians
import struct
import zlib

from gen4lab.areas import polygons


DIRECTORY = "Data/Nation/NA/Map/VIT_NA.hafp"
GRID = 4000
LIMIT = 4 * 1024 * 1024
CHICAGO = (41.882, -87.631)
JUNCTION = (41.875, -87.6452)
RIVER = (41.8873, -87.632)


def grid(latitude, longitude):
    if not all(map(isfinite, (latitude, longitude))) or not (
            -172 <= longitude < -44 and 2280000 <= latitude * 360000 < 90 * 360000):
        raise ValueError("location outside the North American grid")
    return (longitude + 172) * 32, (latitude * 360000 - 2280000) / 7500


def read_at(stream, offset, size):
    stream.seek(offset)
    data = stream.read(size)
    if len(data) != size:
        raise ValueError("truncated map page")
    return data


def inflate(data):
    if len(data) < 5:
        raise ValueError("short tile header")
    length, = struct.unpack_from("<I", data)
    if length > LIMIT:
        raise ValueError("oversize tile")
    reader = zlib.decompressobj()
    try:
        result = reader.decompress(data[4:], length + 1)
    except zlib.error as exc:
        raise ValueError("invalid compressed tile") from exc
    if len(result) != length or not reader.eof or reader.unused_data:
        raise ValueError("tile length mismatch")
    return result


def directory(stream):
    header = read_at(stream, 0, 516)
    if (header[:32].rstrip(b"\0") != b"FORMAT_VERSION_03.08.04" or
            struct.unpack_from("<4i", header, 128) != (-61920000, 2280000, -15840000, 33000000)):
        raise ValueError("unsupported map grid")
    start = 4 * struct.unpack_from("<I", header, 512)[0]
    info = read_at(stream, start, 172)
    if (struct.unpack_from("<6H", info) != (15024, 10, 5, 3, 8, 344) or
            struct.unpack_from("<5H", info, 162) != (GRID, GRID, GRID, GRID, 526)):
        raise ValueError("unsupported level-7 directory")
    return start


def tile(stream, files, start, x, y):
    """Each directory tier uses a different origin. Offsets are in words."""
    if not (0 <= x < 4096 and 0 <= y < 4096):
        return b""
    block = x // 256 + 16 * (y // 256)
    key, offset, words = struct.unpack("<IIH", read_at(stream, start + 526*2 + block*10, 10))
    if offset == 0xffffffff:
        return b""
    part = key >> 16
    if key & 0xffff != 0x3800 + block or not 1 <= part <= 8 or words != 96:
        raise ValueError("invalid map block")
    section = x//32 % 8 + 8 * (y//64 % 4)
    page, words = struct.unpack("<IH", read_at(stream, start + 2*offset + 6*section, 6))
    if page == 0xffffffff:
        return b""
    if words != 8194:
        raise ValueError("invalid tile index size")
    record = x % 32 + 32 * (y % 64)
    pos, size = struct.unpack("<II", read_at(stream, page*2 + 4 + 8*record, 8))
    if pos == 0xffffffff:
        return b""
    if size >> 24 != 1 or (size & 0xffffff) > LIMIT:
        raise ValueError("unsupported tile encoding")
    with files[f"{DIRECTORY}{part:02}"].open("rb") as payload:
        return inflate(read_at(payload, pos*2, size & 0xffffff))


def packed(x, y):
    return (x | y << 12).to_bytes(3, "little")


def read_line(data, pos, end):
    if pos + 10 > end:
        raise ValueError("truncated line header")
    header, field, skip = struct.unpack_from("<IHH", data, pos)
    # E543 CRoadUnit::Next, GetCount and pGetPts. Lengths are in words.
    following = pos + 2 * ((header >> 14) & 0xffff)
    count = field & 0x7fff
    start = pos + skip*2
    stop = start + count*3
    if count < 2 or skip < 5 or stop + 6 > following or following > end:
        raise ValueError("invalid line dimensions")
    points = []
    for offset in range(start, stop, 3):
        value = int.from_bytes(data[offset:offset+3], "little")
        x, y = value & 4095, value >> 12
        if max(x, y) > GRID:
            raise ValueError("coordinate outside tile")
        points.append((x, y))

    # The six-byte footer encodes the bounds of the LAST segment only.
    (x, y), (u, v) = points[-2:]
    footer = packed(min(x, u), min(y, v)) + packed(max(x, u), max(y, v))
    if data[following-6:following] != footer:
        raise ValueError("line footer mismatch")
    return points, following


def text_pool(data):
    """Locate the optional string pool after the other parcel frames."""
    if len(data) < 8 or data[7] == 0xff or (data[1] >> 5 & 3) in (1, 2):
        return None
    flags = data[1]
    if not flags & 1:
        return None
    # MAINMAPDISTHEADER_TEXTPTR. Pointers are relative to the parcel.
    pos = 12 + 2*bool(flags & 16) + 2*bool(flags & 8) + 4*bool(flags & 4) + 6*bool(flags & 2)
    if pos + 6 > 2 * data[0] or pos + 6 > len(data):
        raise ValueError("truncated text directory")
    offset, words = struct.unpack_from("<IH", data, pos)
    start = offset * 2
    if start < 2 * data[0] or start + 2 * words != len(data):
        raise ValueError("invalid text pool bounds")
    return start


def road_name(data, pos, pool):
    """First display string only. Do not walk speech records or aliases."""
    if pool is None:
        return ""
    end = pos + 2 * struct.unpack_from("<H", data, pos + 6)[0]
    cursor = pos + 8

    def word():
        nonlocal cursor
        if cursor + 2 > end:
            raise ValueError("name field overlaps road vertices")
        cursor += 2
        return struct.unpack_from("<H", data, cursor - 2)[0]

    # MULTILINKHEADER_NAMEOFFSETPTR follows optional attributes, a link ID
    # and a variable number of route number references.
    flags = word()
    if flags & 0x200:
        return ""
    second = word() if flags & 1 else 0
    if second & 1:
        word()
    extended = word() if second & 2 else 0
    if flags & 0x800:
        cursor += 6
    if not flags & 0x400:
        cursor += 2 * (1 + (extended >> 11 if extended else second >> 14))
    at = pool + word() * (4 if data[2] & 8 else 2)
    if at + 2 > len(data) or at + 2 + data[at] > len(data):
        raise ValueError("street name outside text pool")
    raw = data[at+2:at+2+data[at]].rstrip(b"\0")
    # The English, French and Spanish samples use single-byte text. Leave
    # unrecognized languages and control bytes out of the preview.
    if data[at+1] not in (2, 47, 52):
        return ""
    name = raw.decode("cp1252", errors="replace").strip()
    return name if name.isprintable() and "\ufffd" not in name else ""


def records(data):
    if not data or (len(data) >= 4 and (data[1] >> 5 & 3) in (1, 2)):
        return
    if len(data) < 8:
        raise ValueError("truncated road tile")
    # ParcelGetRoadFrame uses the high byte of the second word pair.
    if data[7] == 0xff:
        return
    base = 2 * data[7]
    if base < 12 or base + 6 > len(data):
        raise ValueError("unsupported road tile")
    flags, size = struct.unpack_from("<HI", data, base)
    classes = flags >> 10 & 15
    first = base + 2 * (flags & 255)
    end = base + 2 * size
    # E543 ROADDISTHEADER_DISPCLSMANRECPTR skips optional sections.
    optional = (not flags & 0x4000) + bool(flags & 0x100) + bool(flags & 0x200)
    table = base + 6 + 6 * optional
    if (flags & 0x8000 or classes != 8 or table + classes*6 != first
            or not first <= end <= len(data)):
        raise ValueError("invalid road directory")
    groups = []
    for rank in range(classes):
        offset, count = struct.unpack_from("<IH", data, table + 6*rank)
        count &= 0x1fff
        if count:
            groups.append((base + offset*2, rank, count))
    if not groups or groups[0][0] != first:
        raise ValueError("unexpected start of road groups")
    for i, (pos, rank, count) in enumerate(groups):
        # A two-byte group prefix immediately precedes every first record.
        stop = groups[i+1][0] if i+1 < len(groups) else end
        if not pos + 2 < stop <= end:
            raise ValueError("invalid road group order")
        pos += 2
        for _ in range(count):
            points, following = read_line(data, pos, stop)
            yield rank, points, pos
            pos = following
        if pos != stop:
            raise ValueError("road count disagrees with group boundary")


def lines(data):
    for rank, points, _ in records(data):
        yield rank, points


def sample(files, location=None):
    """Build four adjoining tiles around a public example or explicit location."""
    latitude, longitude = location or CHICAGO
    gx, gy = grid(latitude, longitude)
    left, bottom = floor(gx - 0.5), floor(gy - 0.5)
    groups = [[] for _ in range(8)]
    names = [[] for _ in groups]
    areas = {}
    edges = [set(), set()]
    tiles = []
    with files[DIRECTORY].open("rb") as stream:
        start = directory(stream)
        for dx, dy in ((0, 0), (1, 0), (0, 1), (1, 1)):
            x, y = left + dx, bottom + dy
            raw = tile(stream, files, start, x, y)
            count = 0
            pool = text_pool(raw)
            for rank, points, pos in records(raw):
                path = []
                for px, py in points:
                    u, v = px + dx*GRID, py + dy*GRID
                    if u == GRID:
                        edges[dx].add(("x", v))
                    if v == GRID:
                        edges[dy].add(("y", u))
                    path.extend((u, 2*GRID - v))
                groups[rank].append(path)
                names[rank].append(road_name(raw, pos, pool))
                count += 1
            for category, code, points in polygons(raw, GRID):
                path = []
                for px, py in points:
                    path.extend((px + dx*GRID, (2-dy)*GRID - py))
                areas.setdefault((category, code), []).append(path)
            tiles.append([x, y, count])
    if not any(groups):
        raise ValueError("no level-7 road data around this location")

    def view(name, lat, lon):
        x, y = grid(lat, lon)
        return [name, round((x-left)*GRID), round((bottom+2-y)*GRID)]

    views = [view("Local roads" if location else "Chicago Loop", latitude, longitude)]
    if not location:
        views.append(view("Chicago River", *RIVER))
        views.append(view("Chicago interchange", *JUNCTION))
    return dict(grid=GRID, aspect=1.5 * cos(radians(latitude)), views=views,
                names=names, areas=[[c, k, paths] for (c, k), paths in sorted(areas.items())],
                groups=groups, tiles=tiles, joined=len(edges[0] & edges[1]),
                unmatched=len(edges[0] ^ edges[1]))
