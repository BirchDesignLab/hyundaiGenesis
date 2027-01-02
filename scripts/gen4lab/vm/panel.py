"""Encode one complete little-endian RGB565 scanout as a private PNG."""
import struct
import zlib


WIDTH, HEIGHT = 800, 480
SIZE = WIDTH * HEIGHT * 2


_RED = bytes((hi >> 3) * 255 // 31 for hi in range(256))
_BLUE = bytes((lo & 31) * 255 // 31 for lo in range(256))
_GREEN_HI = bytes((hi & 7) << 3 for hi in range(256))
_GREEN_LO = bytes(lo >> 5 for lo in range(256))
_GREEN = bytes((value & 63) * 255 // 63 for value in range(256))


def _rgb(pixels):
    """Expand a scanout with the same byte tables for the viewer and captures."""
    if len(pixels) != SIZE:
        raise ValueError("expected one complete virtual display frame")
    lo, hi = pixels[0::2], pixels[1::2]
    green = (int.from_bytes(hi.translate(_GREEN_HI), "little") |
             int.from_bytes(lo.translate(_GREEN_LO), "little"))
    rgb = bytearray(WIDTH * HEIGHT * 3)
    rgb[0::3] = hi.translate(_RED)
    rgb[1::3] = green.to_bytes(WIDTH * HEIGHT, "little").translate(_GREEN)
    rgb[2::3] = lo.translate(_BLUE)
    return rgb


def ppm(pixels):
    return f"P6\n{WIDTH} {HEIGHT}\n255\n".encode("ascii") + _rgb(pixels)


def chunk(tag, data):
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))


def png(pixels):
    rgb = memoryview(_rgb(pixels))
    stride = WIDTH * 3
    encoder = zlib.compressobj()
    rows = bytearray()
    for start in range(0, len(rgb), stride):
        rows.extend(encoder.compress(b"\0" + rgb[start:start + stride]))
    rows.extend(encoder.flush())
    header = struct.pack(">IIBBBBB", WIDTH, HEIGHT, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) +
            chunk(b"IDAT", rows) + chunk(b"IEND", b""))


def save(log):
    raw = log.with_suffix(".rgb565")
    if raw.stat().st_size < SIZE or raw.stat().st_size > 3 * SIZE:
        return False
    with raw.open("rb") as src:
        for suffix in (".png", ".late.png", ".final.png"):
            frame = src.read(SIZE)
            if len(frame) < SIZE:
                break
            with log.with_suffix(suffix).open("xb") as out:
                out.write(png(frame))
    return True
