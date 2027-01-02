"""Synthetic VM-only launcher and response checks. No private inputs or JDK."""
import contextlib
import gzip
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import gen4_live
import gen4_vm
from firmware import axml_dump
from gen4lab.vm import board, interaction, live, panel, preferences, response
from gen4lab.vm.home import build


SO = b"\x7fELF\x01\x01" + bytes(10) + b"\x03\0\x28\0"
EXE = SO[:16] + b"\x02\0\x28\0"


class HomeTests(unittest.TestCase):
    @staticmethod
    def artwork(folder):
        for name, size in board.ART.items():
            (folder / (name + ".gz")).write_bytes(gzip.compress(bytes(size), compresslevel=1))
        (folder / "Clock.alpha").write_bytes(bytes(22*14*36))

    def test_vm_application_is_a_launcher_and_a_preview_service_only(self):
        manifest = list(axml_dump.nodes(build.manifest()))
        self.assertEqual(manifest[0][2]["package"], "com.android.launcher")
        self.assertNotIn("sharedUserId", manifest[0][2])
        self.assertEqual([a["name"] for _, tag, a in manifest if "permission" in tag],
                         ["android.permission.BLUETOOTH", "com.hkmc.permission.AUTOMOTIVE_STATE"])
        self.assertEqual([a["name"] for _, tag, a in manifest if tag == "uses-library"], ["com.windriver"])
        self.assertEqual([a["name"] for _, tag, a in manifest if tag in {"activity", "service"}],
                         ["com.android.launcher2.Launcher", "com.android.launcher2.service.MyService"])
        self.assertIn("android.intent.category.HOME", [a.get("name") for _, _, a in manifest])

    def test_app_directory_is_boot_local_and_omits_both_launcher_files(self):
        names = ["Launcher2.apk", "Launcher2.odex"] + [f"T{i}.apk" for i in range(116)]
        listing = "\n".join(f"/{i+12}/100644/0/0/{name}/120/" for i, name in enumerate(names))
        apk = b"PK\x03\x04local"
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        folder = Path(temp.name).resolve()
        for name in ("ForestMedia.gz", "ForestNotice.gz"):
            (folder / name).write_bytes(gzip.compress(bytes(panel.SIZE)))
        self.artwork(folder)
        default = preferences.DEFAULT, False, folder
        files = board.home_files(listing, apk, SO, False, *default)
        self.assertNotIn("birch/split", [f[0] for f in files])
        self.assertNotIn("birch/demo", [f[0] for f in files])
        self.assertIn(("birch/profile", preferences.DEFAULT, 0o100444), files)
        links = {path: value for path, value, mode in files if mode == 0o120777}
        self.assertEqual(len(links), 116)
        self.assertEqual(links["labapps/T1.apk"], b"/stockapps/T1.apk")
        self.assertFalse(any("Launcher2" in name for name in links))
        args = SO, EXE, EXE, EXE, EXE
        options = dict(fstab="dev_mount extsd /mnt/extsd auto /old", touch=EXE, gpu=SO, start="home")
        self.assertNotIn(b"/stockapps", board.additions(*args, **options))
        personal = listing, apk, SO, True, *default
        archive = board.additions(*args, personal=personal, **options)
        original = board.additions(*args, personal=personal, baseline=True, **options)
        for marker in (b"service labcache ", b"start labbt", b".bluetooth.BluetoothManager", b"sxm.version"):
            self.assertIn(marker, archive)
            self.assertNotIn(marker, original)
            self.assertNotIn(marker, board.additions(*args, **options))
        self.assertIn(b"on property:sys.boot_completed=1\n    start labbt\n", archive)
        for image in (archive, original):
            self.assertIn(b"start labphone", image)
            self.assertNotIn(b"am broadcast -a android.intent.action.BOOT_COMPLETED", image)
            self.assertNotIn(b"am startservice -n com.mnsoft.navi", image)
        self.assertIn(b"birch/split", archive)
        self.assertIn(b"birch/ForestTrim.gz", archive)
        self.assertNotIn(b"birch/ForestTrim.png", archive)
        self.assertNotIn(b"birch/ForestCabin.png", archive)
        self.assertNotIn(b"birch/Emerald", archive)
        self.assertIn(b"birch/WalnutCabin.gz", archive)
        self.assertIn(b"birch/ForestNight.gz", archive)
        self.assertIn(b"birch/WalnutNight.gz", archive)
        self.assertIn(b"/dev/vport0p7", archive)
        self.assertIn(b"labapps/Birch.apk", archive)
        self.assertLess(archive.index(b"/system/app /stockapps bind"), archive.index(b"/labapps /system/app bind"))
        for bad in (listing.replace("T1.", "../T1."), listing.replace("T1.", "T2."),
                    listing.replace("Launcher2.odex", "other.odex"), listing.replace("T1.apk", "T1.sh")):
            with self.assertRaises(ValueError):
                board.home_files(bad, apk, SO, False, *default)

    def test_scenic_background_receives_a_map_without_claiming_it_is_visible(self):
        raw = b"Birch Preview received 396x395\nBirch Finish Forest\nBirch Finish Walnut\n"
        result = gen4_vm.observations(raw, personal_home=True)
        self.assertTrue(result["birchMapReceived"])
        self.assertFalse(result["birchMapDrawn"])
        self.assertFalse(result["birchMapClipped"])
        self.assertEqual(result["birchFinishes"], ["Forest", "Walnut"])
        self.assertFalse(result["birchUiFailure"])
        self.assertFalse(result["birchClimateListener"])
        self.assertFalse(result["birchProfileFailure"])
        result = gen4_vm.observations(b"Birch Climate listener 1\nBirch Profile write failed\n", personal_home=True)
        self.assertTrue(result["birchClimateListener"] and result["birchProfileFailure"])

    def test_light_draws_require_birch_paint_evidence(self):
        changes = b"Birch Light mode 0 lamps 1 night 1\nOther Light drawn night\n"
        result = gen4_vm.observations(changes, personal_home=True)
        self.assertFalse(result["birchLightListener"])
        self.assertEqual(result["birchLightDraws"], [])
        result = gen4_vm.observations(
            b"Birch Light listener 1\nBirch Light drawn day\n" + changes +
            b"Birch Light drawn night\n\x04\x02Birch\0SystemService\0Light drawn day\0", personal_home=True)
        self.assertTrue(result["birchLightListener"])
        self.assertEqual(result["birchLightDraws"], ["day", "night", "day"])

    def test_birch_startup_survives_an_interleaved_uart_writer(self):
        start = b"Birch Driver loaded finish=0\n"
        split = b"Birch\0 micom packet 1\0Climate listener 1\0HVACService Birch\0other packet\0Home attached\0"
        end = b"Birch Home resumed\n"
        result = gen4_vm.observations(start + split + end, personal_home=True)
        self.assertTrue(result["homeBound"] and result["birchClimateListener"])
        for wrong in (split + end, start + split, end + split + start,
                      start + b"Birch " + b"x" * 130 + b" Home attached " + end,
                      start + b"Other Home attached " + end):
            self.assertFalse(gen4_vm.observations(wrong, personal_home=True)["homeBound"])
        self.assertFalse(gen4_vm.observations(start + split + end)["homeBound"])

    def test_birch_flags_missing_art_and_failed_app_handoffs(self):
        for line in (b"Birch Incomplete artwork", b"Birch Unavailable app com.example.Sound"):
            self.assertTrue(gen4_vm.observations(line, personal_home=True)["birchUiFailure"])

    def test_ordinary_home_cannot_pass_as_birch(self):
        raw = b"Launcher finishBindingItems\n"
        self.assertTrue(gen4_vm.observations(raw)["homeBound"])
        self.assertFalse(gen4_vm.observations(raw, personal_home=True)["homeBound"])
        self.assertFalse(gen4_vm.observations(b"Birch Map drawn 396x395 height 393")["birchMapDrawn"])
        result = gen4_vm.observations(b"Birch Home attached\nBirch Map drawn 396x395 height 480\n"
                                      b"Birch Map redraw clipped 396x395\n"
                                      b"Birch Station FM 987 active 0\nBirch Station AM 1010 active 1\n",
                                      personal_home=True)
        self.assertTrue(result["homeBound"] and result["birchMapDrawn"])
        self.assertTrue(result["birchMapClipped"])
        self.assertEqual(result["birchStations"], [("AM", "1010")])
        exit_log = b"Process com.android.launcher (pid 123) has died"
        self.assertEqual(gen4_vm.observations(exit_log)["birchHomeExits"], 0)
        self.assertEqual(gen4_vm.observations(exit_log, personal_home=True)["birchHomeExits"], 1)

    def test_birch_is_explicit_and_uses_a_separate_card_choice(self):
        base = [".", "--stock"]
        cmd = lambda extra: gen4_live.command(gen4_live.parse_args(base + extra), "a"*16)
        self.assertNotIn("--birch", cmd([]))
        self.assertIn("--birch", cmd(["--birch", "--unattended", "--drive"]))
        self.assertIn("--drive", cmd(["--measure-home", "home", "grid"]))
        self.assertIn("--birch-reference", cmd(["--birch", "--measure-home", "home", "grid"]))
        timed = cmd(["--birch", "--measure-controls"])
        self.assertIn("--birch-reference", timed)
        self.assertIn("--drive", timed)
        self.assertIn("--birch-demo", cmd(["--birch", "--birch-demo"]))
        self.assertIn("--birch-baseline", cmd(["--birch", "--birch-baseline", "--measure-controls"]))
        self.assertNotIn("--birch-baseline", timed)
        self.assertIn("evening", cmd(["--birch", "--birch-profile", "evening"]))
        for extra in (["--birch", "--tour", "1"], ["--birch", "--start", "map"],
                      ["--birch-demo"], ["--birch-baseline"], ["--birch-profile", "driver"], ["--birch", "--birch-profile", "../outside"],
                      ["--birch", "--birch-demo", "--measure-home", "home", "grid"],
                      ["--measure-controls"], ["--birch", "--measure-controls", "--birch-profile", "mine"],
                      ["--birch", "--measure-controls", "--birch-demo"],
                      ["--birch", "--measure-controls", "--measure-home", "home", "grid"],
                      ["--birch", "--measure-controls", "--unattended"],
                      ["--measure-home", "home", "grid", "--unattended"]):
            with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
                cmd(extra)

    def test_build_counts_one_welcome_and_notice_per_boot(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp).resolve()
            self.artwork(folder)
            common = sum(path.stat().st_size for path in folder.iterdir())
            sizes = {}
            for theme in board.THEMES:
                notice = gzip.compress(bytes(panel.SIZE))
                (folder / (theme + "Notice.gz")).write_bytes(notice)
                for shortcut in ("Media", "CarPlay"):
                    n = len(sizes) + 1
                    welcome = gzip.compress(bytes(range(n)) * (panel.SIZE // n))
                    (folder / (theme + shortcut + ".gz")).write_bytes(welcome)
                    sizes[theme, shortcut] = common + len(notice) + len(welcome)
            self.assertEqual(build.artwork_sizes(folder), sizes)
            (folder / "WalnutCarPlay.gz").write_bytes(b"truncated")
            with self.assertRaises(ValueError):
                build.artwork_sizes(folder)

    def test_boot_pack_selects_only_early_screens_and_validates_every_sheet(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp).resolve()
            for name in ("WalnutCarPlay.gz", "WalnutNotice.gz"):
                (folder / name).write_bytes(gzip.compress(bytes(panel.SIZE)))
            packet = preferences.DEFAULT[:3] + bytes([1, 1, 1]) + bytes(6)
            with self.assertRaises(ValueError):
                board.startup_art(folder, packet)
            self.artwork(folder)
            files = board.startup_art(folder, packet)
            self.assertEqual([path for path, *_ in files], ["birch/arrival.gz", "birch/notice.gz", "birch/clock",
                             *("birch/" + name + ".gz" for name in board.ART)])
            self.assertEqual(sum(board.ART.values()), 7245824)
            with self.assertRaises(ValueError):
                board.startup_art(folder, preferences.DEFAULT)
            sheet = folder / "ForestTrim.gz"
            good = sheet.read_bytes()
            for bad in (b"bad", good[:-1], good[:-8]+bytes(8), gzip.compress(bytes(100)),
                        good + gzip.compress(b"x"), gzip.compress(bytes(800 * 480 * 4))):
                sheet.write_bytes(bad)
                with self.assertRaises(ValueError):
                    board.startup_art(folder, packet)

    def test_startup_distinguishes_phone_service_from_a_stereo_link(self):
        raw = (b"Birch Startup create 31592\nBirch Startup listening 31697\n"
               b"Birch Startup drawn 32001\nBirch Startup focused 43231\nBirch Startup focused 90000\n"
               b"LAB_WELCOME\nLAB_CLOCK_VISIBLE\nLAB_OPENING_PAGE\nLAB_OPENING_PAGE\n"
               b"LabDisplay Birch notice style 1\nLabDisplay Birch notice style 2\n"
               b"BT PHONE STATE - IDLE\nBirch Stereo link 1 recover 0 at 44000\n")
        report = gen4_vm.observations(raw, personal_home=True)["birchStartup"]
        self.assertEqual(report["guestMs"]["focused"], 43231)
        self.assertEqual(report["openingChoices"], 2)
        self.assertEqual(report["noticeStyles"], ["1", "2"])
        self.assertTrue(report["earlyClock"])
        self.assertIsNone(report["firstStereoEventMs"])
        report = gen4_vm.observations(raw + b"Birch Stereo link 0 recover 1 at 54099\n"
                                    b"LAB_PANEL_UNAVAILABLE", personal_home=True)["birchStartup"]
        self.assertEqual(report["firstStereoEventMs"], 54099)
        self.assertTrue(report["keyFailure"])
        self.assertIsNone(gen4_vm.observations(raw)["birchStartup"])

    def test_timer_requires_an_intact_opening_screen_before_any_press(self):
        reference = bytes(range(256)) * (panel.SIZE // 256)
        raw = bytearray(reference)
        raw[250*1600:250*1600+40] = bytes(40)
        self.assertTrue(interaction.opening_frame(raw, reference))
        raw[45] ^= 1
        self.assertFalse(interaction.opening_frame(raw, reference))
        self.assertFalse(interaction.opening_frame(bytes(panel.SIZE), bytes(panel.SIZE)))
        self.assertFalse(interaction.opening_frame(reference[:300], reference))
        self.assertTrue(all(name in {s[0] for s in interaction.STEPS}
                            for _, name in interaction.KEY_STEPS))

    def test_control_timer_uses_confirmed_digits_and_selection(self):
        raw = bytearray(panel.SIZE)
        ref = interaction.target(raw, interaction.STATION)
        raw[(338 * panel.WIDTH + 102) * 2] = 1  # FM button pressed
        self.assertEqual(interaction.target(raw, interaction.STATION), ref)
        raw[(108 * panel.WIDTH + 330) * 2] = 1
        self.assertNotEqual(interaction.target(raw, interaction.STATION), ref)
        stats = interaction.summaries({"samples": [
            dict(target="FM", downMs=None, afterReleaseMs=100, totalMs=170),
            dict(target="FM", downMs=31, afterReleaseMs=80, totalMs=150)]})
        self.assertEqual(stats["FM"], dict(observedDown=1, downMs=31, afterReleaseMs=90, totalMs=160))

    def test_map_timer_checks_the_preview_controls_blackouts_and_back(self):
        raw = bytearray(panel.SIZE)
        self.assertFalse(interaction.navigation_controls(raw))
        for x, y in [(38, 20), (32, 28), (32, 37), (38, 205), (30, 214), (46, 214), (38, 221)]:
            raw[(800*y+x)*2+1] = 2
        self.assertFalse(interaction.navigation_controls(raw))  # Missing minus.
        for x in (30, 46):
            raw[(800*336+x)*2+1] = 2
        self.assertTrue(interaction.navigation_controls(raw))
        self.assertFalse(interaction.navigation_controls(raw[:-1]))
        before, middle = bytearray(panel.SIZE), bytearray(panel.SIZE)
        before[0] = middle[2*(800*57+202)] = 1
        ref = interaction.target(before, (407, 68, 786, 390))
        for blank in (False, True):
            with tempfile.TemporaryDirectory() as tmp:
                folder = Path(tmp)
                display = folder / "display.tsv"
                display.write_bytes(b"1.22\t0\n1.31\t1\n")

                def frames():
                    yield before
                    yield middle
                    if blank:
                        with display.open("ab") as out:
                            out.write(b"2.10\t0\n2.21\t1\n")
                    yield raw

                result = {}
                check = self.assertRaisesRegex(RuntimeError, "interrupted") if blank else contextlib.nullcontext()
                with mock.patch.object(interaction, "snapshot", side_effect=frames()), \
                        mock.patch.object(interaction, "key_sample", return_value={"elapsedMs": 43}), \
                        mock.patch.object(interaction.time, "sleep"), check:
                    interaction.map_launch(folder, io.BytesIO(), ref, result)
                self.assertEqual(result["blackouts"], int(blank))
                self.assertEqual(result["backMs"], 43)
                self.assertLessEqual(result["previewMs"], result["controlsMs"])

    def test_only_completed_display_handoffs_count(self):
        raw = b"LabDisplay Map release 349 ms 11 buffers\nLabDisplay Map transition\n"
        observed = gen4_vm.observations(raw, personal_home=True)
        self.assertEqual(observed["birchMapHandoffs"], [{"heldMs": 349, "buffers": 11}])

    def test_interaction_failure_stops_guest_and_keeps_report(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            process = mock.Mock()
            process.poll.return_value = 3
            result = interaction.measure(folder, process)
            self.assertFalse(result["complete"])
            self.assertIn("guest stopped", result["error"])
            self.assertTrue((folder / "stop").exists())
            self.assertEqual(result, json.loads((folder / "interaction.json").read_text()))

    def test_exact_controls_ignore_clock_and_reject_blanks(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            a, b = root / "a.rgb565", root / "b.rgb565"
            sample = bytes(range(256)) * (panel.SIZE // 256)
            a.write_bytes(sample)
            for data in (bytes(panel.SIZE), sample, sample[3:]):
                b.write_bytes(data)
                with self.assertRaises(ValueError):
                    response.references([a, b], root)
            b.write_bytes(sample[::-1])
            home, grid = response.references([a, b], root)
            self.assertEqual(home, response.region(bytes(10000) + sample[10000:], response.HOME))
            self.assertNotEqual(home, response.region(sample[::-1], response.HOME))
            self.assertEqual(grid, response.region(sample[::-1], response.GRID))
            with self.assertRaises(ValueError):
                response.references([a, b], root / "nested")

    def test_guest_exit_stops_timer_and_preserves_incomplete_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            process = mock.Mock()
            process.poll.return_value = 3
            result = response.measure(root, process, (b"", b""))
            self.assertFalse(result["complete"])
            self.assertEqual(result["samples"], [])
            self.assertIn("guest stopped", result["error"])
            self.assertTrue((root / "stop").is_file())
            self.assertEqual(json.loads((root / "response.json").read_text()), result)

    def test_first_round_is_excluded_from_both_warm_medians(self):
        for birch in (False, True):
            with self.subTest(birch=birch):
                self.check_rounds(birch)

    def check_rounds(self, birch):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "telemetry.jsonl").write_text('{"ready": true}\n')
            process = mock.Mock()
            process.poll.return_value = None
            # The timer checks Home once, then both source and destination per tap.
            home, grid = bytes(panel.SIZE), b"\x02" * panel.SIZE
            refs = (response.region(home, response.BIRCH_HOME if birch else response.HOME),
                    response.region(grid, response.BIRCH_GRID if birch else response.GRID))
            frames = [home] + [home, grid, grid, home] * 11
            times = [0]
            for n in range(11):
                for duration in (1200 if n == 0 else 200+n, 850 if n == 0 else 100+n):
                    times.extend((0, 0, duration / 1000))
            with mock.patch.object(Path, "read_bytes", side_effect=frames), \
                    mock.patch.object(response.time, "sleep"), \
                    mock.patch.object(response.time, "perf_counter", side_effect=times):
                result = response.measure(root, process, refs, birch)
            self.assertTrue(result["complete"])
            self.assertEqual(result["endpoint"], "Birch Menu" if birch else "Factory All Menus")
            points = ((733, 438), (66, 438)) if birch else ((465, 409), (34, 30))
            trip = b"".join(live.touch(op, x, y) for x, y in points for op in (live.DOWN, live.UP))
            self.assertEqual((root / "touch").read_bytes(), trip * 11)
            self.assertEqual(len(result["samples"]), 22)
            self.assertEqual(result["warmMedianMs"], {"menus": 205.5, "home": 105.5})
