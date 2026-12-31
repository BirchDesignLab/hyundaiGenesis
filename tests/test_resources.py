"""In-memory texture archives and a synthetic road style."""
from pathlib import Path
from struct import pack, pack_into
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from gen4lab import resources, skins


def archive():
    directory = bytearray(16 + 2*64)
    pack_into("<I", directory, 0, 2)
    payload = bytearray()
    for i, channels in enumerate((3, 4)):
        # Two mip levels. The short side of 2 x 1 must stay at least 1.
        size = (2 + 1) * channels
        fmt = 6404 + channels
        pack_into("<4I", directory, 24 + 64*i, i+1, 40+size, 0, len(directory)+len(payload))
        payload.extend(pack("<10I", 48, 49, 2, 1, channels, 2, fmt, fmt, size, 50) + bytes(size))
    return directory + payload


def themed(index, name=resources.IMAGE):
    header = bytearray(0x260)
    header[:10] = b"REDSKIN#\x01\x0e"
    header[0x60:0x60+2*len(name)] = name.encode("utf-16le")
    header[0x24] = header[0x44] = 1
    data = header + pack("<H28sH", 1, b"road", 0) + pack("<24xI12x", index)
    return skins.Skin("SIMPLEWHITE", bytes(data))


class ResourceTests(unittest.TestCase):
    def test_directory_mip_lengths_and_style_links(self):
        buf = archive()
        report = resources.inspect(resources.NAV, buf, {"test": themed(2)})
        self.assertEqual([report[k] for k in ("count", "size", "rgb", "rgba")], [2, len(buf), 1, 1])
        self.assertEqual(report["themes"]["test"], {"distinct": 1, "slots": 1, "roads": {0: 2}})
        self.assertEqual(resources.references(themed(0), 2)["slots"], 0)

    def test_wrong_release_or_unresolved_reference(self):
        with self.assertRaisesRegex(ValueError, "navigation version"):
            resources.inspect("old", archive(), {})
        with self.assertRaisesRegex(ValueError, "texture file"):
            resources.references(themed(1, "other.bin"), 2)
        with self.assertRaisesRegex(ValueError, "outside"):
            resources.references(themed(3), 2)

    def test_reject_bad_id_overlap_length_format_and_mip_levels(self):
        for index in (0, 24, 28, 36, 100, 144, 152, 160, 164, 168, 172, 176):
            with self.subTest(index=index):
                buf = archive()
                buf[index] ^= 1
                with self.assertRaises(ValueError):
                    resources.textures(buf)
        for bad in (b"", bytes(16), archive()[:-1], archive()+b"\0"):
            with self.assertRaises(ValueError):
                resources.textures(bad)
