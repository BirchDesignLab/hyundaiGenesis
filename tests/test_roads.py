"""Manufactured road lines, parcels and directory pages. No map data needed."""
from io import BytesIO
from pathlib import Path
from struct import pack, pack_into
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import zlib

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from gen4lab import roads


def parcel(flags=0x601b, rank=7):
    # Optional word pairs both before and after the vertex array.
    base = 24
    start = base + 2*(flags & 255)
    pos = start + 2
    data = bytearray(pos + 32)
    data[0], data[1], data[7] = 10, 5, base//2
    pack_into("<HI", data, base, flags, (len(data)-base)//2)
    pack_into("<IH", data, start-48+rank*6, (start-base)//2, 1)
    pack_into("<IHH", data, pos, (16 << 14) | 19, 0x8003, 6)
    # (0, 409), (3500, 10), (3090, 2000). Last two define the footer.
    for i, (x, y) in enumerate([(0, 409), (3500, 10), (3090, 2000)]):
        j = pos + 12 + 3*i
        data[j:j+3] = bytes((x & 255, x//256 + (y%16)*16, y//16))
    data[-6:] = bytes((18, 172, 0, 172, 13, 125))
    return bytes(data)


def compressed(data):
    return pack("<I", len(data)) + zlib.compress(data)


def index():
    raw = bytearray(37000)
    raw[:23] = b"FORMAT_VERSION_03.08.04"
    pack_into("<4i", raw, 128, -61920000, 2280000, -15840000, 33000000)
    pack_into("<I", raw, 512, 256)
    pack_into("<6H", raw, 1024, 15024, 10, 5, 3, 8, 344)
    pack_into("<5H", raw, 1024+162, 4000, 4000, 4000, 4000, 526)
    return raw


class RoadTests(unittest.TestCase):
    def test_three_directory_tiers_and_part(self):
        # Tile (322, 325) uses block 17, section 10, page entry 162.
        raw = index()
        pack_into("<IIH", raw, 1024+1052+17*10, 0x33811, 3000, 96)
        pack_into("<IH", raw, 1024+6000+10*6, 5000, 8194)
        payload = compressed(parcel())
        pack_into("<II", raw, 10004+8*162, 9, 0x1000000 | len(payload))
        stream = BytesIO(raw)
        start = roads.directory(stream)
        with TemporaryDirectory() as work:
            part = Path(work) / "piece"
            part.write_bytes(bytes(18)+payload)
            files = {roads.DIRECTORY+"03": part}
            self.assertEqual(roads.tile(stream, files, start, 322, 325), parcel())
            part.write_bytes(bytes(18)+payload[:-1])
            with self.assertRaisesRegex(ValueError, "truncated"):
                roads.tile(stream, files, start, 322, 325)

    def test_missing_index_and_wrong_format(self):
        raw = index()
        pack_into("<IIH", raw, 1024+1052, 0, 0xffffffff, 0)
        self.assertEqual(roads.tile(BytesIO(raw), {}, 1024, 0, 0), b"")
        raw[0] = 0
        for data in (raw, bytes(18)):
            with self.assertRaises(ValueError):
                roads.directory(BytesIO(data))

    def test_bounded_exact_inflation(self):
        good = compressed(b"valid")
        self.assertEqual(roads.inflate(good), b"valid")
        for bad in (good[:-1], good+b"a", b"", b"abcde", pack("<I", 2)+good[4:],
                    pack("<I", 6)+good[4:], pack("<I", roads.LIMIT+1)+good[4:]):
            with self.assertRaises(ValueError):
                roads.inflate(bad)

    def test_frame_pointer_class_and_final_segment(self):
        for flags in (0x601b, 0x201e, 0x611e, 0x2121):
            for rank in (0, 2, 6, 7):
                self.assertEqual(list(roads.lines(parcel(flags, rank))),
                                 [(rank, [(0, 409), (3500, 10), (3090, 2000)])])

    def test_no_road_frame(self):
        for raw in (b"", pack("<I", 0x2002), pack("<I", 0x4002), bytes(7)+b"\xff"):
            self.assertEqual(list(roads.lines(raw)), [])

    def test_reject_damage(self):
        raw = parcel()
        pos = len(raw)-32
        for at, value in ((7, 200), (24, 31), (pos-4, 2), (pos+2, 0),
                          (pos+4, 80), (pos+6, 99), (pos+17, 255), (-1, 0)):
            with self.subTest(at=at):
                damaged = bytearray(raw)
                damaged[at] = value
                with self.assertRaises(ValueError):
                    list(roads.lines(damaged))
        for size in (1, 7, len(raw)-1):
            with self.assertRaises(ValueError):
                list(roads.lines(raw[:size]))

    def test_grid_and_bad_locations(self):
        self.assertEqual(roads.grid(41.875, -87.625), (2700, 1706))
        for loc in ((float("nan"), 0), (39, float("inf")), (25, 77), (95, -81)):
            with self.assertRaises(ValueError):
                roads.grid(*loc)

    def test_adjacent_tiles_share_positions_without_inventing_connections(self):
        # Two paths cross an internal seam. The last one has no counterpart.
        paths = [
            [(7, [(0, 10), (4000, 10)]), (2, [(130, 4000), (100, 10)])],
            [(7, [(0, 10), (111, 0)])],
            [(2, [(130, 0), (140, 103)]), (3, [(142, 12), (4000, 80)])],
            [],
        ]
        with TemporaryDirectory() as work:
            table = Path(work) / "table"
            table.write_bytes(index())
            records = [[(rank, points, 0) for rank, points in group] for group in paths]
            with patch.object(roads, "tile", return_value=b""), patch.object(roads, "records", side_effect=records):
                view = roads.sample({roads.DIRECTORY: table}, (41.875, -87.625))
            self.assertEqual(view["joined"], 2)
            self.assertEqual(view["unmatched"], 1)
            self.assertEqual(view["views"], [["Local roads", 4000, 4000]])
            self.assertEqual(view["groups"][7], [[0, 7990, 4000, 7990], [4000, 7990, 4111, 8000]])
            with patch.object(roads, "tile", return_value=b""), self.assertRaisesRegex(ValueError, "no level"):
                roads.sample({roads.DIRECTORY: table})


if __name__ == "__main__":
    unittest.main()
