"""Synthetic routes and virtual ports. No firmware or physical devices needed."""
from contextlib import ExitStack
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import re
import struct
import sys
import tempfile
import unittest
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import gen4_live
from gen4lab import roads
from gen4lab.vm import board, drive, stability, tour, vehicle


def sample():
    x, y = roads.grid(*drive.EXAMPLE)
    left, bottom = int(x - 0.5), int(y - 0.5)
    u = round((x - left) * roads.GRID)
    v = round((bottom + 2 - y) * roads.GRID)
    return {"tiles": [[left, bottom, 2]], "names": [["Leforge Rd", "Geddes Rd"]],
            "groups": [[[u, v-600, u, v, u, v+900], [u+600, v, u, v, u-300, v]]]}


def town():
    data = sample()
    u, v = data["groups"][0][0][2:4]
    paths = {
        tour.GEDDES: [(-400, 0), (0, 0), (2500, 0)],
        tour.LEFORGE: [(0, -2700), (0, 0), (0, 2700)],
        tour.PROSPECT: [(2500, -2700), (2500, 0), (2500, 2700), (2500, 4000)],
        tour.WEST: [(1900, 2700), (0, 2700)],
        tour.EAST: [(1900, 2700), (2500, 2700)],
        tour.HOLMES: [(1900, 4000), (2500, 4000)],
        tour.RIVER: [(1900, 4000), (1900, 2700)],
        tour.NORTH: [(0, -2700), (2500, -2700)],
    }
    data["names"] = [list(paths)]
    data["groups"] = [[[z for x, y in line for z in (u+x, v+y)] for line in paths.values()]]
    return data


class DriveTests(unittest.TestCase):
    def setUp(self):
        self.trip = drive.example(sample())

    def test_two_hours_of_gps_ignore_wall_drift_jitter_and_midnight(self):
        epoch = datetime(2026, 12, 31, 23, 59, 58, tzinfo=timezone.utc).timestamp()
        for drift in (-134, -105, 80):
            clock = vehicle.FixClock()
            clock.seed(100, epoch)
            for n in range(7200):
                # WSL wall time and the VM timer can progress at different rates.
                wall = epoch + n + drift*n/7199
                instant, second, utc = clock.sample(100.25 + n + (n%3)*0.01, wall)
                self.assertEqual((instant, second, utc.timestamp()), (100.25+n, n, epoch+n))
                self.assertIsNone(clock.sample(100.5 + n, wall))
            self.assertEqual((clock.missed, clock.wall_delta), (0, drift))

    def test_late_receiver_and_stall_keep_boot_epoch_and_skip_stale_fixes(self):
        clock = vehicle.FixClock()
        clock.seed(8.25, 2000)
        self.assertEqual(clock.sample(58.8, 2050)[1:], (50, datetime.fromtimestamp(2050, timezone.utc)))
        self.assertEqual(clock.sample(62.9, 1000)[1:], (54, datetime.fromtimestamp(2054, timezone.utc)))
        self.assertIsNone(clock.sample(63.3, 5000))
        self.assertEqual(clock.missed, 3)

    def test_serial_packets_and_telemetry_use_the_same_scheduled_position_and_utc(self):
        lab = vehicle.Vehicle(self.trip, True, 0)
        lab.clock.seed(0, datetime(2026, 12, 31, 23, 59, 43, tzinfo=timezone.utc).timestamp())
        lab.preview = 1
        with tempfile.TemporaryDirectory() as tmp, ExitStack() as stack:
            folder = Path(tmp)
            gps, _ = lab.connect(stack, folder)
            gps.settimeout(1)
            for slot, expected in [(16, "2026-12-31T23:59:59+00:00"), (17, "2027-01-01T00:00:00+00:00"),
                                   (20, "2027-01-01T00:00:03+00:00")]:
                lab.tick(slot + (0.07 if slot == 17 else 0), b"")
                fix = self.trip.fix(slot-13)
                packet = drive.receiver(fix, datetime.fromisoformat(expected))
                self.assertEqual(gps.recv(len(packet)), packet)
                row = gen4_live.last_fix(folder)
                self.assertEqual((row["utc"], row["simSecond"], row["elapsed"]), (expected, slot, slot-13))
            self.assertIn("GPS fix slots skipped", vehicle.warnings(lab.report("")))

    def test_long_circuit_follows_linked_roads_without_jumps(self):
        route = tour.Tour(town(), 4)
        self.assertTrue(4100 < route.duration < 4900)
        self.assertEqual(len(route.checkpoints), 40)
        self.assertEqual(route.fix(-1), self.trip.fix(-1))
        self.assertEqual(route.fix(route.duration+2).gear, "P")
        prev = route.fix(0)
        for i in range(1, math.ceil(route.duration*2)):
            cur = route.fix(i/2)
            step = drive.METRES * math.hypot(cur.latitude-prev.latitude,
                    (cur.longitude-prev.longitude)*math.cos(math.radians(route.lat)))
            self.assertAlmostEqual(step, (cur.speed+prev.speed)/4, delta=0.09)
            self.assertLessEqual(abs(cur.speed-prev.speed), 1.01)
            self.assertLess(abs((cur.course-prev.course+180)%360-180), 15)
            prev = cur
        self.assertEqual(len(set(name for _, name in route.captures)), len(route.captures))
        self.assertLess(route.lights[0], route.lights[1])

    def test_tour_does_not_bridge_missing_streets(self):
        with self.assertRaises(ValueError):
            tour.Tour(sample(), 1)
        with self.assertRaises(ValueError):
            tour.Tour(town(), 5)
        with self.assertRaises(ValueError):
            tour.between({1: {2}, 2: {1}}, 1, 3)

    def test_automatic_tour_requests_one_fm_tap_and_compares_home_pixels(self):
        from gen4lab.vm import panel
        lab = vehicle.Vehicle(tour.Tour(town(), 1), True, 0)
        with tempfile.TemporaryDirectory() as tmp, ExitStack() as stack:
            gps, _ = lab.connect(stack, Path(tmp))
            gps.settimeout(1)
            lab.preview = 10
            presses = []
            for sec in range(10, 36):
                if lab.tick(sec, bytes(panel.SIZE)):
                    presses.append(sec)
                gps.recv(1024)
            self.assertEqual(presses, [16])
            self.assertEqual(lab.tile_changes, 0)
            self.assertGreater(lab.tile_checks, 0)
            lab.tick(36, b"\xff"*panel.SIZE)
            self.assertEqual(lab.tile_changes, 1)
            self.assertTrue(any("FM" in s for s in vehicle.warnings(lab.report(""))))

    def test_refuse_ambiguous_or_missing_street_geometry(self):
        for name in ("Other", "Leforge Rd"):
            data = sample()
            data["names"][0][1] = name
            with self.assertRaises(ValueError):
                drive.example(data)
        data = sample()
        data["groups"][0][1][-2] += 280
        with self.assertRaises(ValueError):
            drive.example(data)
        data = sample()
        data["groups"][0].append(data["groups"][0][0])
        data["names"][0].append("Leforge Rd")
        with self.assertRaises(ValueError):
            drive.example(data)

    def test_route_follows_acceleration_stop_turn_braking_and_park(self):
        trip = self.trip
        self.assertLess(trip.duration, 65)
        previous = trip.fix(-1)
        self.assertEqual(previous.gear, "P")
        self.assertEqual(trip.fix(1).gear, "D")
        for i in range(670):
            fix = trip.fix(i/10)
            distance = math.hypot(fix.latitude - previous.latitude,
                                  (fix.longitude - previous.longitude)*math.cos(math.radians(fix.latitude)))
            self.assertAlmostEqual(distance*drive.METRES, (fix.speed + previous.speed) / 20, delta=0.009)
            self.assertLessEqual(abs(fix.speed - previous.speed), 0.201)
            self.assertLess(abs(fix.course - previous.course), 4)
            self.assertLessEqual(fix.speed, 13)
            self.assertGreaterEqual(fix.speed, 0)
            previous = fix
        self.assertAlmostEqual(trip.fix(6).course, 90)
        self.assertEqual(trip.fix(20).speed, 0)
        self.assertEqual(trip.fix(22).gear, "D")
        self.assertEqual(trip.fix(26).phase, "Right turn")
        self.assertAlmostEqual(trip.fix(45).course, 180)
        self.assertEqual(trip.fix(65).gear, "P")
        self.assertEqual(trip.fix(65), trip.fix(3600))

    def test_receiver_epoch_has_valid_lengths_units_and_framing(self):
        utc = datetime(2026, 12, 31, 23, 59, 58, tzinfo=timezone.utc)
        data = drive.receiver(drive.Fix(45, -90, 180, 10, "Driving"), utc)
        frames = re.findall(rb"\x81([^\x81\x82\x83]+)\x82", data)
        self.assertEqual(sum(len(f)+2 for f in frames), len(data))
        decoded = []
        for frame in frames:
            self.assertEqual((sum(frame) + 3) % 256, 0)
            decoded.append(re.sub(rb"\x80([\x00-\x03])", lambda m: bytes([128+m[1][0]]), frame)[:-1])
        self.assertEqual([len(f) for f in decoded], [20, 40, 48])
        clock, gps, fused = decoded
        self.assertEqual(struct.unpack_from("<HBBBBB", clock, 2), (2026, 12, 31, 23, 59, 58))
        for frame, offset in ((gps, 8), (fused, 9)):
            self.assertEqual(struct.unpack_from("<iihHH", frame, offset),
                             (1 << 29, -(1 << 30), 240, 32768, 1000))

    def test_drive_is_opt_in_with_guest_only_devices(self):
        so = b"\x7fELF\x01\x01" + bytes(10) + b"\x03\0\x28\0"
        exe = so[:16] + b"\x02\0\x28\0"
        with self.assertRaises(ValueError):
            board.additions(so, exe, exe, exe, exe, drive=True)
        args = dict(gpu=so, touch=exe, start="home", fstab="dev_mount extsd /mnt/extsd auto /old")
        plain = board.additions(so, exe, exe, exe, exe, **args)
        demo = board.additions(so, exe, exe, exe, exe, **args, drive=True)
        for marker in (b"symlink /dev/hvc1 /dev/ttyGPS1", b"chmod 0400 /dev/vport0p5"):
            self.assertNotIn(marker, plain)
            self.assertIn(marker, demo)

    def test_receiver_before_preview_and_separate_vehicle_stream(self):
        lab = vehicle.Vehicle(self.trip, False, 0)
        with tempfile.TemporaryDirectory() as tmp, ExitStack() as stack:
            folder = Path(tmp)
            gps, state = lab.connect(stack, folder)
            gps.settimeout(1)
            state.settimeout(1)
            lab.tick(1, b"")
            self.assertIsNone(gen4_live.last_fix(folder))
            lab.observe(b"Try Create Data Thread & Open Port (/dev/ttyGPS1")
            lab.tick(2, b"")
            self.assertIn(b"\x81\x30\x02", gps.recv(1024))
            self.assertFalse(gen4_live.last_fix(folder)["ready"])
            marker = stability.PREVIEW.encode()
            lab.observe(marker[:8])
            lab.observe(marker[8:])
            lab.tick(3, b"")
            self.assertEqual(state.recv(1), b"\0")
            with (folder / "controls").open("ab") as controls:
                controls.write(b"D1")
            lab.tick(4, b"")
            self.assertEqual(state.recv(1), bytes([5]))
            lab.tick(10, b"")
            self.assertEqual(state.recv(1), bytes([6]))
            self.assertGreater(gen4_live.last_fix(folder)["mph"], 0)
            lab.tick(100, b"")
            self.assertEqual(state.recv(1), bytes([4]))
            self.assertEqual(gen4_live.last_fix(folder)["phase"], "Arrived")
            with (folder / "controls").open("ab") as controls:
                controls.write(b"!")
            with self.assertRaises(ValueError):
                lab.tick(101, b"")

    def test_commanded_motion_is_not_g45_reception(self):
        lab = vehicle.Vehicle(self.trip, True, 0)
        lab.epochs = 300
        self.assertEqual(lab.report("LAB_STATE_MOVING")["checkpointsInOrder"], 0)

        def position(t):
            fix = self.trip.fix(t)
            return f"M State DispMM[({round(fix.longitude*360000)},{round(fix.latitude*360000)}),900,432]"

        self.assertEqual(lab.report(position(68) + position(22) + position(0))["checkpointsInOrder"], 1)
        result = lab.report("M State DispMM[(0,0),0,0]" + position(0) * 3 + position(22) + position(68))
        self.assertEqual(result["checkpointsInOrder"], 3)
        self.assertEqual(result["distinctPositions"], 3)
        self.assertEqual(result["peakDisplayKph"], 43.2)

    def test_automatic_drive_starts_after_preview_and_stays_parked(self):
        lab = vehicle.Vehicle(self.trip, True, 0)
        with tempfile.TemporaryDirectory() as tmp, ExitStack() as stack:
            folder = Path(tmp)
            gps, state = lab.connect(stack, folder)
            gps.settimeout(1)
            state.settimeout(1)
            lab.preview = 10
            for second in range(10, 130):
                lab.tick(second, bytes([second]))
                self.assertTrue(gps.recv(1024))
                lab.tick(second + 0.25, b"duplicate")
            self.assertEqual(lab.epochs, 120)
            self.assertEqual(lab.start, 22)
            self.assertEqual(lab.captures, [name for _, name in vehicle.CAPTURES])
            for offset, name in vehicle.CAPTURES:
                self.assertEqual((folder / f"drive-{name}.rgb565").read_bytes(), bytes([22 + offset]))
            expected = [0, 1, 2, 1, 2, 1, 0, 4, 0]
            for value in expected:
                self.assertEqual(state.recv(1), bytes([value]))
            lab.tick(3600, b"later")
            self.assertEqual(lab.epochs, 121)
            counts = lab.report("")
            self.assertEqual(counts["fixesSent"], 121)
            self.assertEqual(counts["fixesInDrive"], 64)
            self.assertGreater(counts["movingFixes"], 0)
            self.assertLess(counts["movingFixes"], counts["fixesInDrive"])
            last = gen4_live.last_fix(folder)
            self.assertEqual((last["gear"], last["mph"], last["lights"]), ("P", 0, False))

    def test_automatic_checks_need_vehicle_feedback_and_light_changes_in_order(self):
        lab = vehicle.Vehicle(self.trip, True, 0)
        lab.captures = [label for _, label in vehicle.CAPTURES]
        route = "LAB_VEHICLE_READY [GPS Open] Port Connect Success!! "
        for t in (0, 22, 70):
            fix = self.trip.fix(t)
            route += f"M State DispMM[({round(fix.longitude*360000)},{round(fix.latitude*360000)}),900,432]"
        motion = "Driving staus changed to : true Driving staus changed to : false "
        gear = ("Parking status changed to : false Pposition status changed to : false "
                "Dposition status changed to : 1 " + motion * 2 + "Parking status changed to : true "
                "Pposition status changed to : true Dposition status changed to : 0 ")
        on, off = ("Illuminater staus changed to : " + b for b in ("true", "false"))
        night, day = "changeDayNight(bNight:1", "changeDayNight(bNight:0"
        lights = day + on + night + off + day
        self.assertEqual(vehicle.warnings(lab.report(route + gear + lights)), [])
        parked = "Parking status changed to : true Pposition status changed to : true "
        repeat = lab.report(route + parked + gear + lights + parked)
        self.assertEqual(repeat["parkChanges"], ["true", "false", "true", "true"])
        self.assertEqual(vehicle.warnings(repeat), [])
        for bad in (["true", "true"], ["false"], ["false", "true", "false", "true"]):
            for signal in ("parkChanges", "parkingBrakeChanges"):
                self.assertIn("gear or motion sequence incomplete",
                              vehicle.warnings({**repeat, signal: bad}))
        self.assertIn("gear or motion sequence incomplete",
                      vehicle.warnings(lab.report(route + gear.replace(motion, "", 1) + lights)))
        self.assertIn("gear or motion sequence incomplete",
                      vehicle.warnings(lab.report(route + motion + gear.replace(motion, "", 1) + lights)))
        for wrong in (night + on + off + day, on + night + day + off, on + night + off):
            self.assertIn("automatic night and day sequence incomplete",
                          vehicle.warnings(lab.report(route + gear + wrong)))
        lab.captures.pop()
        self.assertIn("missing drive captures", vehicle.warnings(lab.report(route + gear + lights)))

    def test_viewer_sends_only_fixed_controls_once_and_handles_partial_telemetry(self):
        with tempfile.TemporaryDirectory() as tmp:
            window = object.__new__(gen4_live.Window)
            window.ended = window.driving = False
            window.folder = Path(tmp)
            window.lamps, window.go = Mock(), Mock()
            for control in (b"D", b"D", b"123", b"1", b"0"):
                window.control(control)
            self.assertEqual((window.folder / "controls").read_bytes(), b"D10")
            record = {"phase": "Parked", "gear": "P"}
            (window.folder / "telemetry.jsonl").write_text(json.dumps(record) + "\n{")
            self.assertEqual(gen4_live.last_fix(window.folder), record)
