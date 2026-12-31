"""Local panel tests without a display, private assets or guest tools."""
from pathlib import Path, PureWindowsPath
import struct
import sys
import tempfile
import unittest
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import gen4_live
import gen4_vm
from gen4lab.vm import board, live, panel


class PanelTests(unittest.TestCase):
    def test_device_creation_is_separate_from_android_recognition(self):
        raw = b"LAB_TOUCH_READY\n"
        result = gen4_vm.observations(raw)
        self.assertTrue(result["touchReady"])
        self.assertFalse(result["touchRecognized"])
        result = gen4_vm.observations(raw + b"name=sec_touchscreen, sources=00001002\n>>> system_server <<<")
        self.assertTrue(result["touchRecognized"])
        self.assertTrue(result["systemServerCrash"])

    def test_virtual_touchscreen_is_opt_in(self):
        so = b"\x7fELF\x01\x01" + bytes(10) + b"\x03\0\x28\0"
        exe = so[:16] + b"\x02\0\x28\0"
        self.assertNotIn(b"labtouch", board.additions(so, exe, exe))
        archive = board.additions(so, exe, exe, gpu=so, touch=exe)
        self.assertIn(b"/labcheck.sh live", archive)
        self.assertIn(b"/dev/vport0p3", archive)
        self.assertIn(b"service labtouch /labtouch\n    user shell", archive)
        with self.assertRaises(ValueError):
            board.additions(so, exe, exe, touch=so)

    def test_tk_colors_match_rgb565_for_every_word(self):
        row = struct.pack("<65536H", *range(65536))
        raw = row + bytes(panel.SIZE - len(row))
        header = b"P6\n800 480\n255\n"
        ppm = panel.ppm(raw)
        self.assertTrue(ppm.startswith(header))
        self.assertEqual(len(ppm), len(header) + 3 * panel.WIDTH * panel.HEIGHT)
        rgb = bytes(c for i in range(65536) for c in
                    ((i >> 11) * 255 // 31, ((i >> 5) & 63) * 255 // 63, (i & 31) * 255 // 31))
        self.assertEqual(ppm[len(header):len(header)+len(rgb)], rgb)
        with self.assertRaises(ValueError):
            panel.ppm(row)

    def test_session_id_and_local_drive_only(self):
        self.assertEqual(gen4_live.mounted(PureWindowsPath("D:/test input")), "/mnt/d/test input")
        for path in ("C:relative", "//server/share/folder"):
            with self.assertRaises(ValueError):
                gen4_live.mounted(PureWindowsPath(path))
        for bad in ("../tmp", "", "f"*17, "0"*15+"z"):
            with self.assertRaises(ValueError):
                live.directory(Path.cwd(), bad)
        self.assertEqual(live.directory(Path.cwd(), "a"*16).parent, Path.cwd())

    def test_bounds_and_short_frames(self):
        for args in ((0, 0, 0), (4, 1, 2), (1, -1, 2), (2, 800, 0), (3, 0, 480)):
            with self.assertRaises(ValueError):
                live.touch(*args)
        with self.assertRaises(ValueError):
            live.publish(Path.cwd(), b"short")

    def test_poll_reassembles_bounded_frame_and_forwards_only_touch(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            down = live.touch(live.DOWN, 799, 479)
            up = live.touch(live.UP, 799, 479)
            (folder / "touch").write_bytes(down + up)
            port, guest = Mock(), Mock()
            guest.poll.side_effect = [None, None, 0]
            port.recv.side_effect = [b"\0", b"\1", b"r", bytes(panel.SIZE - 1), b"\0", b"\0"]
            live.serve(folder, port, guest)
            self.assertEqual((folder / "screen.rgb565").read_bytes(), b"r" + bytes(panel.SIZE - 1))
            self.assertEqual([c.args[0] for c in port.sendall.call_args_list],
                             [down, bytes(6), up, bytes(6)])

    def test_drop_out_of_order_and_unknown_commands_before_guest(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            for op in (live.UP, live.MOVE, live.POLL, 99):
                (folder / "touch").write_bytes(live.PACKET.pack(op, 12, 34))
                port, guest = Mock(), Mock()
                guest.poll.return_value = None
                with self.assertRaises(ValueError):
                    live.serve(folder, port, guest)
                port.sendall.assert_not_called()
