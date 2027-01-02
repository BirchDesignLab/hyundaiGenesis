"""Write an offline drive review beside the private session's original captures."""
from datetime import datetime
import json
from pathlib import Path
import re


def data(folder, report):
    history = report["observed"]["stability"]
    drive = history["drive"]
    track, captures = [], []
    last = None
    repeats = skips = 0
    with (folder / "telemetry.jsonl").open(encoding="ascii") as stream:
        for line in stream:
            row = json.loads(line)
            stamp = datetime.fromisoformat(row["utc"])
            if last is not None:
                step = (stamp - last).total_seconds()
                repeats += step <= 0
                skips += step > 1
            last = stamp
            for name in row.get("captures", []):
                if not re.fullmatch(r"[a-z0-9]{1,16}", name):
                    raise ValueError("invalid tour frame label")
                if (folder / f"drive-{name}.png").is_file():
                    captures.append([len(track), name])
            track.append([row[k] for k in ("elapsed", "latitude", "longitude", "mph", "course",
                                          "phase", "gear", "lights", "simSecond")])
    if not captures:
        raise ValueError("no tour captures")
    return dict(track=track, captures=captures, laps=drive["tourLaps"], input=report["input"],
                runtime=report["dalvikRequested"], checkpoints=drive["checkpointsInOrder"],
                expected=drive["checkpointsExpected"], clocks=repeats+skips, previews=history["previews"],
                servers=history["serverEntries"], faults=len(history["serverCrashes"]),
                exceptions=len(history["hscanExceptions"]), fm=drive["fmBeforeDrive"],
                checks=drive["radioTileChecks"], changes=drive["radioTileChanges"],
                status=report["status"], warnings=report["homeWarnings"]+report.get("binderWarnings", []))


def write(folder):
    report = json.loads((folder / "report.json").read_text(encoding="utf-8"))
    payload = json.dumps(data(folder, report), allow_nan=False, separators=(",", ":")).replace("<", r"\u003c")
    page = Path(__file__).with_name("replay.html").read_text(encoding="utf-8")
    out = folder / "tour.html"
    with out.open("x", encoding="utf-8") as stream:
        stream.write(page.replace("{{tour}}", payload))
    return out
