"""Parked tap-to-pixel checks in a fresh Birch session. No driver profile."""
import gzip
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
    ("Walnut", 754, 32, SCENE),
    ("Forest", 673, 32, SCENE),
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


# Compare keys with settled touch destinations. No artificial press/hold
# is sent for a detent. Retain the release timings as a separate series.
KEY_STEPS = ((live.MAP, "Map"), (live.RADIO, "Radio"), (live.BACK, "Map"),
             (live.MENUS, "Menu"), (live.MEDIA, "Media"), (live.HOME, "Home"))


def key_sample(folder, stream, code, name, ref):
    area = next(box for key, _, _, box in STEPS if key == name)
    before = snapshot(folder)
    if not before or target(before, area) == ref:
        raise RuntimeError("invalid panel start for " + name)
    start = time.perf_counter()
    stream.write(live.button(code))
    while time.perf_counter() - start < 3:
        raw = snapshot(folder)
        if raw and target(raw, area) == ref:
            return dict(button={**live.BUTTONS, **live.FRONT}[code], target=name,
                        elapsedMs=round((time.perf_counter()-start)*1000, 1))
        time.sleep(.004)
    raise RuntimeError("unconfirmed panel destination " + name)


def opening_frame(raw, reference):
    # Validate all pixels except the changing clock. No action is ever
    # queued on a system prompt, blank frame or partially drawn view.
    return (len(raw) == len(reference) == panel.SIZE and raw[:244*1600] == reference[:244*1600]
            and raw[280*1600:] == reference[280*1600:] and len(set(reference[395*1600:])) > 16)


def select_menu(folder, raw):
    # One detent counterclockwise from Home selects the last column.
    with (folder / "touch").open("ab", buffering=0) as stream:
        start = time.perf_counter()
        stream.write(live.button(live.TUNE_DOWN))
        while time.perf_counter() - start < 2:
            screen = snapshot(folder)
            if screen and screen[:244*1600] == raw[:244*1600]:
                strip = response.region(screen, (688, 395, 778, 399))
                if strip == b"\xb8\xff" * 360:
                    return round((time.perf_counter()-start)*1000, 1)
            time.sleep(.004)
    raise RuntimeError("no opening selection highlight")


def exercise(folder, report, rounds):
    opening = snapshot(folder)
    if not opening:
        raise RuntimeError("missing opening page")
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
        if refs["FM"] == refs["AM"] or refs["Forest"] == refs["Walnut"]:
            raise RuntimeError("missing distinct radio or finish references")
        if target(opening, BODY) != refs["Menu"]:
            raise RuntimeError("opening page did not match the Menu selected during startup")
        report["openingMenuConfirmed"] = True
        for i in range(rounds):
            for step in STEPS:
                time.sleep(.45)
                result = sample(folder, stream, step, refs[step[0]])
                report["samples"].append(dict(round=i+1, **result))
        report["keys"] = []
        for i in range(rounds):
            for code, name in KEY_STEPS:
                time.sleep(.25)
                result = key_sample(folder, stream, code, name, refs[name])
                report["keys"].append(dict(round=i+1, **result))
        report["keyMedianMs"] = median(row["elapsedMs"] for row in report["keys"])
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


def measure(folder, process, welcome=None):
    report = dict(complete=False, samples=[])
    try:
        deadline = time.monotonic() + 190
        while time.monotonic() < deadline:
            if process.poll() is not None or (folder / "closed").exists():
                raise RuntimeError("guest stopped during startup")
            if "openingKeyMs" not in report:
                frame = snapshot(folder)
                if not frame:
                    time.sleep(.02)
                    continue
                if welcome is None:
                    raise RuntimeError("opening frame unavailable")
                with gzip.open(welcome) as image:
                    if not opening_frame(frame, image.read(panel.SIZE + 1)):
                        raise RuntimeError("opening frame unavailable")
                report["openingKeyMs"] = select_menu(folder, frame)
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
