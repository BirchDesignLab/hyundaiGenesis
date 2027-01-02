"""Optional GPS and vehicle inputs for one disposable live board."""
from datetime import datetime, timezone
from itertools import groupby
import json
from math import cos, floor, radians
import re
import select
import socket
import time

from . import drive, panel, stability, tour


CAPTURES = ((-3, "start"), (14, "east"), (22, "stop"), (31, "turn"),
            (52, "south"), (73, "finish"), (87, "lamps"), (102, "day"))


def radio_tile(screen):
    """The FM title and frequency on the right side of factory Home."""
    return b"".join(screen[(y*panel.WIDTH+470)*2:(y*panel.WIDTH+720)*2] for y in range(80, 265))


class FixClock:
    """One UTC anchor and one monotonic schedule for both motion and GPS."""
    def __init__(self):
        self.origin = self.first = self.last = None
        self.missed = 0
        self.wall_delta = 0

    def seed(self, now, utc):
        self.origin = now
        self.epoch = int(utc)

    def sample(self, now, wall):
        if self.origin is None:
            self.seed(now, wall)
        if self.first is None:
            self.first = now
        # Skip expired slots on a stall. Never bunch fixes or advance the
        # clock by counting callbacks. Subsecond dispatch jitter stays local.
        slot = floor(now - self.first)
        if self.last is not None:
            if slot <= self.last:
                return None
            self.missed += slot - self.last - 1
        self.last = slot
        second = floor(self.first - self.origin) + slot
        utc = self.epoch + second
        self.wall_delta = int(wall) - utc
        return self.first + slot, second, datetime.fromtimestamp(utc, timezone.utc)


class Vehicle:
    def __init__(self, trip, automatic, offset):
        self.trip = trip
        self.automatic = automatic
        self.touring = isinstance(trip, tour.Tour)
        self.radio_tap = None
        self.tile = None
        self.tile_checks = self.tile_changes = 0
        self.schedule = trip.captures if self.touring else CAPTURES
        self.offset = offset or 0
        self.tail = b""
        self.receiver = self.preview = self.start = None
        self.clock = FixClock()
        self.lamps = False
        self.last_state = None
        self.epochs = 0
        self.in_drive = self.moving = 0
        self.captures = []

    def connect(self, stack, folder):
        """Two point-to-point streams. No listeners, host devices or outside routes."""
        def pair():
            guest, host = socket.socketpair()
            stack.enter_context(guest)
            stack.enter_context(host)
            host.settimeout(0.25)
            return guest, host

        self.folder = folder
        gps, self.gps = pair()
        state, self.state = pair()
        self.commands = stack.enter_context((folder / "controls").open("x+b", buffering=0))
        self.telemetry = stack.enter_context((folder / "telemetry.jsonl").open("x", encoding="ascii"))
        return gps, state

    def observe(self, chunk):
        """Called by the UART reader. Boot and verification times vary between PCs."""
        if self.preview is not None:
            return
        data = self.tail + chunk
        if self.receiver is None and b"Open Port (/dev/ttyGPS1" in data:
            self.receiver = time.monotonic()
        if stability.PREVIEW.encode() in data:
            self.preview = time.monotonic()
        self.tail = data[-64:]

    def tick(self, now, screen):
        if self.receiver is None and self.preview is None:
            return
        sample = self.clock.sample(now, time.time() + self.offset)
        if sample is None:
            return
        now, second, utc = sample
        if self.preview is not None:
            if self.automatic:
                self.start = self.preview + (20 if self.touring else 12)
            else:
                for command in self.commands.read(32):
                    if command == ord("D"):
                        if self.start is None:
                            self.start = now
                    elif command in b"01":
                        self.lamps = command == ord("1")
                    else:
                        raise ValueError("invalid drive control")
        elapsed = now - self.start if self.start is not None else -1
        if self.automatic:
            on, off = self.trip.lights if self.touring else (76, 91)
            self.lamps = on <= elapsed < off
        fix = self.trip.fix(elapsed)
        gear = 0 if fix.gear == "P" else 1 if fix.speed < 0.1 else 2
        state = gear | (4 if self.lamps else 0)
        if self.preview is not None and state != self.last_state:
            self.state.sendall(bytes([state]))
            self.last_state = state
        # Keep only outgoing fixes. Receiver configuration sent back by the
        # guest cannot select a command, path or physical device on the PC.
        if select.select([self.gps], [], [], 0)[0]:
            self.gps.recv(4096)
        self.gps.sendall(drive.receiver(fix, utc))
        self.epochs += 1
        self.in_drive += gear != 0
        self.moving += gear == 2
        if self.tile is not None:
            self.tile_checks += 1
            self.tile_changes += radio_tile(screen) != self.tile
        record = dict(utc=utc.isoformat(timespec="seconds"), simSecond=second,
                      wallMinusGps=self.clock.wall_delta, ready=self.preview is not None,
                      elapsed=round(elapsed, 2), phase=fix.phase, gear=fix.gear, lights=self.lamps,
                      latitude=round(fix.latitude, 7), longitude=round(fix.longitude, 7),
                      mph=round(fix.speed * 3600 / 1609.344, 1), course=round(fix.course, 1))
        if self.automatic and self.preview is not None:
            for target, label in self.schedule:
                if target <= elapsed < target + 2 and label not in self.captures:
                    with (self.folder / f"drive-{label}.rgb565").open("xb") as out:
                        out.write(screen)
                    self.captures.append(label)
                    record.setdefault("captures", []).append(label)
                    if self.touring and label == "start":
                        self.tile = radio_tile(screen)
        tap = (self.automatic and self.touring and self.start is not None
               and self.radio_tap is None and -14 <= elapsed < 0)
        if tap:
            self.radio_tap = second
            record["action"] = "Radio/Media"
        print(json.dumps(record), file=self.telemetry, flush=True)
        return tap

    def save_images(self):
        for name in self.captures:
            path = self.folder / f"drive-{name}.rgb565"
            with path.with_suffix(".png").open("xb") as out:
                out.write(panel.png(path.read_bytes()))

    def report(self, log):
        # Use G45's display position after map matching. The nearby GPS and
        # DR fields are inputs, and the startup (0,0) is not a location.
        samples = [tuple(map(int, match)) for match in re.findall(
            r"M State DispMM\[\((-?\d{1,8}),(\d{1,8})\),(\d{1,4}),(\d{1,4})\]", log)]
        positions = [(lat/360000, lon/360000) for lon, lat, _, _ in samples if lon and lat]
        targets = self.trip.checkpoints if self.touring else (-1, 22, self.trip.duration)
        points = [self.trip.fix(t) for t in targets]
        reached = 0
        for lat, lon in positions:
            goal = points[reached]
            x = (goal.latitude - lat) * drive.METRES
            y = (goal.longitude - lon) * drive.METRES * cos(radians(goal.latitude))
            if x*x + y*y < (80 if self.touring else 50)**2:
                reached += 1
                if reached == len(points):
                    break
        after_on = log.partition("Illuminater staus changed to : true")[2]
        night, _, after_off = after_on.partition("Illuminater staus changed to : false")
        in_drive = log.partition("Dposition status changed to : 1")[2].partition(
            "Dposition status changed to : 0")[0]
        motion = r"Driving staus changed to : (true|false)"
        fm = "radio.widgetupdate / AV off : false / curMode : FM1/"
        powered = log.partition(fm)[2]
        return {
            "tourLaps": self.trip.laps if self.touring else 0,
            "distanceMetres": round(self.trip.path.length), "durationSeconds": round(self.trip.duration, 2),
            "checkpointsExpected": len(points), "expectedCaptures": [label for _, label in self.schedule],
            "stopsExpected": sum(phase == "Stopped" for phase, _, _ in self.trip.phases),
            "radioTapSecond": self.radio_tap, "fmUpdates": log.count(fm),
            "radioTileChecks": self.tile_checks, "radioTileChanges": self.tile_changes,
            "fmBeforeDrive": fm in log.partition("Dposition status changed to : 1")[0],
            "widgetOffAfterFm": "widgetupdate / AV off : true" in powered,
            "fixesSent": self.epochs, "fixesInDrive": self.in_drive, "movingFixes": self.moving,
            "missedFixSlots": self.clock.missed, "wallMinusGps": self.clock.wall_delta,
            "serialOpenFailed": "/dev/ttyGPS1 open failed" in log,
            "serialConnected": "[GPS Open] Port Connect Success!!" in log,
            "positionsReported": len(positions), "distinctPositions": len(set(positions)),
            "peakDisplayKph": max((sample[3] for sample in samples), default=0) / 10,
            "checkpointsInOrder": reached, "captures": self.captures,
            "vehicleReady": "LAB_VEHICLE_READY" in log,
            "motionChanges": re.findall(motion, log),
            "motionInDrive": re.findall(motion, in_drive),
            "parkingBrakeChanges": re.findall(r"Parking status changed to : (true|false)", log),
            "parkChanges": re.findall(r"Pposition status changed to : (true|false)", log),
            "driveChanges": re.findall(r"Dposition status changed to : (\d)", log),
            "lightChanges": re.findall(r"Illuminater staus changed to : (true|false)", log),
            "nightRequested": "changeDayNight(bNight:1" in night,
            "dayRestored": "changeDayNight(bNight:0" in after_off,
        }


def warnings(report):
    """Expected evidence from the fully automatic scenario only."""
    def returned_to_park(values):
        # A restarted service can announce the same parked state again.
        # Preserve every sample in the report and check actual transitions.
        changes = [value for value, _ in groupby(values)]
        return changes in (["false", "true"], ["true", "false", "true"])

    missing = []
    if report.get("missedFixSlots"):
        missing.append("GPS fix slots skipped")
    if (not report["serialConnected"] or report["serialOpenFailed"]
            or report["checkpointsInOrder"] != report["checkpointsExpected"] or report["peakDisplayKph"] < 10):
        missing.append("G45 route not confirmed")
    if report["tourLaps"] and (report["radioTapSecond"] is None or not report["fmBeforeDrive"]
                               or report["widgetOffAfterFm"] or not report["radioTileChecks"]
                               or report["radioTileChanges"]):
        missing.append("FM on Home not confirmed throughout the tour")
    if (not report["vehicleReady"] or report["driveChanges"] != ["1", "0"]
            or not returned_to_park(report["parkChanges"])
            or not returned_to_park(report["parkingBrakeChanges"])
            or report["motionChanges"] != report["motionInDrive"]
            or report["motionInDrive"] != ["true", "false"] * report["stopsExpected"]):
        missing.append("gear or motion sequence incomplete")
    if (report["lightChanges"][-2:] != ["true", "false"] or not report["nightRequested"]
            or not report["dayRestored"]):
        missing.append("automatic night and day sequence incomplete")
    if report["captures"] != report["expectedCaptures"]:
        missing.append("missing drive captures")
    return missing
