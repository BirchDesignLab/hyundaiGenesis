"""Synthetic single and split background frames and road name references."""
from pathlib import Path
from struct import pack, pack_into
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from gen4lab import areas, roads


def parcel(split=False, polygon=True):
    header = bytearray(16)
    header[0], header[2] = 8, 5 if split else 1
    pack_into("<II", header, 4, 0xff000008, 0xffffffff)
    points = roads.packed(11, 2) + roads.packed(300, 900) + roads.packed(1, 4000) + b"\0"
    if polygon:
        group = pack("<HH", 3, 1) + points + pack("<3H", 0, 1, 2)
        group += pack("<6H", 0x26, 0, 3, 0, 1, 0x6110)
    else:
        group = pack("<H", 3) + points + pack("<4H", 0x24, 0, 3, 0x6110)
    block = pack("<BBHI", 1, 0x22, 0x8001 if polygon else 0x4001, 4) + group
    sector = pack("<HHII", 6, 128, 6, len(block)//2) + block
    if split:
        frame = pack("<HHII", 25, 0, 126, len(sector)//2) + pack("<HII", 0, 0xffffffff, 0)*24
    else:
        frame = b"\0\0"
    return header + frame + sector


class AreaTests(unittest.TestCase):
    def test_outline_and_triangle_pool(self):
        for split in (False, True):
            self.assertEqual(list(areas.polygons(parcel(split), 4000)),
                             [(34, 0x6110, [(11, 2), (300, 900), (1, 4000)])])

    def test_ignore_lines_and_empty_frames(self):
        for raw in (b"", b"\0\x20\0\0", bytes(4)+b"\xff"*8, parcel(polygon=False)):
            self.assertEqual(list(areas.polygons(raw, 4000)), [])

    def test_reject_damaged_geometry(self):
        for offset, value in ((4, 0), (18, 0), (22, 0), (26, 3), (30, 0),
                              (34, 7), (38, 50), (44, 255), (50, 255),
                              (-14, 3), (-12, 6), (-10, 1), (-8, 4), (-4, 2)):
            with self.subTest(offset=offset):
                raw = parcel()
                raw[offset] = value
                with self.assertRaises(ValueError):
                    list(areas.polygons(raw, 4000))

    def test_truncation_and_sector_bounds(self):
        for split in (False, True):
            raw = parcel(split)
            for length in range(1, len(raw)):
                with self.assertRaises(ValueError):
                    list(areas.polygons(raw[:length], 4000))
        for index in (16, 20, 24):
            raw = parcel(True)
            raw[index] = 0
            with self.assertRaises(ValueError):
                list(areas.polygons(raw, 4000))


class NameTests(unittest.TestCase):
    def test_variable_header_and_optional_pool(self):
        for flags, at in ((5, 16), (7, 22), (31, 26)):
            raw = bytearray(70)
            raw[0:2] = bytes((16, flags))
            pack_into("<IH", raw, at, 30, 5)
            self.assertEqual(roads.text_pool(raw), 60)
            with self.assertRaises(ValueError):
                roads.text_pool(raw[:-1])
            raw[0] = 4
            with self.assertRaises(ValueError):
                roads.text_pool(raw)
        self.assertIsNone(roads.text_pool(bytes(32)))

    def test_first_display_name_only(self):
        # Attributes, extended count, 6-byte ID, two route numbers, name pointer.
        data = bytearray(128)
        pack_into("<10H", data, 6, 14, 0x801, 3, 0, 0x800, 0, 0, 0, 15, 23)
        pack_into("<H", data, 26, 3)
        data[70:80] = b"\x08\x34Rue Est\0"
        data[80:86] = b"\x04\x82East"
        self.assertEqual(roads.road_name(data, 0, 64), "Rue Est")
        data[71] = 99
        self.assertEqual(roads.road_name(data, 0, 64), "")
        data[71] = 52
        data[72] = 0xc9
        self.assertEqual(roads.road_name(data, 0, 64), "Éue Est")
        data[6] = 13
        with self.assertRaisesRegex(ValueError, "overlaps"):
            roads.road_name(data, 0, 64)

    def test_missing_name_and_bad_sizes(self):
        data = bytearray(40)
        pack_into("<HHH", data, 6, 6, 0x600, 1)
        self.assertEqual(roads.road_name(data, 0, 32), "")
        data[9] = 4
        data[34:40] = b"\x04\x02Tree"
        self.assertEqual(roads.road_name(data, 0, 32), "Tree")
        data[34] = 5
        with self.assertRaisesRegex(ValueError, "outside"):
            roads.road_name(data, 0, 32)
        data[10] = 255
        with self.assertRaisesRegex(ValueError, "outside"):
            roads.road_name(data, 0, 32)
        self.assertEqual(roads.road_name(data, 0, None), "")
