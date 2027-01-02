"""Parked tap-to-pixel checks in a fresh Birch session. No driver profile."""
import json
from statistics import median
import time

from . import live, panel, response


# The first check uses only the touched button. The second uses a separate
# reference from the settled screen, never just a pressed highlight.
BODY = (16, 74, 784, 382)
STATION = (222, 80, 585, 187)
SCENE = (343, 82, 784, 261)
STEPS = (
    ("Menu", 733, 438, BODY),
    ("Apps", 667, 294, BODY),
    ("Media", 133, 136, BODY),
    ("Climate", 600, 438, BODY),
    ("Home", 66, 438, SCENE),
    # G45 can change between samples. Check the right pane and dock.
    ("Map", 200, 438, (407, 68, 786, 390)),
    ("Radio", 333, 438, BODY),
    ("AM", 273, 338, STATION),
    ("FM", 102, 338, STATION),
    ("Return", 66, 438, SCENE),
    ("Emerald", 770, 32, SCENE),
    ("Forest", 658, 32, SCENE),
)


def button(x, y):
    w, h = (19, 20) if y < 64 else (53, 28)
    return x-w, y-h, x+w, y+h


def target(pixels, area):
    return response.region(pixels, area) + response.region(pixels, response.BIRCH_HOME)


def snapshot(folder):
    if (folder / "closed").exists():
        raise RuntimeError("guest stopped")
    try:
        raw = (folder / "screen.rgb565").read_bytes()
        if len(raw) == panel.SIZE:
            return raw
    except (PermissionError, FileNotFoundError):
        pass
    return None


def sample(folder, stream, step, ref):
    name, x, y, area = step
    before = snapshot(folder)
    if not before:
        raise RuntimeError("missing panel frame")
    region = button(x, y)
    resting = response.region(before, region)
    if ref and target(before, area) == ref:
        raise RuntimeError("already at target " + name)
    pressed = released = None
    start = time.perf_counter()
    stream.write(live.touch(live.DOWN, x, y))
    try:
        while time.perf_counter() - start < .070:
            if pressed is None:
                raw = snapshot(folder)
                if raw and response.region(raw, region) != resting:
                    pressed = time.perf_counter()
            time.sleep(.002)
    finally:
        released = time.perf_counter()
        stream.write(live.touch(live.UP, x, y))
    if ref is None:
        time.sleep(1.4)
        raw = snapshot(folder)
        if not raw or target(raw, area) == target(before, area):
            raise RuntimeError("no transition to " + name)
        return raw
    while time.perf_counter() - released < 4:
        raw = snapshot(folder)
        if raw and target(raw, area) == ref:
            end = time.perf_counter()
            return dict(target=name, downMs=round((pressed-start)*1000, 1) if pressed else None,
                        afterReleaseMs=round((end-released)*1000, 1), totalMs=round((end-start)*1000, 1))
        time.sleep(.004)
    raise RuntimeError("unconfirmed target " + name)


def exercise(folder, report, rounds):
    # Prime the radio, then collect a settled reference for each target.
    with (folder / "touch").open("ab", buffering=0) as stream:
        for x, y in [(333, 438), (102, 338), (66, 438)]:
            stream.write(live.touch(live.DOWN, x, y))
            time.sleep(.07)
            stream.write(live.touch(live.UP, x, y))
            time.sleep(3 if y == 338 else 1)
        refs = {}
        for step in STEPS:
            name, _, _, area = step
            raw = sample(folder, stream, step, None)
            (folder / ("check-" + name + ".png")).write_bytes(panel.png(raw))
            refs[name] = target(raw, area)
        if refs["FM"] == refs["AM"] or refs["Forest"] == refs["Emerald"]:
            raise RuntimeError("missing distinct radio or finish references")
        for i in range(rounds):
            for step in STEPS:
                time.sleep(.45)
                result = sample(folder, stream, step, refs[step[0]])
                report["samples"].append(dict(round=i+1, **result))
    report["complete"] = True


def summaries(report):
    result = {}
    for name, *_ in STEPS:
        taps = [t for t in report["samples"] if t["target"] == name]
        down = [t["downMs"] for t in taps if t["downMs"] is not None]
        if taps:
            result[name] = dict(observedDown=len(down), downMs=median(down) if down else None,
                                afterReleaseMs=median(t["afterReleaseMs"] for t in taps),
                                totalMs=median(t["totalMs"] for t in taps))
    return result


def measure(folder, process):
    report = dict(complete=False, samples=[])
    try:
        deadline = time.monotonic() + 190
        while time.monotonic() < deadline:
            if process.poll() is not None or (folder / "closed").exists():
                raise RuntimeError("guest stopped during startup")
            log = folder / "telemetry.jsonl"
            if log.exists() and '"ready": true' in log.read_text(encoding="ascii"):
                break
            time.sleep(.25)
        else:
            raise RuntimeError("no G45 preview")
        time.sleep(8)
        exercise(folder, report, 5)
    except (OSError, RuntimeError) as exc:
        report["error"] = str(exc)
    finally:
        (folder / "stop").touch()
        report["medians"] = summaries(report)
        with (folder / "interaction.json").open("x", encoding="ascii") as out:
            json.dump(report, out, indent=2)
    return report
