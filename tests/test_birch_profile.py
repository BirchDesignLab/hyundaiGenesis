"""Cold-start profile behavior without a private lab, Android or a phone."""
from pathlib import Path
import os
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from gen4lab.vm import preferences


# Walnut, digital, CarPlay. FM 98.7, AM 1010, then four empty slots.
SAVED = b"BH\x01\x01\x01\x01\x39\xb0" + bytes(4)


class ProfileTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.lab = Path(folder.name).resolve()

    def test_two_starts_and_partial_wire_records(self):
        profile = preferences.Profile(self.lab, "driver")
        self.assertEqual(profile.current, preferences.DEFAULT)
        profile.receive(SAVED[:9])
        self.assertFalse(profile.path.exists())
        profile.receive(SAVED[9:] + SAVED)
        self.assertEqual(profile.changes, 1)
        self.assertEqual(preferences.Profile(self.lab, "driver").current, SAVED)
        self.assertEqual(preferences.Profile(self.lab, "preview").current, preferences.DEFAULT)

    def test_reference_run_has_no_profile_side_effects(self):
        profile = preferences.Profile(self.lab, None)
        profile.receive(SAVED)
        self.assertEqual(profile.current, preferences.DEFAULT)
        self.assertFalse(list(self.lab.iterdir()))

    def test_retired_finish_falls_back_without_rewriting_saved_choices(self):
        path = preferences.Profile(self.lab, "driver").path
        old = SAVED[:3] + b"\x02" + SAVED[4:]
        path.write_bytes(old)
        profile = preferences.Profile(self.lab, "driver")
        self.assertEqual(profile.current, SAVED[:3] + b"\0" + SAVED[4:])
        self.assertEqual(path.read_bytes(), old)
        profile.receive(SAVED)
        self.assertEqual(path.read_bytes(), SAVED)

    def test_invalid_packets_and_interrupted_writes_preserve_last_record(self):
        profile = preferences.Profile(self.lab, "driver")
        profile.receive(SAVED)
        for pos, value in ((0, 0), (2, 2), (3, 3), (4, 2), (5, 2), (7, 104), (9, 127), (11, 247)):
            bad = bytearray(SAVED)
            bad[pos] = value
            with self.assertRaises(ValueError):
                profile.receive(bytes(bad))
        with patch.object(os, "replace", side_effect=PermissionError):
            with self.assertRaises(PermissionError):
                profile.receive(preferences.DEFAULT)
        self.assertEqual(list(profile.path.parent.iterdir()), [profile.path])
        self.assertEqual(profile.path.read_bytes(), SAVED)

    def test_pipe_flushes_before_shutdown_and_rejects_torn_end(self):
        profile = preferences.Profile(self.lab, "driver")
        with self.assertRaisesRegex(ValueError, "incomplete"):
            with profile.output() as fd:
                os.write(fd, SAVED[:5])
                os.write(fd, SAVED[5:] + preferences.DEFAULT[:4])
        self.assertEqual(profile.path.read_bytes(), SAVED)

    def test_broken_existing_file_is_never_silently_replaced(self):
        path = preferences.Profile(self.lab, "driver").path
        for data in (SAVED[:-1], SAVED + b"x"):
            path.write_bytes(data)
            with self.assertRaises(ValueError):
                preferences.Profile(self.lab, "driver")
            self.assertEqual(path.read_bytes(), data)
