"""Encode one complete little-endian RGB565 scanout as a private PNG."""
import struct
import zlib


WIDTH, HEIGHT = 800, 480
SIZE = WIDTH * HEIGHT * 2


def chunk(tag, data):
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))


def png(pixels):
    if len(pixels) != SIZE:
        raise ValueError("expected one complete virtual display frame")
    rows = bytearray()
    for y in range(HEIGHT):
        rows.append(0)  # PNG scanline filter
        start = y * WIDTH * 2
        for (word,) in struct.iter_unpack("<H", pixels[start:start + WIDTH * 2]):
            rows.extend(((word >> 11) * 255 // 31, (word >> 5 & 63) * 255 // 63, (word & 31) * 255 // 31))
    header = struct.pack(">IIBBBBB", WIDTH, HEIGHT, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) +
            chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))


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
