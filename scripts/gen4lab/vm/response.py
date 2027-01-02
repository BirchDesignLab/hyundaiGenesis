"""Time Home and its menu against previously inspected panel frames."""
import json
from pathlib import Path
from statistics import median
import time

from . import live, panel


# Match the entire Home shortcut strip or the two rows of app icons, excluding
# the advancing clock, moving map and the grid's fading scroll bar.
HOME = (408, 355, 784, 465)
GRID = (60, 138, 748, 438)
# Birch's persistent dock is present in both views. Include the selection,
# exclude the variable clock and audio, and verify all six menu actions.
BIRCH_HOME = (8, 396, 792, 477)
BIRCH_GRID = (30, 78, 770, 382)


def region(pixels, box):
    if len(pixels) != panel.SIZE:
        raise ValueError("expected one 800 x 480 RGB565 panel capture")
    x, y, right, bottom = box
    return b"".join(pixels[2*(row*panel.WIDTH+x):2*(row*panel.WIDTH+right)] for row in range(y, bottom))


def references(paths, runs, birch=False):
    frames = []
    for path in paths:
        path = Path(path).resolve()
        if (path.suffix != ".rgb565" or runs.resolve() not in path.parents
                or not path.is_file() or path.stat().st_size != panel.SIZE):
            raise ValueError("use saved .rgb565 frames from the private runs folder")
        frames.append(path.read_bytes())
    home, grid = frames
    result = []
    for target, other, box in ((home, grid, BIRCH_HOME if birch else HOME),
                               (grid, home, BIRCH_GRID if birch else GRID)):
        ref = region(target, box)
        if len(set(ref)) < 16 or ref == region(other, box):
            raise ValueError("need distinct, fully drawn Home and menu captures")
        result.append(ref)
    return result


def measure(folder, process, refs, birch=False):
    """Windows-side monotonic time from down through the first exact match."""
    home_box, grid_box = (BIRCH_HOME, BIRCH_GRID) if birch else (HOME, GRID)
    open_at, return_at = ((733, 438), (66, 438)) if birch else ((465, 409), (34, 30))

    def await_frame(box, ref, timeout):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if process.poll() is not None or (folder / "closed").exists():
                raise RuntimeError("guest stopped before panel match")
            try:
                pixels = (folder / "screen.rgb565").read_bytes()
                if len(pixels) == panel.SIZE and region(pixels, box) == ref:
                    return time.perf_counter(), pixels
            except (PermissionError, FileNotFoundError):
                pass
            time.sleep(0.010)
        raise RuntimeError("timed out waiting for " + ("Home" if box == home_box else "menu"))

    home, grid = refs
    rows = []
    report = dict(samples=rows, complete=False, endpoint="Birch Menu" if birch else "Factory All Menus")
    try:
        # Home can bind its buttons long before navigation is ready.
        deadline = time.monotonic() + 190
        while time.monotonic() < deadline:
            if process.poll() is not None:
                raise RuntimeError("guest stopped during startup")
            log = folder / "telemetry.jsonl"
            if log.exists() and '"ready": true' in log.read_text(encoding="ascii"):
                break
            time.sleep(0.25)
        else:
            raise RuntimeError("no G45 preview")
        time.sleep(10)
        await_frame(home_box, home, 10)
        with (folder / "touch").open("ab", buffering=0) as stream:
            for n in range(11):
                for name, x, y, box, ref in (("menus", *open_at, grid_box, grid),
                                             ("home", *return_at, home_box, home)):
                    time.sleep(0.75)
                    source, expected = (home_box, home) if name == "menus" else (grid_box, grid)
                    await_frame(source, expected, 2)
                    start = time.perf_counter()
                    stream.write(live.touch(live.DOWN, x, y))
                    time.sleep(0.070)
                    stream.write(live.touch(live.UP, x, y))
                    match, pixels = await_frame(box, ref, 8)
                    rows.append(dict(round=n, target=name, milliseconds=round(1000*(match-start), 1)))
                    if n == 0:
                        (folder / f"matched-{name}.rgb565").write_bytes(pixels)
        report["warmMedianMs"] = {
            name: median(row["milliseconds"] for row in rows if row["round"] and row["target"] == name)
            for name in ("menus", "home")}
        report["complete"] = True
    except (OSError, RuntimeError) as exc:
        report["error"] = str(exc)
    finally:
        (folder / "stop").touch()
        with (folder / "response.json").open("x", encoding="ascii") as out:
            json.dump(report, out, indent=2)
    return report
