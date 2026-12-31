"""Synthetic package tests. No updater files or SD card needed."""
import contextlib
import io
from pathlib import Path
import runpy
import tempfile
import unittest
import zlib


MODULE = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts/firmware/verify_update.py"))
verify = MODULE["verify"]
parse_manifest = MODULE["parse_manifest"]
HEADER = "+|1|SOFTWARE|HM|Car|635|1\n"


class VerifyUpdateTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "renamed"
        (self.root / "Data").mkdir(parents=True)
        self.manifest = self.root / "Car.ver"
        self.reference = self.root.parent / "original.ver"
        self.payload = self.root / "Data/map"
        self.payload.write_bytes(b"123456789")
        (self.root / "rootfile").write_bytes(b"")
        # Well-known CRC32 check value 0xcbf43926, signed as in the real file.
        signed = 0xcbf43926 - (1 << 32)
        self.text = HEADER + f"Car\\Data|map|1|{signed}|9|1\nCar|rootfile|2|0|0|1\n"
        self.manifest.write_bytes(self.text.encode("utf-8-sig"))
        self.reference.write_bytes(self.manifest.read_bytes())

    def check(self, expected, message):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(verify(self.root, self.reference), expected)
        self.assertIn(message, output.getvalue())

    def test_renamed_root_and_signed_crc(self):
        self.check(True, "2/2")
        self.assertEqual(self.payload.read_bytes(), b"123456789")

    def test_streams_multiple_blocks(self):
        data = b"a" * (4 << 20) + b"b"
        self.payload.write_bytes(data)
        self.assertIsNone(MODULE["check_file"](self.payload, len(data), zlib.crc32(data)))

    def test_same_size_damage(self):
        self.payload.write_bytes(b"123456780")
        self.check(False, "Data/map: CRC32")

    def test_size_missing_and_extra(self):
        self.payload.write_bytes(b"short")
        self.check(False, "size 5")
        self.payload.rename(self.root / "other")
        self.check(False, "Data/map: missing")
        self.check(False, "unlisted: other")

    def test_reference_and_ambiguous_manifest(self):
        self.reference.write_bytes(b"different")
        with self.assertRaisesRegex(ValueError, "reference"):
            verify(self.root, self.reference)
        (self.root / "another.ver").write_bytes(b"")
        with self.assertRaisesRegex(ValueError, "expected one"):
            verify(self.root)

    def test_bad_rows_and_duplicate_paths(self):
        for row in ("", "wrong", "Car|x|1|-2147483649|1|1", "Car|x|1|0|-1|1",
                    r"Car\..|file|1|0|1|1", "Wrong|x|1|0|1|1", "Car|a/b|1|0|1|1",
                    r"Car|C:\file|1|0|1|1", "Car|a|1|0|1|1\nCar|A|2|0|1|1"):
            with self.subTest(row=row), self.assertRaises(ValueError):
                parse_manifest(HEADER + row, "Car")


if __name__ == "__main__":
    unittest.main()
