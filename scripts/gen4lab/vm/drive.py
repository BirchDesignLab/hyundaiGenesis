"""A repeatable, offline drive near G45's factory starting point. No physical I/O."""
from bisect import bisect_right
from dataclasses import dataclass
from itertools import accumulate, pairwise
from math import atan2, cos, degrees, dist, radians
import struct

from gen4lab import roads


# Public example near the factory location. Read the actual centerlines
# from the user's verified map at runtime. Never ship a trace or map data.
EXAMPLE = (42.275, -83.625)
METRES = 111_200


def interpolate(a, b, fraction):
    return tuple(x + (y - x) * fraction for x, y in zip(a, b))


class Path:
    """A polyline in local east/north metres, sampled by along-road distance."""

    def __init__(self, points):
        self.points = points
        self.lengths = list(accumulate((dist(a, b) for a, b in pairwise(points)), initial=0))
        self.length = self.lengths[-1]
        if self.length == 0:
            raise ValueError("empty drive segment")

    def at(self, distance):
        if distance >= self.length:
            return self.points[-1]
        if distance <= 0:
            return self.points[0]
        i = bisect_right(self.lengths, distance)
        lo, hi = self.lengths[i-1:i+1]
        return interpolate(*self.points[i-1:i+1], (distance - lo) / (hi - lo))


def approach_and_turn(sample):
    """Find the shared vertex, approach eastbound and turn south. No inferred routing."""
    lines = {"Geddes Rd": [], "Leforge Rd": []}
    for paths, names in zip(sample["groups"], sample["names"]):
        for path, name in zip(paths, names):
            if name in lines:
                lines[name].append(list(zip(path[::2], path[1::2])))
    intersections = [(a, b, p) for a in lines["Geddes Rd"] for b in lines["Leforge Rd"]
                     for p in set(a).intersection(b)]
    if len(intersections) != 1:
        raise ValueError("expected one junction in the verified G45 sample")
    a, b, (x, y) = intersections[0]
    left, bottom, _ = sample["tiles"][0]
    lat = (bottom + 2 - y / roads.GRID + 304) / 48
    lon = (left + x / roads.GRID) / 32 - 172
    if dist((lat, lon), EXAMPLE) > 0.005:
        raise ValueError("unexpected factory drive location")
    dx = METRES * cos(radians(lat)) / (roads.GRID * 32)
    dy = METRES / (roads.GRID * 48)

    def leg(line, axis, length):
        i = line.index((x, y))
        points = [((u-x)*dx, (y-v)*dy) for u, v in line]
        side = points[i:] if points[-1][axis] < 0 else points[i::-1]
        segment = Path(side)
        if segment.length < length or segment.at(length)[axis] > -0.9 * length:
            raise ValueError("expected the west and south legs of the factory drive")
        return [segment.at(d) for d in range(12, length+1, 2)]

    west, south = leg(a, 0, 150), leg(b, 1, 350)
    # Round the corner instead of changing course by 90 degrees in one fix.
    turn = [interpolate(interpolate(west[0], (0, 0), f), interpolate((0, 0), south[0], f), f)
            for f in (i/20 for i in range(1, 20))]
    return (lat, lon), Path(west[::-1]), Path([west[0], *turn, *south])


def example(sample):
    return Trip(*approach_and_turn(sample))


@dataclass(frozen=True)
class Fix:
    latitude: float
    longitude: float
    course: float
    speed: float  # metres per second
    phase: str

    @property
    def gear(self):
        return "P" if self.phase in ("Parked", "Arrived") else "D"


class Route:
    """Integrate linear speed ramps along one continuous centerline."""

    def __init__(self, origin, path):
        self.lat, self.lon = origin
        self.path = path
        self.phases = []
        self.duration = 0

    def add(self, phase, seconds, target):
        if seconds <= 0:
            raise ValueError("drive segment too short for speed profile")
        self.phases.append((phase, seconds, target))
        self.duration += seconds

    def fix(self, elapsed):
        speed = distance = 0
        for phase, duration, target in self.phases:
            if elapsed < 0:
                phase = "Parked"
                break
            if elapsed < duration:
                current = speed + (target - speed) * elapsed / duration
                distance += elapsed * (speed + current) / 2
                speed = current
                break
            distance += duration * (speed + target) / 2
            speed = target
            elapsed -= duration
        else:
            phase = "Arrived"
        x, y = self.path.at(distance)
        a, b = self.path.at(distance-3), self.path.at(distance+3)
        course = degrees(atan2(b[0]-a[0], b[1]-a[1])) % 360
        return Fix(self.lat + y / METRES, self.lon + x / (METRES * cos(radians(self.lat))),
                   course, speed, phase)


class Trip(Route):
    """Acceleration, a full stop, a low-speed turn, cruising and a final stop."""

    def __init__(self, origin, approach, departure):
        super().__init__(origin, Path(approach.points + departure.points[1:]))
        add = self.add
        add("In gear", 2, 0)
        add("Eastbound", 6, 12)
        add("Eastbound", (approach.length - 72) / 12, 12)
        add("Braking", 6, 0)
        add("Stopped", 4, 0)
        add("Right turn", 3, 4)
        add("Right turn", 4, 4)
        add("Southbound", 6, 13)
        add("Southbound", (departure.length - 6 - 16 - 51 - 45.5) / 13, 13)
        add("Braking", 7, 0)
        add("Stopped", 2, 0)


def _frame(message):
    """HIPPO serial framing. Escaping preserves the 8-bit sum of the frame."""
    data = bytearray([0x81])
    for byte in (*message, (-3 - sum(message)) & 255):
        if 0x80 <= byte <= 0x83:
            data.extend((0x80, byte - 0x80))
        else:
            data.append(byte)
    data.append(0x82)
    return bytes(data)


def receiver(fix, utc):
    """Synthetic UTC, satellite fix and fused position for the G45 serial receiver."""
    clock = bytearray(20)
    struct.pack_into("<BBHBBBBB", clock, 0, 0x32, 1, utc.year, utc.month, utc.day,
                     utc.hour, utc.minute, utc.second)
    struct.pack_into("<HHH", clock, 10, 410, 230, 333)
    clock[19] = 8
    # The E543 GPS HAL uses signed semicircles, binary angles and cm/s.
    scale = (1 << 31) / 180
    lat, lon = round(fix.latitude * scale), round(fix.longitude * scale)
    heading = round(fix.course * 65536 / 360) % 65536
    speed = round(fix.speed * 100)
    gps = bytearray(40)
    struct.pack_into("<BB4xBBiihHH", gps, 0, 0x31, 2, 8, 0x31, lat, lon, 240, heading, speed)
    # No raw wheel or inertial sensors. Leave their status bytes clear.
    # The fused estimate follows the same trajectory as the satellite fix.
    fused = bytearray(48)
    struct.pack_into("<BBB6xiihHH", fused, 0, 0x30, 2, 1, lat, lon, 240, heading, speed)
    struct.pack_into("<HHHH", fused, 29, 3, 5, 182, 20)
    return _frame(clock) + _frame(gps) + _frame(fused)
