"""Summarize a complete E543 serial log, including restarts hidden by a working last frame."""
import argparse
from bisect import bisect_left
from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path
import re
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


PREVIEW = "send completed navi widget image to Launcher"
GPS_UPDATE = "@@GIS@@setGPSData"
TICK = "BroadcastReceiver action: android.intent.action.TIME_TICK"
MINUTE = "PowerOffService " + TICK
START = re.compile(r"System server process (\d{1,8}) has been created")
EXIT = re.compile(r"system server \((\d{1,8})\) has terminated")
CLOCK = re.compile(r"Send time to CLOCK : (\d{4})\.(\d\d?)\.(\d\d?)\((\d\d?):(\d\d?):(\d\d?)\)"
                   r"(?: +AM_PM : ([12])\b)?")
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
            year, month, day, hour, minute, second = map(int, match.groups()[:6])
            # The factory 12-hour clock encodes AM as 1 and PM as 2.
            if match[7] and 1 <= hour <= 12:
                hour = hour % 12 + (12 if match[7] == "2" else 0)
            local = datetime(year, month, day, hour, minute, second, tzinfo=tz)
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
    # debuggerd gives a module-relative PC. Keep it separate from the later
    # Java stack samples and never borrow frames from another crash.
    head = log[pos+len(CRASH):min(end, pos+8192)].partition(">>> ")[0]
    native = re.search(r"#00 +pc +([0-9a-f]{8}) +/system/lib/([\w.-]+\.so)\b", head)
    if native:
        detail["nativeFrame"] = {"library": native[2], "offset": native[1]}
    if header:
        detail.update(pid=int(header[1]), tid=int(header[2]))
        thread = re.compile(r"sysTid=" + header[2] + r"\b[^\n]{0,180}\n[^\n]{0,180}\n"
                            r" +dalvikvm +at ([\w.$]+)\((?:[\w$]+\.java:(~?-?\d+)\))?")
        # Keep the first frame for older readers. Count each later sample,
        # including different frames, without extending past a restart.
        frames, locations = Counter(), Counter()
        for m in thread.finditer(log, pos, end):
            frames[m[1]] += 1
            if m[2]:
                locations[f"{m[1]}:{m[2]}"] += 1
        if frames:
            detail["laterThreadFrame"] = next(iter(frames))
            detail["laterThreadFrameCounts"] = dict(frames)
        if locations:
            detail["laterThreadLocations"] = dict(locations)
    return detail


def hscan_exceptions(log):
    """Match complete Binder stack fragments, excluding later dead-object noise."""
    # The remote stub and its caller are separate observations. The
    # dispatch stack alone cannot identify the requested operation.
    remote = re.compile(r"Uncaught remote exception![^\n]{0,110}\n"
                        r"java\.lang\.ArrayIndexOutOfBoundsException\s+at "
                        r"[\w.]+\.ITM_HSCANService\$Stub\.onTransact\(ITM_HSCANService\.java:\d+\)")
    proxy = re.compile(r"java\.lang\.NullPointerException"
                       r"(?:\s+System\.err\s+at android\.os\.Parcel\.readException\(Parcel\.java:\d+\)){1,2}"
                       r"\s+System\.err\s+at [\w.]+\.ITM_HSCANService\$Stub\$Proxy\.setLastGpsData\(")
    return sorted([(m.start(), "onTransactBounds") for m in remote.finditer(log)] +
                  [(m.start(), "setLastGpsDataNull") for m in proxy.finditer(log)])


def minute_events(log):
    """Recover split tags only with a matching receiver PID from an intact message."""
    known = set(re.findall(re.escape(MINUTE) + r" +PID : (\d+)", log))
    events = []
    for match in re.finditer(re.escape(TICK) + r"(?: +PID : (\d+))?", log):
        prefix = log[max(0, match.start()-128):match.start()]
        if prefix.endswith("PowerOffService ") or (
                match[1] in known and "PowerOffService " in prefix):
            events.append(match.start())
    return events


def summarize(log):
    """Report serial observations in order. Times bracket events, not instruction execution."""
    info, positions, seconds = clock_samples(log)
    info["firstClockMessageSecond"] = seconds[0] if seconds else None

    def bounds(pos):
        index = bisect_left(positions, pos)
        return [seconds[index-1] if index else None, seconds[index] if index < len(seconds) else None]

    def activity(offsets, first, end):
        times = [bounds(pos) for pos in offsets if first <= pos < end]
        # Minimum gap witnessed by the two *inner* clock samples.
        gaps = [b[0] - a[1] for a, b in zip(times, times[1:]) if None not in (a[1], b[0])]
        return {"count": len(times), "first": times[0] if times else None,
                "last": times[-1] if times else None, "longestGapAtLeast": max([0, *gaps]) if gaps else None}

    starts = list(START.finditer(log))
    start_positions = [m.start() for m in starts]
    events = hscan_exceptions(log)
    previews = [m.start() for m in re.finditer(PREVIEW, log)]
    minutes = minute_events(log)
    periods = []
    for i, start in enumerate(starts):
        first = start.start()
        end = starts[i+1].start() if i+1 < len(starts) else len(log)
        periods.append({
            "pid": int(start[1]), "started": bounds(first),
            "previews": activity(previews, first, end), "minutes": activity(minutes, first, end),
            "gpsUpdateMessages": log.count(GPS_UPDATE, first, end),
            "coldReplies": log.count("LAB_COLD_REPLY", first, end),
            "supplyOn": log.count("LAB_DESKTOP_ON", first, end),
            "lastPowerReplies": log.count("LAB_DESKTOP_REPLY", first, end),
            "volumeReplies": log.count("LAB_VOLUME_REPLY", first, end),
            "alarmOpens": log.count("LAB_ALARM_OPEN", first, end),
        })
    failures = []
    for crash in re.finditer(CRASH, log):
        pos = crash.start()
        period = bisect_left(start_positions, pos)
        end = start_positions[period] if period < len(starts) else len(log)
        fault = {"at": bounds(pos), **crash_detail(log, pos, end),
                 "previewsBefore": bisect_left(previews, pos),
                 "minutesBefore": bisect_left(minutes, pos)}
        # Only compare complete clock windows inside the same server.
        # This counts observed messages, not successful GPS transactions.
        last, following = fault["at"]
        if (period and last is not None and last >= 60
                and following is not None and following - last <= 2):
            first = bisect_left(seconds, last - 60)
            window = seconds[first:bisect_left(positions, pos)]
            if (window and window[0] == last - 60 and positions[first] >= start_positions[period-1]
                    and all(b-a <= 2 for a, b in zip(window, window[1:]))):
                begin = positions[first]
                fault["precedingMinute"] = {
                    "previews": log.count(PREVIEW, begin, pos),
                    "gpsUpdateMessages": log.count(GPS_UPDATE, begin, pos),
                    "hscanExceptions": sum(begin <= offset < pos for offset, _ in events),
                }
        failures.append(fault)
    entries = log.count("Entered the Android system server!")
    exits = [{"pid": int(m[1]), "at": bounds(m.start())} for m in EXIT.finditer(log)]
    return {
        "clock": info, "servers": periods, "serverEntries": entries, "serverExits": exits,
        "dalvikModes": sorted(set(re.findall(r"LAB_DALVIK_MODE=(int:\w+)\b", log))),
        "jitThreshold20Property": "LAB_JIT_THRESHOLD_20" in log,
        "systemServerJitStarts": log.count("JIT started for system_server"),
        "hscanExceptions": [{"at": bounds(pos), "kind": kind,
                             "serverPeriod": bisect_left(start_positions, pos)}
                            for pos, kind in events],
        "serverRestarted": max(len(starts), entries) > 1, "serverCrashes": failures,
        "navigationStarts": log.count("Start proc com.mnsoft.navi "),
        "previews": len(previews), "minutes": len(minutes),
        "splitMinuteTags": len(minutes) - log.count(MINUTE),
        "volumeExceptions": re.findall(r"IMicomAudioService\$Stub\$Proxy\.getCarPlay(\w+)Volume\(", log),
        "javaFailures": [{"thread": m[1], "at": bounds(m.start())} for m in
                         re.finditer(r"FATAL EXCEPTION(?: IN SYSTEM PROCESS)?: ([\w.$ -]{1,80})", log)],
        "hscanConnectionErrors": log.count("TM_HSCANPacketRunner.setupConnection("),
        # UART writes can split the tag from the message. The main socket
        # has a different suffix, even when both daemons log at once.
        "secondarySocket": bool(re.search(r"\bSubMicomD socket create: \d+|"
                                          r"\bsocket create: \d+ +submicom +writing to submicom\b", log)),
        "spiConnected": "LAB_SPI_CONNECTED" in log,
        "spiRead": "LAB_SPI_READ" in log,
        "spiWriteFailures": log.count("writing to submicom failed"),
        "radioService": "SXM65H service is now ready" in log,
        "radioRetries": log.count("[MESSAGE_SXM65H_RECONNECTION] fail to connect retry!"),
    }


def runtime_observed(history, requested):
    """Read-back checks for diagnostic boots. A property alone cannot prove compilation."""
    if requested == "interpreter":
        return (history["dalvikModes"] == ["int:fast"] and not history["jitThreshold20Property"]
                and history["systemServerJitStarts"] == 0)
    if requested == "jit20":
        return (history["jitThreshold20Property"] and history["systemServerJitStarts"] > 0
                and history["dalvikModes"] in ([], ["int:jit"]))
    return requested == "factory"


def home_warnings(history, budget, expired, input_bytes):
    """Check unattended Home continuity, with or without a simulated drive."""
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
    if history.get("hscanExceptions"):
        warnings.append("HSCAN Binder exception recorded")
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
    parser.add_argument("--binder", action="store_true", help="also replay the matching private .binder.gz trace")
    parser.add_argument("logs", type=Path, nargs="+", help="private guest serial logs")
    args = parser.parse_args()
    reports = []
    for path in args.logs:
        raw = path.read_bytes()
        history = summarize(serial_text(raw))
        if args.binder:
            import sys
            sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
            from gen4lab.vm import binder
            trace = binder.read(path.with_suffix(".binder.gz"), raw, history)
            history.update(binder=trace, binderWarnings=binder.warnings(trace, history))
        reports.append(dict(log=path.name, **history))
    print(json.dumps(reports, indent=2))
