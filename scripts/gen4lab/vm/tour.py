"""An optional endurance circuit on named roads in the verified G45 sample."""
from collections import defaultdict, deque
from math import ceil, cos, radians

from gen4lab import roads
from . import drive


# The route is a lab scenario, not routing advice. Speeds are in m/s.
GEDDES, LEFORGE, PROSPECT = "Geddes Rd", "Leforge Rd", "N Prospect Rd"
WEST, EAST, RIVER, HOLMES, NORTH = "W Clark Rd", "E Clark Rd", "N River St", "Holmes Rd", "Vreeland Rd"
CORNER, TURN_SPEED = 16, 4.0


def street_graph(sample):
    """Keep exact shared vertices across tile seams. Never snap across a gap."""
    streets = defaultdict(lambda: defaultdict(set))
    for paths, names in zip(sample["groups"], sample["names"]):
        for path, name in zip(paths, names):
            if name not in (GEDDES, LEFORGE, PROSPECT, WEST, EAST, RIVER, HOLMES, NORTH):
                continue
            points = list(zip(path[::2], path[1::2]))
            for a, b in zip(points, points[1:]):
                if a != b:
                    streets[name][a].add(b)
                    streets[name][b].add(a)
    return streets


def between(street, origin, end):
    queue, parent = deque([origin]), {origin: None}
    while queue:
        point = queue.popleft()
        if point == end:
            path = []
            while point is not None:
                path.append(point)
                point = parent[point]
            return path[::-1]
        for child in sorted(street.get(point, ())):
            if child not in parent:
                parent[child] = point
                queue.append(child)
    raise ValueError("disconnected road in the G45 circuit")


def itinerary(sample, laps):
    """Clockwise and counterclockwise loops connected at Geddes and Leforge."""
    streets = street_graph(sample)

    def junction(a, b):
        vertices = streets[a].keys() & streets[b].keys()
        if len(vertices) != 1:
            raise ValueError(f"expected one {a} / {b} junction")
        return vertices.pop()

    origin = junction(GEDDES, LEFORGE)
    start, approach, _ = drive.approach_and_turn(sample)
    dx = drive.METRES * cos(radians(start[0])) / (roads.GRID * 32)
    dy = drive.METRES / (roads.GRID * 48)

    def leg(name, start, finish):
        points = between(streets[name], start, finish)
        return [((u-origin[0])*dx, (origin[1]-v)*dy) for u, v in points]

    south = junction(LEFORGE, WEST)
    river = junction(WEST, RIVER)
    east = junction(EAST, PROSPECT)
    bend = junction(RIVER, HOLMES)
    corner = junction(HOLMES, PROSPECT)
    middle = junction(GEDDES, PROSPECT)
    north = junction(LEFORGE, NORTH)
    top = junction(NORTH, PROSPECT)
    # Begin on the original eastbound approach, before the short trip's fillet.
    arrival = leg(LEFORGE, origin, south)
    legs = [(approach.points + [(0, 0)], 11, 6)]
    for i in range(laps):
        # Alternate the residential detour and the direct crossing. The last
        # field is a simulated queue at the end of the street, in seconds.
        legs.append((arrival, (15, 13, 16, 14)[i], (12, 8, 16, 6)[i]))
        clark = leg(WEST, south, river)
        if i % 2 == 0:
            legs.extend([(clark, 13, 4), (leg(RIVER, river, bend), 10, 6),
                         (leg(HOLMES, bend, corner), 9, 12),
                         (leg(PROSPECT, corner, middle), 14, 17)])
        else:
            if river != junction(WEST, EAST):
                raise ValueError("unexpected Clark Road crossing")
            legs.extend([(clark + leg(EAST, river, east)[1:], 14, 9),
                         (leg(PROSPECT, east, middle), 16, 13)])
        legs.extend([(leg(GEDDES, middle, origin), 16, 0),
                     (leg(LEFORGE, origin, north), 13, 5),
                     (leg(NORTH, north, top), 12 + i, 7),
                     (leg(PROSPECT, top, middle), 15, (4, 18, 7, 12)[i]),
                     (leg(GEDDES, middle, origin), 14, 9)])
    final = drive.Path(arrival)
    legs.append(([final.at(s) for s in range(0, 351, 5)], 12, 0))
    return start, legs


def geometry(legs):
    """Trim the ends of adjacent streets and join their tangents continuously."""
    for i, (points, cruise, wait) in enumerate(legs):
        path = drive.Path(points)
        begin = CORNER if i else 0
        last = i == len(legs) - 1
        end = path.length - (0 if last else CORNER)
        if end <= begin:
            raise ValueError("insufficient room for a turn")
        line = [path.at(begin)]
        for s in range(begin+4, int(end)-3, 4):
            # Average over a few metres to suppress quantization of short segments.
            line.append(tuple(sum(axis)/3 for axis in zip(path.at(s-4), path.at(s), path.at(s+4))))
        line.append(path.at(end))
        turn = None
        if not last:
            following = drive.Path(legs[i+1][0])
            a, b, c = line[-1], points[-1], following.at(CORNER)
            if b != following.points[0]:
                raise ValueError("discontinuous circuit")
            curve = []
            for j in range(33):
                f = j/32
                curve.append(drive.interpolate(drive.interpolate(a, b, f), drive.interpolate(b, c, f), f))
            direction = (b[0]-a[0])*(c[1]-b[1]) - (b[1]-a[1])*(c[0]-b[0])
            turn = drive.Path(curve), "Left turn" if direction > 0 else "Right turn"
        yield drive.Path(line), cruise, wait, turn


class Tour(drive.Route):
    def __init__(self, sample, laps):
        if not 1 <= laps <= 4:
            raise ValueError("expected one to four circuits")
        origin, legs = itinerary(sample, laps)
        segments = list(geometry(legs))
        points = [segments[0][0].points[0]]
        for road, _, _, turn in segments:
            points.extend(road.points[1:])
            if turn:
                points.extend(turn[0].points[1:])
        super().__init__(origin, drive.Path(points))
        self.laps = laps
        self.checkpoints = [-1]
        self.captures = [(-3, "start")]
        self.add("In gear", 2, 0)
        speed = 0
        for i, (road, cruise, wait, turn) in enumerate(segments):
            # v² - u² = 2as. Leave five metres after a stop to roll into a turn.
            exit_speed = 0 if wait or not turn else TURN_SPEED
            start = (cruise-speed)/1.6
            brake = (cruise-exit_speed)/2
            remaining = road.length - (cruise+speed)*start/2 - (cruise+exit_speed)*brake/2
            self.add("Accelerating", start, cruise)
            self.checkpoints.append(self.duration + remaining/(2*cruise))
            if i == 1:
                self.captures.append((self.duration + 12, "leforge"))
            if i == 3:
                self.captures.append((self.duration + 8, "neighborhood"))
            self.add("Cruising", (remaining - (5 if wait else 0))/cruise, cruise)
            self.add("Braking", brake, exit_speed)
            if wait:
                if not i:
                    self.captures.append((self.duration+4, "stop"))
                self.add("Stopped", wait, 0)
                self.add("Accelerating", 2.5, TURN_SPEED)
            if turn:
                path, direction = turn
                if i in (0, 1):
                    self.captures.append((self.duration+5, "right" if not i else "left"))
                self.add(direction, path.length/TURN_SPEED, TURN_SPEED)
                speed = TURN_SPEED
        self.add("Stopped", 3, 0)
        self.checkpoints.append(self.duration)
        self.lights = (ceil(self.duration*0.36), ceil(self.duration*0.72))
        self.captures.extend([(self.lights[0]+30, "night"), (self.lights[1]+30, "day"),
                              (self.duration+15, "finish")])
        self.captures.extend((t, f"t{t:04d}") for t in range(0, int(self.duration), 15))
        self.captures.sort()
