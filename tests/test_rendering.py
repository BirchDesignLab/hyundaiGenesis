"""Small synthetic archives for the indexed junction artwork reader."""
from pathlib import Path
import runpy
import struct
import tempfile
import unittest


RENDER = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts/firmware/rendering.py"))
IMAGE, NIGHT = RENDER["IMAGE"], RENDER["NIGHT"]
parse, compare = RENDER["parse"], RENDER["compare"]


def image(tag, marker):
    # Test just the container boundary. No encoded image is required.
    wrapper = b"RIFF" + struct.pack("<I", 14) + b"WEBPVP8 " + struct.pack("<I", 2) + marker
    return struct.pack("<II", tag, len(wrapper)) + wrapper


def record(ident, *chunks):
    lengths = b"".join(struct.pack("<I", len(c)) for c in chunks)
    header = struct.pack("<HBB", 3 + len(lengths) // 2, 1, len(lengths))
    return header + lengths + str(ident).encode("ascii") + b"\0" + b"".join(chunks)


def archive(day=b"aa", night=b"bb", mask=b"cc"):
    scene = record(1, image(IMAGE, day), image(NIGHT, night))
    overlay = record(3, image(IMAGE, mask))
    header = bytearray(256)
    prefix = b"FORMAT_VERSION_01.04.04\0"
    header[:len(prefix)] = prefix
    index = struct.pack("<4I", 0xffffffff, 0, 0xffffffff, len(scene) // 2)
    body = index + scene + overlay
    body += bytes(-len(body) % 4)
    struct.pack_into("<II", header, 116, 4, 68)
    struct.pack_into("<II", header, 132, 64 + len(body) // 4, 4)
    return bytes(header) + body + bytes(4)


class RenderingTests(unittest.TestCase):
    def test_sparse_index_and_original_offsets(self):
        raw = archive()
        entries = parse(raw)
        self.assertEqual(list(entries), [1, 3])
        for entry in entries.values():
            for offset, payload in entry.values():
                self.assertEqual(raw[offset:offset + len(payload)], payload)
                self.assertEqual(payload[:4], b"RIFF")

    def test_compare_keeps_day_variants_and_shares_night_and_mask(self):
        source = [parse(archive(day=c)) for c in (b"aa", b"ab", b"ac")]
        rows = dict(compare(source))
        self.assertEqual([p[-2:] for _, p in rows[1]], [b"aa", b"ab", b"ac", b"bb"])
        self.assertEqual([p[-2:] for _, p in rows[3]], [b"cc"])

    def test_unexpected_differences_cannot_be_hidden(self):
        for other in (parse(archive(night=b"!!")), parse(archive(mask=b"!!")), {}):
            with self.assertRaises(ValueError):
                list(compare([parse(archive()), parse(archive()), other]))

    def test_private_viewer_is_self_contained_and_never_replaces_a_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "private" / "view.html"
            rows = list(compare([parse(archive())] * 3))
            RENDER["write_viewer"](out, rows)
            html = out.read_text(encoding="utf-8")
            self.assertNotIn("/*RECORDS*/", html)
            self.assertIn("data:image/webp;base64,", html)
            self.assertNotIn("https://", html)
            with self.assertRaises(FileExistsError):
                RENDER["write_viewer"](out, [])
            self.assertEqual(out.read_text(encoding="utf-8"), html)

    def test_malformed_header_index_entry_chunk_and_riff(self):
        raw = archive()
        for offset in (0, 116, 132, 268, 272, 276, 284, raw.index(b"RIFF") - 4, raw.index(b"RIFF") + 4):
            corrupted = bytearray(raw)
            corrupted[offset] ^= 1
            with self.subTest(offset=offset), self.assertRaises(ValueError):
                parse(bytes(corrupted))
        with self.assertRaises(ValueError):
            parse(raw[:-1])


if __name__ == "__main__":
    unittest.main()
