"""Local panel tests without a display, private assets or guest tools."""
from pathlib import Path, PureWindowsPath
import json
import os
from types import SimpleNamespace
import struct
import sys
import tempfile
import unittest
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import gen4_live
import gen4_vm
from gen4lab.vm import board, live, panel, replay


class PanelTests(unittest.TestCase):
    def test_tour_budget_and_diagnostics_keep_factory_dalvik(self):
        base = [".", "--stock", "--unattended"]
        default = gen4_live.parse_args(base)
        self.assertEqual((default.seconds, default.drive, default.trace_binder), (3600, False, False))
        for laps, budget in enumerate((1650, 2700, 4000, 5000), 1):
            args = gen4_live.parse_args(base + ["--tour", str(laps), "--trace-binder"])
            cmd = gen4_live.command(args, "a"*16)
            self.assertEqual(args.dalvik, "factory")
            self.assertNotIn("--dalvik", cmd)
            self.assertIn("--trace-binder", cmd)
            self.assertIn("--drive", cmd)
            self.assertEqual(cmd[cmd.index("--seconds")+1], str(budget))
            self.assertEqual(cmd[cmd.index("--tour")+1], str(laps))
        override = gen4_live.parse_args(base + ["--tour", "4", "--seconds", "7200"])
        self.assertEqual(override.seconds, 7200)

    def test_trace_events_and_port_are_opt_in(self):
        so = b"\x7fELF\x01\x01" + bytes(10) + b"\x03\0\x28\0"
        exe = so[:16] + b"\x02\0\x28\0"
        args = so, exe, exe, exe, exe
        with self.assertRaises(ValueError):
            board.additions(*args, trace_binder=True)
        default = board.additions(*args, touch=exe)
        traced = board.additions(*args, touch=exe, trace_binder=True)
        for word in (b"/labdebug", b"binder_transaction_received", b"signal_generate", b"/dev/vport0p6"):
            self.assertNotIn(word, default)
            self.assertIn(word, traced)
        self.assertNotIn(b"setprop dalvik.", traced)

    def test_tour_replay_keeps_failures_and_uses_only_local_capture_labels(self):
        drive = dict(tourLaps=1, checkpointsInOrder=2, checkpointsExpected=14, fmBeforeDrive=True,
                     radioTileChecks=1, radioTileChanges=1)
        history = dict(drive=drive, previews=7, serverEntries=2, serverCrashes=[{}], hscanExceptions=[])
        report = dict(input="stock", dalvikRequested="factory", status="crash observed",
                      observed=dict(stability=history), homeWarnings=["system server interrupted"])
        row = dict(captures=["start"], simSecond=60, elapsed=-3, utc="2027-01-01T00:01:00+00:00",
                   latitude=1, longitude=2, lights=False, gear="P", mph=0, course=90, phase="</script>")
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "report.json").write_text(json.dumps(report))
            (folder / "drive-start.png").touch()
            log = folder / "telemetry.jsonl"
            log.write_text(json.dumps(row)+"\n"+json.dumps(dict(row, captures=[])))
            self.assertEqual(replay.data(folder, report)["clocks"], 1)
            page = replay.write(folder).read_text(encoding="utf-8")
            self.assertNotIn("{{tour}}", page)
            self.assertEqual(page.count("</script>"), 1)
            self.assertIn("system server interrupted", page)
            with self.assertRaises(FileExistsError):
                replay.write(folder)
            log.write_text(json.dumps(dict(row, captures=["../x"])))
            with self.assertRaises(ValueError):
                replay.data(folder, report)

    def test_g45_selects_the_zone_for_the_preview(self):
        state = gen4_vm.observations(b"TimeZone=America/New_York\nSend to System : TimeZoneCode [ 103 ]")
        self.assertEqual(state["navigationZoneCodes"], [103])

    def test_home_probe_checks_preview_instead_of_full_window(self):
        raw = (b"LAB_STAY_HOME\nLauncher finishBindingItems\ndoFirstInit() completed\n"
               b"LabEGL read pixels 396x395\n")
        self.assertFalse(gen4_vm.graphics_ready(gen4_vm.observations(raw), "home"))
        raw += b"send completed navi widget image to Launcher\n"
        state = gen4_vm.observations(raw)
        self.assertTrue(gen4_vm.graphics_ready(state, "home"))
        self.assertFalse(gen4_vm.graphics_ready(state, "map"))
        self.assertFalse(gen4_vm.graphics_ready(gen4_vm.observations(
            raw + b"called unimplemented OpenGL ES API"), "home"))

    def test_panel_shows_only_complete_progress_records(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            self.assertEqual(gen4_live.readback_percent(folder), 0)
            for data, value in ((b"7", 0), (b"7\n8", 7), (b"8\n100\n", 100),
                                (b"101\n", 0), (b"error\n", 0)):
                (folder / "readback").write_bytes(data)
                self.assertEqual(gen4_live.readback_percent(folder), value)

    def test_display_ack_is_not_a_night_map(self):
        raw = b"DisplaySensitivityPreView onItemClick, mDim => 2\nLAB_PANEL_REPLY\n"
        result = gen4_vm.observations(raw)
        self.assertTrue(result["panelReply"])
        self.assertFalse(result["nightRequested"])
        result = gen4_vm.observations(raw + b"Container changeDayNight(bNight:1, bFromSystem:1)")
        self.assertTrue(result["nightRequested"])
        self.assertFalse(result["framePosted"])

    def test_device_creation_is_separate_from_android_recognition(self):
        raw = b"LAB_TOUCH_READY\n"
        result = gen4_vm.observations(raw)
        self.assertTrue(result["touchReady"])
        self.assertFalse(result["touchRecognized"])
        result = gen4_vm.observations(raw + b"name=sec_touchscreen, sources=00001002\n>>> system_server <<<")
        self.assertTrue(result["touchRecognized"])
        self.assertTrue(result["systemServerCrash"])

    def test_tuner_responses_are_distinct_from_powered_widget_updates(self):
        raw = (b"LAB_FRONT_READY\nREQ_RADIOSTATUS(0x49)\nLAB_RADIO_FM\nLAB_RADIO_AM\nLAB_AUX_STATUS\n"
               b"radio.widgetupdate / AV off : true / curMode : FM1/getCurrentModeManager()\n")
        status = gen4_vm.observations(raw)["radio"]
        self.assertTrue(status["frontReady"])
        self.assertEqual([status[k] for k in ("statusRequests", "fmReplies", "amReplies", "auxReplies")],
                         [1, 1, 1, 1])
        self.assertEqual(status["widgetUpdatesWhileOn"], {"FM1": 0, "AM": 0, "AUX": 0})
        raw += (b"LAB_FRONT_PRESS\nradio.widgetupdate / AV off : false / curMode : FM1/getCurrentModeManager()\n"
                b"radio.widgetupdate / AV off : false / curMode : AM/getCurrentModeManager()\n"
                b"aux.widgetupdate / AV off : false / curMode : AUX/getCurrentModeManager()\n")
        powered = gen4_vm.observations(raw)["radio"]
        self.assertEqual(powered["buttonPresses"], 1)
        self.assertEqual(powered["widgetUpdatesWhileOn"], {"FM1": 1, "AM": 1, "AUX": 1})

    def test_virtual_touchscreen_is_opt_in(self):
        so = b"\x7fELF\x01\x01" + bytes(10) + b"\x03\0\x28\0"
        exe = so[:16] + b"\x02\0\x28\0"
        self.assertNotIn(b"labtouch", board.additions(so, exe, exe, exe, exe))
        archive = board.additions(so, exe, exe, exe, exe, gpu=so, touch=exe)
        self.assertIn(b"/labcheck.sh live", archive)
        self.assertIn(b"/labcheck.sh live map\n", archive)
        self.assertNotIn(b"setprop persist.sys.timezone", archive)
        self.assertIn(b"/labcheck.sh live home\n",
                      board.additions(so, exe, exe, exe, exe, gpu=so, touch=exe, start="home"))
        with self.assertRaises(ValueError):
            board.additions(so, exe, exe, exe, exe, gpu=so, touch=exe, start="custom")
        self.assertIn(b"/dev/vport0p3", archive)
        self.assertIn(b"service labtouch /system/bin/sh /labbuttons.sh\n    user shell", archive)
        with self.assertRaises(ValueError):
            board.additions(so, exe, exe, exe, exe, touch=so)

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

    def test_viewer_releases_off_panel_and_on_focus_loss(self):
        window = object.__new__(gen4_live.Window)
        window.ended, window.raw, window.pressed = False, b"frame", None
        window.enqueue = Mock()
        event = SimpleNamespace(x=10, y=20)
        window.pointer(live.DOWN, event)
        window.button(live.HOME)
        window.button(live.LOUDER)
        window.pointer(live.UP, SimpleNamespace(x=820, y=-1))
        window.pointer(live.DOWN, event)
        window.release()
        window.release()
        window.button(live.SETUP)
        self.assertEqual([live.PACKET.unpack(c.args[0]) for c in window.enqueue.call_args_list],
                         [(live.DOWN, 10, 20), (live.LOUDER, 0, 0), (live.UP, 799, 0), (live.DOWN, 10, 20),
                          (live.UP, 10, 20), (live.SETUP, 0, 0)])

    def test_keyboard_and_scroll_send_only_bounded_short_presses(self):
        window = object.__new__(gen4_live.Window)
        window.button = Mock()
        for key in ("Left", "Right", "Return", "Escape", "Up", "Down", "m", "F2"):
            window.key(SimpleNamespace(state=0, keysym=key))
        window.key(SimpleNamespace(state=4, keysym="m"))
        for num, delta, state in ((5, 0, 0), (4, 0, 4), ("??", -120, 4), ("??", 120, 0)):
            window.knob(SimpleNamespace(num=num, delta=delta, state=state))
        self.assertEqual([c.args[0] for c in window.button.call_args_list],
                         [live.TUNE_DOWN, live.TUNE_UP, live.TUNE_ENTER, live.BACK, live.LOUDER,
                          live.QUIETER, live.MODE, live.TUNE_DOWN, live.LOUDER, live.QUIETER, live.TUNE_UP])

    def test_buttons_are_fixed_launcher_requests(self):
        script = (board.HERE / "labbuttons.sh").read_text("ascii")
        self.assertEqual(script.count("sh /system/bin/am start"), 4)
        self.assertNotIn("eval", script)
        self.assertNotIn("am broadcast", script)
        for label in ("HOME", "MAP", "MENUS", "SETUP"):
            self.assertIn(f"LAB_BUTTON_{label})", script)
        for line in script.splitlines():
            if "am start" in line:
                self.assertNotIn("$", line)

    def test_bounds_and_short_frames(self):
        self.assertEqual(set(live.WHEEL), set(range(32, 38)))
        self.assertEqual(set(live.FRONT), set(range(16, 28)))
        for op in (*live.BUTTONS, *live.FRONT, *live.WHEEL):
            self.assertEqual(live.PACKET.unpack(live.button(op)), (op, 0, 0))
        with self.assertRaises(ValueError):
            live.button(9)
        for args in ((0, 0, 0), (4, 1, 2), (1, -1, 2), (2, 800, 0), (3, 0, 480)):
            with self.assertRaises(ValueError):
                live.touch(*args)
        with self.assertRaises(ValueError):
            live.publish(Path.cwd(), b"short")

    @unittest.skipUnless(hasattr(os, "memfd_create"), "Linux private memory backend")
    def test_scanout_maps_only_visible_pixels_read_only(self):
        with live.scanout() as (fd, screen):
            self.assertEqual(len(screen), panel.SIZE)
            os.pwrite(fd, b"abcd", (1016 << 20) - 1)
            self.assertEqual(screen[:3], b"bcd")
            with self.assertRaises(TypeError):
                screen[0] = 1
        with self.assertRaises(OSError):
            os.fstat(fd)

    def test_live_screen_publishes_stable_frame_and_forwards_touch_and_buttons(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            down = live.touch(live.DOWN, 799, 479)
            up = live.touch(live.UP, 799, 479)
            packets = [down, *(live.button(op) for op in live.VOLUME_KEYS), up,
                       *(live.button(op) for op in (*live.FRONT, *live.WHEEL))]
            (folder / "touch").write_bytes(b"".join(packets))
            port, guest = Mock(), Mock()
            guest.poll.side_effect = [None] * len(packets) + [0]
            port.recv.side_effect = [b"\0"] * (1 + len(packets))
            live.serve(folder, port, guest, b"r" + bytes(panel.SIZE - 1))
            self.assertEqual((folder / "screen.rgb565").read_bytes(), b"r" + bytes(panel.SIZE - 1))
            self.assertEqual([c.args[0] for c in port.sendall.call_args_list], packets)

    def test_drop_out_of_order_and_unknown_commands_before_guest(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            for op in (live.UP, live.MOVE, live.POLL, *live.BUTTONS, *live.FRONT, 99):
                (folder / "touch").write_bytes(live.PACKET.pack(op, 12, 34))
                port, guest = Mock(), Mock()
                guest.poll.return_value = None
                port.recv.return_value = b"\0"
                with self.assertRaises(ValueError):
                    live.serve(folder, port, guest, bytes(panel.SIZE))
                port.sendall.assert_not_called()

    def test_radio_start_is_one_fixed_gesture_outside_the_external_touch_file(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            (folder / "touch").touch()
            port, guest, drive = Mock(), Mock(), Mock()
            guest.poll.side_effect = [None, None, 0]
            port.recv.side_effect = [b"\0"] * 3
            drive.tick.side_effect = [True, False]
            live.serve(folder, port, guest, bytes(panel.SIZE), drive)
            self.assertEqual((folder / "touch").stat().st_size, 0)
            self.assertEqual([c.args[0] for c in port.sendall.call_args_list],
                             [live.touch(op, 620, 210) for op in (live.DOWN, live.UP)])

    def test_front_keys_cannot_interrupt_a_touch(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            down = live.touch(live.DOWN, 400, 240)
            (folder / "touch").write_bytes(down + live.button(live.MEDIA))
            port, guest = Mock(), Mock()
            guest.poll.side_effect = [None, None, 0]
            port.recv.return_value = b"\0"
            with self.assertRaisesRegex(ValueError, "invalid button press"):
                live.serve(folder, port, guest, bytes(panel.SIZE))
            port.sendall.assert_called_once_with(down)
