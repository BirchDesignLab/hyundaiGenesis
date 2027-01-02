#!/usr/bin/env python3
"""Boot E543 Android on a disposable QEMU board. Requires the local Ubuntu lab."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gen4lab import compatibility, resources, roads
from gen4lab.snapshot import Download
from gen4lab.vm import binder, board, drive, host, live, media, panel, preferences, stability, startup, tour, vehicle


def home_bound(log):
    if "Launcher finishBindingItems" in log:
        return True
    # Another thread can log between the tag and message on the UART.
    # Recover only with an earlier Launcher start and a nearby Launcher tag.
    start = log.find("Launcher startBinding")
    if start < 0:
        return False
    start += len("Launcher startBinding")
    return any("Launcher " in log[max(start, m.start()-128):m.start()]
               for m in re.compile(r"\bfinishBindingItems\b").finditer(log, start))


def birch_startup_message(log, message):
    """Recognize a split startup line only inside Birch's own lifecycle."""
    if "Birch " + message in log:
        return True
    # Like factory Home, the tag and message can be split by another UART
    # writer. Require the exact message, a nearby tag, and ordered evidence
    # from this same launch. Never infer attachment from a preview alone.
    for match in re.finditer(r"\b" + re.escape(message) + r"\b", log):
        start = match.start()
        tag = log.rfind("Birch ", max(0, start - 128), start)
        if (tag >= 0 and "Birch Driver loaded " in log[max(0, tag - 32768):tag]
                and "Birch Home resumed" in log[match.end():match.end() + 32768]):
            return True
    return False


def arrival(log, demo=False):
    """Guest monotonic startup stamps. Missing or split evidence remains unknown."""
    points = {}
    for key, ms in re.findall(r"Birch Startup (create|listening|drawn|focused) (\d{1,8})\b", log):
        points.setdefault(key, int(ms))
    stereo = re.search(r"Birch Stereo link 0 recover [01] at (\d{1,8})\b", log)
    permission = re.search(r"Birch Bluetooth permission ([01])\b", log)
    snapshot = re.search(r"Birch Stereo snapshot connected at (\d{1,8})\b", log)
    return {"guestMs": points, "firstStereoEventMs": int(stereo[1]) if stereo and not demo else None,
            "stereoSnapshotMs": int(snapshot[1]) if snapshot and not demo else None,
            "bluetoothPermission": permission[1] == "1" if permission else None,
            "earlyScreen": "LAB_WELCOME" in log, "openingChoices": log.count("LAB_OPENING_PAGE"),
            "earlyClock": "LAB_CLOCK_VISIBLE" in log, "clockTicks": log.count("LAB_CLOCK_TICK"),
            "noticeStyles": sorted(set(re.findall(r"Birch notice style ([12])\b", log))),
            "panelKeys": log.count("LAB_BIRCH_PRESS"),
            "keyFailure": "Birch Key listener unavailable" in log or "LAB_PANEL_UNAVAILABLE" in log}


def observations(raw, trip=None, personal_home=False, demo=False):
    """Record positive observations only. Serial logging can interleave or drop messages."""
    log = stability.serial_text(raw)
    history = stability.summarize(log)
    if trip:
        history["drive"] = trip.report(log)
    probe = re.search(r"LAB_MEDIA_READ(.*?)LAB_MEDIA_END", log, re.DOTALL)
    volumes = ("Telephony", "TTS", "Navi", "Ring")
    failures = list(re.finditer(r"IMicomAudioService\$Stub\$Proxy\.getCarPlay(\w+)Volume\(", log))
    after_failure = log[failures[-1].end():] if failures else ""
    # A volume or lamp update can put two priorities and two NUL-separated
    # tags on the UART before either message. Accept the extra tag only
    # with that framing. A sensor change alone is no evidence of a redraw.
    draws = re.findall(rb"(?:\bBirch[ \x00]|\x04[\x02-\x07]Birch\x00[\w.]{1,40}\x00)"
                       rb"Light drawn (day|night)\b", raw)
    return {
        "zygote": "Zygote Accepting command socket connections" in log,
        "screen": "LabDisplay 800x480 RGB565" in log,
        "touchReady": "LAB_TOUCH_READY" in log,
        "touchRecognized": "name=sec_touchscreen, sources=00001002" in log,
        "panelReply": "LAB_PANEL_REPLY" in log,
        "radio": {
            "frontReady": "LAB_FRONT_READY" in log,
            "wheelReady": "LAB_WHEEL_READY" in log,
            "wheelPresses": log.count("LAB_WHEEL_PRESS"),
            "buttonPresses": log.count("LAB_FRONT_PRESS"),
            "statusRequests": log.count("REQ_RADIOSTATUS(0x49)"),
            "fmReplies": log.count("LAB_RADIO_FM"),
            "amReplies": log.count("LAB_RADIO_AM"),
            "auxReplies": log.count("LAB_AUX_STATUS"),
            # A controller reply or a cached update while off is insufficient.
            "widgetUpdatesWhileOn": {
                mode: log.count(f"{source}.widgetupdate / AV off : false / curMode : {mode}/")
                for source, mode in (("radio", "FM1"), ("radio", "AM"), ("aux", "AUX"))
            },
        },
        "nightRequested": "changeDayNight(bNight:1" in log,
        "stability": history,
        "systemServerCrash": bool(history["serverCrashes"]),
        "softwareGL": "Android PixelFlinger" in log,
        "mesaLoaded": "LabEGL offscreen driver ready" in log,
        "mesaContext": "LabEGL Mesa context ready" in log,
        "pbufferRequested": "LabEGL pbuffer 800x480" in log,
        "windowRequested": "LabEGL window requested" in log,
        "windowReady": "LabEGL Android window ready" in log,
        "framePosted": "LabEGL posted first frame" in log,
        "missingGLCalls": log.count("called unimplemented OpenGL ES API"),
        "nativeInitFinished": "doFirstInit() completed" in log,
        "nativeInitFailure": "Navi Boot Failure Reason" in log,
        "graphicsTransportError": "LabEGL transport failed" in log or "LabEGL port unavailable" in log,
        "dipoReady": "Dipo service is now ready" in log,
        "powerResumed": "LAB_RESUMED" in log,
        "modeManagerReady": "ModeManagerService System Ready" in log,
        "micomThreadStarted": "Packet Runner Thread started" in log,
        "micomSocket": bool(re.search(r"MicomD socket create: \d+ \(type:RW\)", log)),
        "ttyConnected": "LAB_TTY_CONNECTED" in log,
        "ttyGreeting": "LAB_TTY_HELLO" in log,
        "bootModeRequests": log.count("FUNC : CPU_BOOT_MODE("),
        "bootModeRequested": "FUNC : CPU_BOOT_MODE(" in log,
        "bootModeReplied": "LAB_COLD_REPLY" in log,
        "bootModeReceived": "FUNC : MICOM_BOOT_MODE(" in log,
        "bootModeTimeout": "BOOT MODE REQUEST NOT RESPONDED" in log,
        "desktopReplied": "LAB_DESKTOP_REPLY" in log,
        "desktopPowered": "LAB_DESKTOP_ON" in log,
        "supplyReceived": "FUNC : MICOM_ACC_ON(" in log,
        "lastPowerReceived": "FUNC : MICOM_LAST_PWR_ON(" in log,
        "volumeReplies": log.count("LAB_VOLUME_REPLY"),
        "volumeLevelsReceived": [name for name in volumes if f"CarPlay{name}Volume = 10" in log],
        "volumeExceptions": [failure.group(1) for failure in failures],
        "levelsAfterLastException": [name for name in volumes if f"CarPlay{name}Volume = 10" in after_failure],
        "broadcastTimeouts": log.count("Timeout of broadcast"),
        "serviceTimeouts": log.count("Timeout executing service"),
        "launchTimeouts": log.count("Launch timeout has expired"),
        "idleTimeouts": log.count("Activity idle timeout"),
        "pauseTimeouts": log.count("Activity pause timeout"),
        "appNotResponding": "ANR in " in log,
        "canClientConnected": "LAB_CAN_CLIENT" in log,
        "sdPowerReset": "SDCardMonitor Power Reset" in log,
        "eglConfigCrash": "libEGL.so (eglChooseConfig)" in log,
        "audioVolumeException": bool(failures),
        "phoneStateException": bool(re.search(r"MZ_VLS_SERVICE +java.lang.NullPointerException"
                                              r".{0,256}VLSService\.phoneStateCheck_Start\(", log, re.S)),
        "phoneStartRequested": "Broadcasting: Intent { act=android.intent.action.PHONE_START" in log,
        "phonePublished": "publish: com.android.phone.PhoneInterfaceManager" in log,
        "bluetoothPhoneIdle": "BT PHONE STATE - IDLE" in log,
        "phoneIdle": "BLUELINK PHONE STATE - IDLE" in log,
        "alarmDriverFallback": "Failed to open alarm driver. Falling back to a handler." in log,
        "alarmDevice": "LAB_ALARM_DEVICE" in log,
        "alarmOpened": "LAB_ALARM_OPEN" in log,
        "alarmSet": "LAB_ALARM_SET" in log,
        "alarmFired": "LAB_ALARM_FIRED" in log,
        "minuteTicks": history["minutes"],
        "navigationZoneCodes": [int(code) for code in
                                re.findall(r"Send to System : TimeZoneCode \[ (\d{1,3}) \]", log)],
        "micomInitialized": "Micom initialized" in log,
        "bootCompleted": bool(re.search(r"\bBoot=1\b", log)),
        "bootReady": "LAB_BOOT_READY" in log,
        "bootWaitExpired": "LAB_BOOT_TIMEOUT" in log,
        "pixelReadRequested": "LabEGL read pixels" in log,
        "displayModeException": "ModeManagerState.convertToMicomAVMode(" in log,
        "canClientException": "CanSocketClient.sendCommand(" in log,
        "packageManager": "Service package: found" in log,
        "navigationProcess": bool(history["navigationStarts"]),
        "cardMount": bool(re.search(r"/dev/block/vold/\d+:\d+ /mnt/extsd vfat ro,", log)),
        "shellReadVersion": bool(probe and resources.NAV in probe.group(1)),
        "homeRequested": "LAB_HOME" in log,
        "stayHome": "LAB_STAY_HOME" in log,
        "homeBound": birch_startup_message(log, "Home attached") if personal_home else home_bound(log),
        "birchMapDrawn": "Birch Map drawn 396x395 height 480" in log,
        "birchMapClipped": "Birch Map redraw clipped 396x395" in log,
        "birchMapHandoffs": [
            {"heldMs": int(ms), "buffers": int(count)}
            for ms, count in re.findall(r"LabDisplay Map release (\d+) ms (\d+) buffers\b", log)
        ],
        "birchLightListener": birch_startup_message(log, "Light listener 1"),
        "birchLightDraws": [mode.decode("ascii") for mode in draws],
        "birchStations": re.findall(r"Birch Station (FM|AM) ([1-9]\d{2,3}) active 1\b", log),
        "birchMapReceived": "Birch Preview received 396x395" in log,
        "birchStartup": arrival(log, demo) if personal_home else None,
        "birchUiFailure": "Birch Incomplete artwork" in log or "Birch Unavailable app " in log,
        "birchProfileFailure": bool(re.search(r"Birch Profile (read|write) failed", log)),
        "birchClimateListener": birch_startup_message(log, "Climate listener 1"),
        "birchFinishes": re.findall(r"Birch Finish (Forest|Walnut|Emerald|Copper|Jade|Glacier)\b", log),
        "birchHomeExits": len(re.findall(r"Process com\.android\.launcher \(pid \d+\) has died", log))
                          if personal_home else 0,
        "homePreview": bool(history["previews"]),
        "launcherRequested": "LAB_LAUNCH" in log,
        "launcherRetried": "LAB_REOPEN" in log,
        "activityCreated": "NaviApp onCreate entered." in log,
        "activityResumed": "NaviApp onResume returned" in log,
        "serviceCreated": "NaviService onCreate entered." in log,
        "g45VersionCompared": "SrcComparePath ---> /mnt/extsd/BIN/G45/Navi_Version_New.txt" in log,
        "librariesAdded": [name for name in compatibility.NAV_LIBS
                           if f"Added shared lib /data/data/com.mnsoft.navi/BIN/{name}.so" in log],
        "micomCrash": "FATAL EXCEPTION IN SYSTEM PROCESS: MicomService" in log,
        "navigationCrash": bool(re.search(r"pid: \d+, tid: \d+ +>>> com\.mnsoft\.navi <<<", log)),
        "navigationExited": bool(re.search(r"Process com\.mnsoft\.navi \(pid \d+\) has died", log)),
        "lateProbeFinished": "LAB_LATE" in log,
        "finalProbeFinished": "LAB_FINAL" in log,
        "probeFinished": "LAB_DONE" in log,
    }


def graphics_ready(observed, start):
    if not observed["nativeInitFinished"] or observed["missingGLCalls"]:
        return False
    if start == "home":
        return (observed["stayHome"] and observed["homeBound"] and observed["homePreview"]
                and observed["pixelReadRequested"])
    return observed["windowReady"] and observed["framePosted"]


def read_counts(trace, spans, control):
    """Count I/O requests, including possible read-ahead. Zero is meaningful only with a control."""
    devices = {}
    malformed = False
    with trace.open("rb") as stream:
        for line in stream:
            match = re.search(rb"virtio_blk_handle_read vdev (\S+) req \S+ sector (\d+) nsectors (\d+)", line)
            if not match:
                malformed |= b"virtio_blk_handle_read" in line
                continue
            device, first, length = match.groups()
            sector, sectors = int(first), int(length)
            start, end = sector * 512, (sector + sectors) * 512
            if not sectors or end > media.SIZE:
                return {"overlaps": None}
            stats = devices.setdefault(device, {"intervals": [], "controlReads": 0,
                                                 "overlaps": dict.fromkeys(spans, 0)})
            stats["intervals"].append((sector, sector + sectors))
            if start <= control < end:
                stats["controlReads"] += 1
            for name, (offset, original, _) in spans.items():
                if start < offset + len(original) and end > offset:
                    stats["overlaps"][name] += 1
    # Both disks can read the same sector number. Only the virtual card
    # can service a read past the independently checked system.img size.
    large = [s for s in devices.values()
             if any(end * 512 > compatibility.IMAGE_SIZE for _, end in s["intervals"])]
    matching = [s for s in (large or devices.values()) if s["controlReads"]]
    if malformed or len(devices) != 2 or len(large) > 1 or len(matching) != 1:
        return {"overlaps": None}
    result = matching[0]
    result["devicesReadingControl"] = sum(s["controlReads"] > 0 for s in devices.values())
    result["pastSystemDisk"] = bool(large)
    intervals = result.pop("intervals")
    # Compare order as well as coverage, independent of QEMU pointer values.
    result["requests"] = len(intervals)
    result["requestOrderSha256"] = hashlib.sha256(json.dumps(intervals).encode()).hexdigest()
    covered = end = 0
    for lo, hi in sorted(intervals):
        covered += max(0, hi - max(lo, end))
        end = max(hi, end)
    result.update(distinctSectors=covered, highestSector=end - 1)
    result["coverage"] = {}
    for name, (offset, original, edited) in spans.items():
        mask = bytearray(len(original))
        for first, end_sector in intervals:
            lo = max(0, first * 512 - offset)
            hi = min(len(mask), end_sector * 512 - offset)
            if hi > lo:
                mask[lo:hi] = b"\1" * (hi - lo)
        differences = [i for i, (a, b) in enumerate(zip(original, edited)) if a != b]
        result["coverage"][name] = {
            "fileBytes": len(mask), "bytesRead": sum(mask),
            "editedBytes": len(differences), "editedBytesRead": sum(mask[i] for i in differences),
        }
    return result


def prepare(pack, run):
    archive = pack.read("update/system/update.zip")
    app, props = compatibility.system_files(io.BytesIO(archive))
    compatibility.check_target(props, pack.read("update/update.ini"),
                               pack.read("update/version.ini"), pack.read("update/version.000"))
    compatibility.check_loader(app)
    with zipfile.ZipFile(io.BytesIO(archive)) as z:
        if z.namelist().count("uboot.img") != 1 or z.getinfo("uboot.img").file_size != 3184640:
            raise ValueError("unexpected E543 boot component")
        ramdisk = board.stock_ramdisk(z.read("uboot.img"))
        with (run / "system.img").open("xb") as output:
            output.write(z.read("system.img"))
    return ramdisk


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("update", type=Path, help="complete stock U.S. 8-inch E543 download")
    parser.add_argument("--reference", type=Path, help="earlier byte-identical release .ver")
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--build-card", action="store_true", help="build and verify a new private 32 GB file, then exit")
    action.add_argument("--stock", action="store_true", help="attach the verified virtual card (default: no card)")
    action.add_argument("--recipe", type=Path, help="attach temporary four-skin overlay from an existing experiment")
    action.add_argument("--verify-card", action="store_true", help="only read back the FAT32 image, also works on Windows")
    parser.add_argument("--home-first", action="store_true", help="try Android's Home intent before launching navigation")
    parser.add_argument("--mesa", action="store_true", help="experimental offscreen ES2 device for WSL2")
    parser.add_argument("--live", metavar="SESSION", help="private panel session for gen4_live.py")
    parser.add_argument("--birch", action="store_true", help="use Birch Home on a disposable live board")
    parser.add_argument("--birch-baseline", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--birch-profile", type=preferences.name)
    parser.add_argument("--birch-demo", action="store_true")
    parser.add_argument("--birch-reference", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--start", choices=("home", "map"), default="map", help="initial live display")
    parser.add_argument("--desktop-readback", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--unattended", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--drive", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--tour", type=int, choices=range(1, 5), help=argparse.SUPPRESS)
    parser.add_argument("--dalvik", choices=board.DALVIK, default="factory", help=board.DALVIK_HELP)
    parser.add_argument("--trace-binder", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--seconds", type=int, default=200, help="VM budget, 90 to 600 seconds (7200 live)")
    args = parser.parse_args()
    args.drive = args.drive or bool(args.tour)
    if args.birch and (not args.live or args.start != "home" or args.tour):
        parser.error("--birch requires a live Home session without --tour")
    if (args.birch_profile or args.birch_demo or args.birch_reference or args.birch_baseline) and not args.birch:
        parser.error("Birch options require --birch")
    if args.birch_reference and (args.birch_profile or args.birch_demo):
        parser.error("reference runs always use the stock Birch layout")
    if args.trace_binder and not args.live:
        parser.error("Binder tracing requires a live session")
    if args.dalvik != "factory" and (args.build_card or args.verify_card):
        parser.error("--dalvik requires a VM boot")
    if (args.unattended or args.drive) and (not args.live or args.start != "home"):
        parser.error("the drive and unattended tests require a live Home session")
    if not args.live and args.start == "home":
        parser.error("--start home requires a live viewer")
    if args.desktop_readback and not args.live:
        parser.error("desktop read-back needs the Windows viewer")
    if not args.verify_card and (sys.platform != "linux" or os.geteuid() == 0):
        parser.error("run as an ordinary user inside the Ubuntu lab")
    if args.live is not None and (not args.mesa or args.home_first or not (args.stock or args.recipe)):
        parser.error("live mode requires --mesa and --stock or --recipe, without --home-first")
    maximum = 7200 if args.live is not None else 600
    if not 90 <= args.seconds <= maximum:
        parser.error(f"expected 90 to {maximum} seconds")
    update = args.update.resolve()
    if host.LAB.resolve() != host.LAB or update == host.LAB or update in host.LAB.parents or host.LAB in update.parents:
        parser.error("use a separate stock input and a private lab without links")
    try:
        pack = Download(update, args.reference)
        if pack.read("BIN/G45/Navi_Version_New.txt").decode("ascii").strip() != resources.NAV:
            raise ValueError("expected the matching G45 version file")
        if args.verify_card:
            media.verify(pack)
            return
        os.umask(0o077)
        runs = host.LAB / "runs"
        if args.live is not None:
            folder = live.directory(runs, args.live)
            if not folder.is_dir() or any(folder.iterdir()):
                raise ValueError("start with gen4_live.py and a fresh session")
        if args.build_card:
            media.build(pack)
            return
        with_card = bool(args.stock or args.recipe)
        clock_offset = None
        spans = {}
        trip = None
        if with_card:
            start = time.monotonic()
            if args.live:
                with (folder / "readback").open("x", encoding="ascii") as output:
                    def progress(value):
                        print(value, file=output, flush=True)

                    if args.desktop_readback:
                        clock_offset, verify_seconds = media.receive_readback(
                            pack, sys.stdin.buffer, folder / "stop", progress)
                    else:
                        media.verify(pack, stop=folder / "stop", progress=progress)
                (folder / "verified").touch(exist_ok=False)
            else:
                media.verify(pack)
            if not args.desktop_readback:
                verify_seconds = time.monotonic() - start
            spans = media.ranges(pack, args.recipe)
            if args.drive:
                sample = roads.sample(pack.files, drive.EXAMPLE)
                route = tour.Tour(sample, args.tour) if args.tour else drive.example(sample)
                trip = vehicle.Vehicle(route, args.unattended, clock_offset)
        import resource
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        runs.mkdir(exist_ok=True)
        if runs.resolve() != runs:
            raise ValueError("refusing linked output directory")
        with tempfile.TemporaryDirectory(prefix="guest-", dir=runs) as tmp:
            run = Path(tmp)
            ramdisk = prepare(pack, run)
            if args.recipe:
                media.overlay(run, spans)
            log = run.with_suffix(".log")
            print(f"Private serial log: {log}", flush=True)
            key = args.birch_profile or ("preview" if args.birch_demo else "driver")
            profile = preferences.Profile(host.LAB, None if args.birch_reference else key) if args.birch else None
            timeline = startup.Timeline() if args.birch else None
            expired = host.boot(run, ramdisk, media.CARD if with_card else None, log,
                                args.seconds, bool(args.recipe), args.home_first, args.mesa, args.live, args.start,
                                clock_offset=clock_offset, drive=trip, dalvik=args.dalvik,
                                trace_binder=args.trace_binder,
                                profile=profile, split=args.unattended, demo=args.birch_demo, timeline=timeline,
                                baseline=args.birch_baseline)
        label = "edited" if args.recipe else "stock" if args.stock else "no-card"
        if trip:
            trip.save_images()
        raw = log.read_bytes()
        result = {"input": label, "mesaRequested": args.mesa, "timeLimitReached": expired,
                  "dalvikRequested": args.dalvik,
                  "budgetSeconds": args.seconds,
                  "launcher": "birch" if args.birch else "factory",
                  "observed": observations(raw, trip, args.birch, args.birch_demo)}
        if profile:
            result.update(birchDemo=args.birch_demo, preferenceChanges=profile.changes)
        observed = result["observed"]
        if timeline:
            observed["birchStartup"].update(schedule="baseline" if args.birch_baseline else "parallel",
                                            hostMs=timeline.report(raw, args.birch_demo))
        history = observed["stability"]
        if args.trace_binder:
            trace = binder.read(log.with_suffix(".binder.gz"), raw, history)
            history["binder"] = trace
            result["binderWarnings"] = binder.warnings(trace, history)
        if args.live:
            result["session"] = args.live
            result["start"] = args.start
            result["inputBytes"] = (folder / "touch").stat().st_size
            if args.unattended:
                result["homeWarnings"] = stability.home_warnings(
                    history, args.seconds, expired, result["inputBytes"])
                if trip:
                    result["homeWarnings"].extend(vehicle.warnings(history["drive"]))
                    if args.birch and (not observed["birchLightListener"] or
                                       observed["birchLightDraws"] != ["day", "night", "day"]):
                        result["homeWarnings"].append("Birch day/night redraws unconfirmed")
            result["readbackHost"] = "windows" if args.desktop_readback else "linux"
            if clock_offset is not None:
                result["rtcOffsetSeconds"] = round(clock_offset, 2)
        observed["panelCaptured"] = panel.save(log)
        result["captures"] = [log.with_suffix(suffix).name for suffix in (".png", ".late.png", ".final.png")
                              if log.with_suffix(suffix).is_file()]
        if with_card:
            result["verificationSeconds"] = round(verify_seconds, 2)
            result["reads"] = read_counts(log.with_suffix(".reads"), spans, media.version_offset())
        if (observed["systemServerCrash"] or observed["micomCrash"]
                or observed["navigationCrash"] or observed["canClientException"]
                or observed["eglConfigCrash"]):
            result["status"] = "crash observed"
        elif history["serverRestarted"] or history["serverExits"]:
            result["status"] = "system server interrupted"
        elif history["navigationStarts"] > 1 or observed["navigationExited"]:
            result["status"] = "navigation process exited"
        elif observed["nativeInitFailure"] or observed["graphicsTransportError"]:
            result["status"] = "initialization failed"
        elif args.birch and observed["birchHomeExits"]:
            result["status"] = "Birch Home exited"
        elif args.birch and observed["birchUiFailure"]:
            result["status"] = "Birch artwork or app unavailable"
        elif args.birch and observed["birchStartup"]["keyFailure"]:
            result["status"] = "Birch panel input unavailable"
        elif args.birch and observed["birchStartup"]["bluetoothPermission"] is False:
            result["status"] = "Birch Bluetooth broadcasts unavailable"
        elif args.birch and observed["birchProfileFailure"]:
            result["status"] = "Birch profile unavailable"
        elif args.birch and not observed["birchMapReceived"]:
            result["status"] = "Birch map reception unconfirmed"
        elif args.birch and args.unattended and not observed["birchMapDrawn"]:
            result["status"] = "Birch map drawing unconfirmed"
        elif args.mesa and not graphics_ready(observed, args.start):
            result["status"] = "incomplete graphics probe"
        elif ((args.start == "map" and not observed["activityCreated"]) or not observed["probeFinished"]
              or (with_card and (not observed["cardMount"] or not observed["shellReadVersion"]
                                 or result["reads"]["overlaps"] is None))):
            result["status"] = "incomplete probe"
        elif args.live and not (observed["touchReady"] and observed["touchRecognized"]):
            result["status"] = "incomplete touch probe"
        elif observed["audioVolumeException"]:
            result["status"] = "startup observed with a separate audio exception"
        elif observed["phoneStateException"] or observed["alarmDriverFallback"]:
            result["status"] = "startup observed with a phone or alarm warning"
        elif history["javaFailures"] or observed["appNotResponding"]:
            result["status"] = "Android application failure observed"
        elif history["hscanExceptions"]:
            result["status"] = "telematics Binder exception observed"
        elif not stability.runtime_observed(history, args.dalvik):
            result["status"] = "Dalvik diagnostic setting unconfirmed"
        elif result.get("binderWarnings"):
            result["status"] = "incomplete Binder diagnostics"
        elif result.get("homeWarnings"):
            result["status"] = "incomplete unattended Home test"
        else:
            result["status"] = "startup observed"
        with log.with_suffix(".json").open("x", encoding="utf-8") as out:
            json.dump(result, out, indent=2)
        if args.live:
            with (folder / "report.json").open("x", encoding="utf-8") as out:
                json.dump(dict(result, run=log.stem), out, indent=2)
        print(json.dumps(result, indent=2))
        print("Compare matching map captures to verify a color change. Reads and window posts alone are insufficient.")
        if result["status"] != "startup observed":
            return 3
    except (OSError, ValueError, KeyError, RuntimeError, subprocess.SubprocessError, zipfile.BadZipFile) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    sys.exit(main())
