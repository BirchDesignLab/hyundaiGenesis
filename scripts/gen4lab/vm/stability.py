"""Summarize a complete E543 serial log, including restarts hidden by a working last frame."""
import argparse
from bisect import bisect_left
from datetime import datetime, timezone
import json
from pathlib import Path
import re
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


PREVIEW = "send completed navi widget image to Launcher"
MINUTE = "PowerOffService BroadcastReceiver action: android.intent.action.TIME_TICK"
START = re.compile(r"System server process (\d{1,8}) has been created")
EXIT = re.compile(r"system server \((\d{1,8})\) has terminated")
CLOCK = re.compile(r"Send time to CLOCK : (\d{4})\.(\d\d?)\.(\d\d?)\((\d\d?):(\d\d?):(\d\d?)\)")
CRASH = ">>> system_server <<<"


def serial_text(raw):
    # Android log tags and messages are separated by NULs in the board UART.
    return re.sub(rb"[^ -~\n]", b" ", raw).decode("ascii")


def clock_samples(log):
    """Index the factory clock messages by log position. Never use the PC time zone."""
    boot = re.search(r"setting system clock to (\d{4}-\d\d-\d\d \d\d:\d\d:\d\d) UTC", log)
    # The startup shell can stop polling before G45 selects a different zone.
    zones = set(re.findall(r"\b(?:TimeZone=|timezoneID = )([A-Za-z0-9_/+-]+)", log))
    zone = next(iter(zones)) if len(zones) == 1 else None
    info = {"bootUtc": boot[1] if boot else None, "zone": zone, "lastSecond": None}
    if not boot or not zone:
        return info, [], []
    try:
        start = datetime.fromisoformat(boot[1]).replace(tzinfo=timezone.utc)
        tz = ZoneInfo(zone)
    except (ValueError, ZoneInfoNotFoundError):
        return info, [], []
    positions, seconds = [], []
    for match in CLOCK.finditer(log):
        try:
            local = datetime(*map(int, match.groups()), tzinfo=tz)
        except ValueError:
            continue
        elapsed = int((local - start).total_seconds())
        # A zone change, clock adjustment or ambiguous DST boundary can make
        # wall time unsuitable for measuring uptime. Preserve the counts.
        if (local.utcoffset() != local.replace(fold=1).utcoffset() or elapsed < 0
                or elapsed > 7300 or (not seconds and elapsed > 180)
                or (seconds and not 0 <= elapsed - seconds[-1] <= 300)):
            return info, [], []
        positions.append(match.start())
        seconds.append(elapsed)
    if seconds:
        info["lastSecond"] = seconds[-1]
    return info, positions, seconds


def crash_detail(log, pos, end):
    """Correlate debuggerd's TID with Dalvik's later thread dump in this server only."""
    header = re.search(r"pid: (\d+), tid: (\d+) +$", log[max(0, pos-80):pos])
    signal = re.search(r"signal \d+ \((SIG[A-Z]+)\)", log[pos:min(end, pos+220)])
    detail = {"signal": signal[1] if signal else None}
    if header:
        detail.update(pid=int(header[1]), tid=int(header[2]))
        thread = re.compile(r"sysTid=" + header[2] + r"\b[^\n]{0,180}\n[^\n]{0,180}\n"
                            r" +dalvikvm +at ([\w.$]+)\(").search(log, pos, end)
        if thread:
            detail["laterThreadFrame"] = thread[1]
    return detail


def summarize(log):
    """Report serial observations in order. Times bracket events, not instruction execution."""
    info, positions, seconds = clock_samples(log)

    def bounds(pos):
        index = bisect_left(positions, pos)
        return [seconds[index-1] if index else None, seconds[index] if index < len(seconds) else None]

    def activity(marker, first, end):
        offsets = [m.start() for m in re.compile(re.escape(marker)).finditer(log, first, end)]
        times = [bounds(pos) for pos in offsets]
        # Minimum gap witnessed by the two *inner* clock samples.
        gaps = [b[0] - a[1] for a, b in zip(times, times[1:]) if None not in (a[1], b[0])]
        return {"count": len(times), "first": times[0] if times else None,
                "last": times[-1] if times else None, "longestGapAtLeast": max([0, *gaps]) if gaps else None}

    starts = list(START.finditer(log))
    periods = []
    for i, start in enumerate(starts):
        first = start.start()
        end = starts[i+1].start() if i+1 < len(starts) else len(log)
        periods.append({
            "pid": int(start[1]), "started": bounds(first),
            "previews": activity(PREVIEW, first, end), "minutes": activity(MINUTE, first, end),
            "coldReplies": log.count("LAB_COLD_REPLY", first, end),
            "supplyOn": log.count("LAB_DESKTOP_ON", first, end),
            "lastPowerReplies": log.count("LAB_DESKTOP_REPLY", first, end),
            "volumeReplies": log.count("LAB_VOLUME_REPLY", first, end),
            "alarmOpens": log.count("LAB_ALARM_OPEN", first, end),
        })
    failures = []
    for crash in re.finditer(CRASH, log):
        pos = crash.start()
        end = next((s.start() for s in starts if s.start() > pos), len(log))
        failures.append({"at": bounds(pos), **crash_detail(log, pos, end),
                         "previewsBefore": log.count(PREVIEW, 0, pos),
                         "minutesBefore": log.count(MINUTE, 0, pos)})
    entries = log.count("Entered the Android system server!")
    exits = [{"pid": int(m[1]), "at": bounds(m.start())} for m in EXIT.finditer(log)]
    return {
        "clock": info, "servers": periods, "serverEntries": entries, "serverExits": exits,
        "serverRestarted": max(len(starts), entries) > 1, "serverCrashes": failures,
        "navigationStarts": log.count("Start proc com.mnsoft.navi "),
        "previews": log.count(PREVIEW), "minutes": log.count(MINUTE),
        "volumeExceptions": re.findall(r"IMicomAudioService\$Stub\$Proxy\.getCarPlay(\w+)Volume\(", log),
        "javaFailures": [{"thread": m[1], "at": bounds(m.start())} for m in
                         re.finditer(r"FATAL EXCEPTION(?: IN SYSTEM PROCESS)?: ([\w.$ -]{1,80})", log)],
        "hscanConnectionErrors": log.count("TM_HSCANPacketRunner.setupConnection("),
        "radioRetries": log.count("[MESSAGE_SXM65H_RECONNECTION] fail to connect retry!"),
    }


def home_warnings(history, budget, expired, input_bytes):
    """Conservative evidence checks for the stationary, untouched Home test only."""
    warnings = []
    if input_bytes:
        warnings.append("panel input recorded")
    if not expired:
        warnings.append("ended before the time limit")
    if len(history["servers"]) != 1 or history["navigationStarts"] != 1:
        warnings.append("expected one system server and one navigation start")
    if history["serverCrashes"] or history["serverRestarted"] or history["serverExits"]:
        warnings.append("system server interrupted")
    if history["javaFailures"] or history["volumeExceptions"]:
        warnings.append("application exception recorded")
    if (history["clock"]["lastSecond"] or 0) < budget - 15:
        warnings.append("guest clock missing near the end")
    if history["servers"]:
        last = history["servers"][-1]
        for key in ("coldReplies", "supplyOn", "lastPowerReplies", "alarmOpens"):
            if not last[key]:
                warnings.append(f"missing {key}")
        if last["volumeReplies"] < 4:
            warnings.append("missing volume replies")
        for key, limit in (("previews", 30), ("minutes", 90)):
            if key == "minutes" and budget < 150:
                continue
            activity = last[key]
            stamp = activity["last"]
            if not stamp or stamp[0] is None or stamp[0] < budget - limit:
                warnings.append(f"no recent {key}")
            if (activity["longestGapAtLeast"] or 0) > limit:
                warnings.append(f"gap over {limit}s in logged {key}")
    return warnings


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("logs", type=Path, nargs="+", help="private guest serial logs")
    args = parser.parse_args()
    print(json.dumps([dict(log=p.name, **summarize(serial_text(p.read_bytes()))) for p in args.logs], indent=2))
