"""Read level-7 background geometry. The viewer needs outlines, not meshes."""
import struct


def _group(data, start, end, tag, grid):
    kind, count = tag >> 14, tag & 0x3fff
    polygon = kind == 2
    if kind not in (1, 2) or not count or start + (4 if polygon else 2) > end:
        raise ValueError("invalid background group")
    vertices, = struct.unpack_from("<H", data, start)
    triangles = struct.unpack_from("<H", data, start + 2)[0] if polygon else 0
    points = start + (4 if polygon else 2)
    mesh = points + ((3 * vertices + 1) & ~1)
    pos = mesh + 6 * triangles
    used = faces = 0
    for _ in range(count):
        # CBgUnit::pResetGraphicData / pNextGraphicData. Each record selects
        # a slice of the group's point pool and, for areas, triangle pool.
        minimum = 12 if polygon else 8
        if pos + minimum > end:
            raise ValueError("truncated background record")
        flags, index, length = struct.unpack_from("<HHH", data, pos)
        following = pos + 2 * (flags & 31)
        if not flags & 32 or not pos + minimum <= following <= end:
            raise ValueError("invalid background feature record")
        if index != used or length < (3 if polygon else 2) or index + length > vertices:
            raise ValueError("invalid background point range")
        used += length
        if polygon:
            first, size = struct.unpack_from("<HH", data, pos + 6)
            if size and (first != faces or first + size > triangles):
                raise ValueError("invalid triangle range")
            for at in range(mesh + 6 * first, mesh + 6 * (first + size), 2):
                if not index <= struct.unpack_from("<H", data, at)[0] < used:
                    raise ValueError("triangle leaves its polygon")
            faces += size
            code, = struct.unpack_from("<H", data, pos + 10)
            outline = []
            for at in range(points + 3 * index, points + 3 * used, 3):
                n = int.from_bytes(data[at:at+3], "little")
                x, y = n & 4095, n >> 12
                if x > grid or y > grid:
                    raise ValueError("background point outside tile")
                outline.append((x, y))
            yield code, outline
        pos = following
    if pos != end or used != vertices or faces != triangles:
        raise ValueError("background group boundary mismatch")


def _sector(data, start, end, grid):
    if start + 4 > end:
        raise ValueError("truncated background sector")
    words, flags = struct.unpack_from("<HH", data, start)
    count = (flags >> 7) & 255
    pos = start + words * 2
    if words not in (2 + 4 * count, 6 + 4 * count) or pos > end:
        raise ValueError("invalid background directory")
    for i in range(count):
        offset, size = struct.unpack_from("<II", data, start + 4 + 8*i)
        stop = pos + 2 * size
        if start + 2 * offset != pos or not size or stop > end:
            raise ValueError("invalid background class bounds")
        groups, category = data[pos:pos+2]
        first = pos + 2 + 6 * groups
        if not groups or first > stop:
            raise ValueError("invalid background class header")
        for j in range(groups):
            entry = pos + 2 + 6*j
            tag, rel = struct.unpack_from("<HI", data, entry)
            last = stop if j + 1 == groups else pos + 2 * struct.unpack_from("<I", data, entry+8)[0]
            if pos + 2*rel != first or not first < last <= stop:
                raise ValueError("invalid background group order")
            for code, outline in _group(data, first, last, tag, grid):
                yield category, code, outline
            first = last
        pos = stop
    # Optional spatial indexes after the final class are not drawing records.


def polygons(data, grid):
    """Yield (raw class, feature code, local points) for each type-2 area."""
    if not data or (len(data) >= 4 and (data[1] >> 5 & 3) in (1, 2)):
        return
    if len(data) < 12:
        raise ValueError("truncated background tile")
    offset = int.from_bytes(data[4:7], "little")
    if offset == 0xffffff:
        return
    base = offset * 2
    names, = struct.unpack_from("<I", data, 8)
    end = min(len(data), 2 * names)
    if data[1] in (5, 6, 7) and len(data) >= 20:
        end = min(end, 2 * struct.unpack_from("<I", data, 16)[0])
    if base < 2 * data[0] or base + 2 > end:
        raise ValueError("invalid background frame")
    if not data[2] & 4:
        yield from _sector(data, base + 2, end, grid)
        return
    # The split flag selects a directory of ten-byte sector descriptors.
    count = data[base]
    pos = base + 2 + 10 * count
    if count != 25 or pos > end:
        raise ValueError("invalid split background frame")
    for i in range(count):
        offset, length = struct.unpack_from("<II", data, base + 4 + 10*i)
        if offset == 0xffffffff:
            continue
        stop = pos + 2 * length
        if base + 2*offset != pos or stop > end:
            raise ValueError("invalid background sector bounds")
        yield from _sector(data, pos, stop, grid)
        pos = stop
