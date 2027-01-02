"""Synthetic VM-only launcher and response checks. No private inputs or JDK."""
import contextlib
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
from gen4lab.vm import board, panel, response
from gen4lab.vm.home import build


SO = b"\x7fELF\x01\x01" + bytes(10) + b"\x03\0\x28\0"
EXE = SO[:16] + b"\x02\0\x28\0"


class HomeTests(unittest.TestCase):
    def test_vm_application_is_a_launcher_and_a_preview_service_only(self):
        manifest = list(axml_dump.nodes(build.manifest()))
        self.assertEqual(manifest[0][2]["package"], "com.android.launcher")
        self.assertNotIn("sharedUserId", manifest[0][2])
        self.assertFalse(any("permission" in tag for _, tag, _ in manifest))
        self.assertEqual([a["name"] for _, tag, a in manifest if tag in {"activity", "service"}],
                         ["com.android.launcher2.Launcher", "com.android.launcher2.service.MyService"])
        self.assertIn("android.intent.category.HOME", [a.get("name") for _, _, a in manifest])

    def test_app_directory_is_boot_local_and_omits_both_launcher_files(self):
        names = ["Launcher2.apk", "Launcher2.odex"] + [f"T{i}.apk" for i in range(116)]
        listing = "\n".join(f"/{i+12}/100644/0/0/{name}/120/" for i, name in enumerate(names))
        apk = b"PK\x03\x04local"
        files = board.home_files(listing, apk, SO)
        links = {path: value for path, value, mode in files if mode == 0o120777}
        self.assertEqual(len(links), 116)
        self.assertEqual(links["labapps/T1.apk"], b"/stockapps/T1.apk")
        self.assertFalse(any("Launcher2" in name for name in links))
        args = SO, EXE, EXE, EXE, EXE
        options = dict(fstab="dev_mount extsd /mnt/extsd auto /old", touch=EXE, gpu=SO, start="home")
        self.assertNotIn(b"/stockapps", board.additions(*args, **options))
        archive = board.additions(*args, personal=(listing, apk, SO), **options)
        self.assertIn(b"labapps/Birch.apk", archive)
        self.assertLess(archive.index(b"/system/app /stockapps bind"), archive.index(b"/labapps /system/app bind"))
        for bad in (listing.replace("T1.", "../T1."), listing.replace("T1.", "T2."),
                    listing.replace("Launcher2.odex", "other.odex"), listing.replace("T1.apk", "T1.sh")):
            with self.assertRaises(ValueError):
                board.home_files(bad, apk, SO)

    def test_ordinary_home_cannot_pass_as_birch(self):
        raw = b"Launcher finishBindingItems\n"
        self.assertTrue(gen4_vm.observations(raw)["homeBound"])
        self.assertFalse(gen4_vm.observations(raw, personal_home=True)["homeBound"])
        self.assertFalse(gen4_vm.observations(b"Birch Map drawn 396x395 height 393")["birchMapDrawn"])
        result = gen4_vm.observations(b"Birch Home attached\nBirch Map drawn 396x395 height 480\n"
                                      b"Birch Station FM 987 active 0\nBirch Station AM 1010 active 1\n",
                                      personal_home=True)
        self.assertTrue(result["homeBound"] and result["birchMapDrawn"])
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
        for extra in (["--birch", "--tour", "1"], ["--birch", "--start", "map"],
                      ["--measure-home", "home", "grid", "--unattended"]):
            with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
                cmd(extra)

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
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "telemetry.jsonl").write_text('{"ready": true}\n')
            process = mock.Mock()
            process.poll.return_value = None
            # The timer checks Home once, then both source and destination per tap.
            home, grid = bytes(panel.SIZE), b"\x02" * panel.SIZE
            refs = response.region(home, response.HOME), response.region(grid, response.GRID)
            frames = [home] + [home, grid, grid, home] * 11
            times = [0]
            for n in range(11):
                for duration in (1200 if n == 0 else 200+n, 850 if n == 0 else 100+n):
                    times.extend((0, 0, duration / 1000))
            with mock.patch.object(Path, "read_bytes", side_effect=frames), \
                    mock.patch.object(response.time, "sleep"), \
                    mock.patch.object(response.time, "perf_counter", side_effect=times):
                result = response.measure(root, process, refs)
            self.assertTrue(result["complete"])
            self.assertEqual(len(result["samples"]), 22)
            self.assertEqual(result["warmMedianMs"], {"menus": 205.5, "home": 105.5})
