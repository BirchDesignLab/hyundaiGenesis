"""Generated skin records with global IDs, reused styles and reordered tables."""
import contextlib
import io
from pathlib import Path
import runpy
import struct
import unittest


SKIN = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts/firmware/skn_dump.py"))
parse = SKIN["parse"]
fields = SKIN["colour_fields"]
by_key = SKIN["by_key"]


def road(red, prefix=b"\0\xaa\xaa\xaa"):
    return (prefix + bytes([red, 10, 20, 255]) + struct.pack("<f", 2.5)
            + prefix + bytes([30, 40, 50, 127]) + struct.pack("<f", 1.5) + bytes(16))


def make_skin(keys, roads):
    header = bytearray(0x260)
    header[:10] = b"REDSKIN#\x01\x0e"
    struct.pack_into("<HH", header, 0x22, 1, len(keys))
    struct.pack_into("<HH", header, 0x42, 1, len(roads))
    # The 28-byte type 1 record takes global ID 0. Roads start at ID 1.
    records = b"".join(struct.pack("<H28sH", 1, body, idx) for body, idx in [(b"area", 0), *keys])
    return bytes(header) + records + bytes(28) + b"".join(roads)


class SkinTests(unittest.TestCase):
    def test_both_road_fields_in_both_generations(self):
        for prefix in (b"\xcc" * 4, b"\xcd" * 4, b"\0\xaa\xaa\xaa"):
            with self.subTest(prefix=prefix):
                self.assertEqual(list(fields(2, road(1, prefix))),
                                 [(4, bytes([1, 10, 20, 255]), 2.5),
                                  (16, bytes([30, 40, 50, 127]), 1.5)])

    def test_fill_in_float_does_not_turn_image_id_into_colour(self):
        image = b"\0\xaa\xaa\xaa" + b"\xff" * 4 + b"\xcd" * 4 + struct.pack("<I", 250) + bytes(12)
        self.assertEqual(list(fields(4, image)), [(4, b"\xff" * 4, None)])

    def test_exact_key_diff_handles_reordering_and_unmatched_keys(self):
        a = parse(make_skin([(b"a", 1), (b"b", 2)], [road(1), road(2)]))
        b = parse(make_skin([(b"b", 1), (b"c", 2), (b"a", 3)], [road(2), road(3), road(1)]))
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            SKIN["diff"](a, b, 2)
        self.assertIn("2 matched keys, 0 left unmatched, 1 right unmatched", output.getvalue())
        self.assertIn("0 of 2 matched style references differ", output.getvalue())

    def test_offset_and_rgb_round_trip(self):
        raw = make_skin([(b"a", 1), (b"b", 1)], [road(50)])
        a, b = by_key(parse(raw), 2).values()
        self.assertEqual(a, b)
        (index, off, rec), = a
        self.assertEqual(index, 0)
        rel, rgba, _ = next(fields(2, rec))
        start = off + rel
        changed = raw[:start] + b"\x01\x02\x03" + raw[start + 3:]
        rec2 = parse(changed)[3][2][2][0]
        self.assertEqual(next(fields(2, rec2))[1], b"\x01\x02\x03\xff")
        self.assertEqual(changed[:start] + rgba[:3] + changed[start + 3:], raw)

    def test_invalid_lengths_and_magic(self):
        good = make_skin([(b"a", 1)], [road(1)])
        for raw in (good[:9], b"REDSKIN?" + good[8:], good[:0x261], good[:0x27f], good[:-1], good + b"x"):
            with self.subTest(length=len(raw)), self.assertRaises(ValueError):
                parse(raw)

    def test_wrong_table_and_ambiguous_key(self):
        with self.assertRaisesRegex(ValueError, "outside type"):
            parse(make_skin([(b"a", 0)], [road(1)]))
        with self.assertRaisesRegex(ValueError, "ambiguous"):
            by_key(parse(make_skin([(b"a", 1), (b"a", 2)], [road(1), road(2)])), 2)


if __name__ == "__main__":
    unittest.main()
