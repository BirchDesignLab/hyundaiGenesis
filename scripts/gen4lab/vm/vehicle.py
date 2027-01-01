"""Optional GPS and vehicle inputs for one disposable live board."""
from datetime import datetime, timezone
from itertools import groupby
import json
from math import cos, radians
import re
import select
import socket
import time

from . import drive, panel, stability


CAPTURES = ((-3, "start"), (14, "east"), (22, "stop"), (31, "turn"),
            (52, "south"), (73, "finish"), (87, "lamps"), (102, "day"))


class Vehicle:
    def __init__(self, trip, automatic, offset):
        self.trip = trip
        self.automatic = automatic
        self.offset = offset or 0
        self.tail = b""
        self.receiver = self.preview = self.start = None
        self.next_fix = 0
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
        if now < self.next_fix or (self.receiver is None and self.preview is None):
            return
        self.next_fix = self.next_fix + 1 if now - self.next_fix < 0.5 else now + 1
        if self.preview is not None:
            if self.automatic:
                self.start = self.preview + 12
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
            self.lamps = 76 <= elapsed < 91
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
        utc = datetime.fromtimestamp(time.time() + self.offset, timezone.utc)
        self.gps.sendall(drive.receiver(fix, utc))
        self.epochs += 1
        self.in_drive += gear != 0
        self.moving += gear == 2
        record = dict(utc=utc.isoformat(timespec="seconds"), ready=self.preview is not None,
                      elapsed=round(elapsed, 2), phase=fix.phase, gear=fix.gear, lights=self.lamps,
                      latitude=round(fix.latitude, 7), longitude=round(fix.longitude, 7),
                      mph=round(fix.speed * 3600 / 1609.344, 1), course=round(fix.course, 1))
        print(json.dumps(record), file=self.telemetry, flush=True)
        if self.automatic and self.preview is not None:
            for second, label in CAPTURES:
                if second <= elapsed < second + 2 and label not in self.captures:
                    with (self.folder / f"drive-{label}.rgb565").open("xb") as out:
                        out.write(screen)
                    self.captures.append(label)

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
        points = [self.trip.fix(t) for t in (-1, 22, self.trip.duration)]
        reached = 0
        for lat, lon in positions:
            goal = points[reached]
            x = (goal.latitude - lat) * drive.METRES
            y = (goal.longitude - lon) * drive.METRES * cos(radians(goal.latitude))
            if x*x + y*y < 50**2:
                reached += 1
                if reached == len(points):
                    break
        after_on = log.partition("Illuminater staus changed to : true")[2]
        night, _, after_off = after_on.partition("Illuminater staus changed to : false")
        in_drive = log.partition("Dposition status changed to : 1")[2].partition(
            "Dposition status changed to : 0")[0]
        motion = r"Driving staus changed to : (true|false)"
        return {
            "fixesSent": self.epochs, "fixesInDrive": self.in_drive, "movingFixes": self.moving,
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
    if (not report["serialConnected"] or report["serialOpenFailed"]
            or report["checkpointsInOrder"] != 3 or report["peakDisplayKph"] < 10):
        missing.append("G45 route not confirmed")
    if (not report["vehicleReady"] or report["driveChanges"] != ["1", "0"]
            or not returned_to_park(report["parkChanges"])
            or not returned_to_park(report["parkingBrakeChanges"])
            or report["motionChanges"] != report["motionInDrive"]
            or report["motionInDrive"] != ["true", "false"] * 2):
        missing.append("gear or motion sequence incomplete")
    if (report["lightChanges"][-2:] != ["true", "false"] or not report["nightRequested"]
            or not report["dayRestored"]):
        missing.append("automatic night and day sequence incomplete")
    if report["captures"] != [label for _, label in CAPTURES]:
        missing.append("missing drive captures")
    return missing
