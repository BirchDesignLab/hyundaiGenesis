"""First-boot milestones on one monotonic time base, from the offline VM only."""
from bisect import bisect_left
import re

from . import stability


# Match positive observations. The event loop, manager, Bluetooth phone
# service, cellular phone service and actual A2DP connection are distinct.
MARKERS = {
    "earlyClock": "LAB_CLOCK_VISIBLE",
    "cacheStarted": "LAB_CACHE_START",
    "cachePublished": "LAB_CACHE_DONE",
    "cacheAccepted": "Need unzip file count = 0",
    "preload": "Preloading classes...",
    "packageScanDone": "Time to scan packages:",
    "bluetoothLoop": "BluetoothEventLoop Starting Event Loop thread",
    "navigationProcess": "Start proc com.mnsoft.navi for broadcast ",
    "cameraProcess": "Start proc com.hkmc.system.app.rearcamera for broadcast ",
    "resumeComplete": "LAB_RESUMED",
    "clockAttempt": "Send time to CLOCK : ",
    "clockSendError": "at com.hkmc.micom.TimePolicyService.sendTimeToClock(",
    "listening": "Birch Startup listening ",
    "noStereoAtCheck": "Birch Stereo snapshot no link",
    "stereoCheckUnavailable": "Birch Stereo snapshot unavailable",
    "navigationService": "NOTICE : Navigation Service Start",
    "noticeReady": "User Agree is now prepared.",
    "drawn": "Birch Startup drawn ",
    "btPhoneHandler": "registerPhone(BT Phone Handler{",
    "cellularService": "[PhoneIntfMgr] publish: com.android.phone.PhoneInterfaceManager",
    "btSettings": "BluetoothSettings : bootInit start",
    "btManager": "onStartCommand() received start id 1: Intent { cmp=com.android.settings/.bluetooth.BluetoothManager }",
    "btOffAtAutoConnect": "procBtcmAutoconReq: rcvd ACC event but BT is OFF",
    "focused": "Birch Startup focused ",
    "gpsPort": "Open Port (/dev/ttyGPS1",
    "mapReceived": "Birch Preview received 396x395",
    "mapDrawn": "Birch Map drawn 396x395 height 480",
    "btRecovery": "BT is NOT ENABLED. Enable NOW!!!",
    "missingRadioService": "init: no such service 'synergy'",
}


def first_clock_packet(log):
    """An outgoing E543 time report, not the preceding Java send attempt.

    An unconnected controller can reject that attempt. The startup poll
    also has the same message type but all-ones time fields. Only count
    complete outbound records with plausible time and a valid check byte.
    """
    packet = r"c => m : (16 [0-9a-f]{2} 3d 0e 40(?: [0-9a-f]{2}){14})\b"
    for match in re.finditer(packet, log):
        data = bytes.fromhex(match[1])
        hour, minute, second = data[11:14]
        if hour > 23 or minute > 59 or second > 59:
            continue
        check = 0
        for value in data[1:]:
            check ^= value
        if not check:
            return match.end()


class Timeline:
    """Index serial byte offsets by receipt time. Nothing runs on the UI thread."""

    def __init__(self):
        self.launch = None
        self.ends = []
        self.times = []

    def observe(self, chunk, now):
        if self.launch is None:
            return
        ms = round((now - self.launch) * 1000)
        # Keep at most one offset per ms for the first two minutes. No
        # duplicate log contents or per-message writes to the host disk.
        if ms > 120000:
            return
        end = (self.ends[-1] if self.ends else 0) + len(chunk)
        if self.times and self.times[-1] == ms:
            self.ends[-1] = end
        else:
            self.ends.append(end)
            self.times.append(ms)

    def report(self, raw, demo=False):
        # serial_text replaces each non-printing byte with one space.
        log = stability.serial_text(raw[:self.ends[-1] if self.ends else 0])
        starts = stability.START.finditer(log)
        next(starts, None)
        restart = next(starts, None)
        if restart:
            log = log[:restart.start()]
        stages = {}
        for name, marker in MARKERS.items():
            pos = log.find(marker)
            if pos >= 0:
                stages[name] = self.times[bisect_left(self.ends, pos + len(marker))]
        packet = first_clock_packet(log)
        if packet is not None:
            stages["clockPacket"] = self.times[bisect_left(self.ends, packet)]
        if not demo:
            for name, pattern in (("stereoEvent", r"Birch Stereo link 0 recover [01] at \d{1,8}\b"),
                                  ("stereoSnapshot", r"Birch Stereo snapshot connected at \d{1,8}\b")):
                match = re.search(pattern, log)
                if match:
                    stages[name] = self.times[bisect_left(self.ends, match.end())]
        return dict(sorted(stages.items(), key=lambda point: point[1]))
