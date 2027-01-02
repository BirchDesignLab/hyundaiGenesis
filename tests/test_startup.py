"""Cold start measurements with synthetic guest output."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import gen4_vm
from gen4lab.vm import startup


class StartupTests(unittest.TestCase):
    def test_launch_clock_and_chunk_boundaries(self):
        clock = startup.Timeline()
        clock.launch = 1000
        parts = [b"LAB_CLOCK_V", b"ISIBLE\nBluetoothEventLoop\0Starting Event Loop thread\n",
                 b"Send time to CLOCK : 2027.1.2(3:3:1)\0Birch\0Startup focused 41810\n",
                 b"Birch\0Startup focused 62000\nBirch\0Preview received 396x395\n"]
        for block, seconds in zip(parts, [3.111, 3.112, 42.5, 63.4]):
            clock.observe(block, 1000 + seconds)
        self.assertEqual(clock.report(b"".join(parts)),
                         dict(earlyClock=3112, bluetoothLoop=3112, clockAttempt=42500,
                              focused=42500, mapReceived=63400))

    def test_clock_requires_a_complete_valid_transmission(self):
        def report(hour, minute, second):
            data = bytearray([0x16, 0, 0x3d, 14, 0x40] + [0]*6 + [hour, minute, second] + [0]*5)
            for byte in data[1:-1]:
                data[-1] ^= byte
            return b"c => m : " + data.hex(" ").encode() + b" \n"

        clock = startup.Timeline()
        clock.launch = 0
        attempt = (b"Send time to CLOCK : 2027.1.2(3:3:1)\0socket is not connected\n"
                   b" at com.hkmc.micom.TimePolicyService.sendTimeToClock(TimePolicyService.java:42)\n")
        valid = report(0, 0, 0)
        bad = report(255, 255, 255) + report(24, 0, 0) + report(13, 60, 0) + report(2, 9, 60)
        bad += valid.replace(b"m :", b"c :") + valid[:-5] + b"\n" + valid.replace(b"16 00", b"16 01")
        clock.observe(attempt + bad + valid[:-5], 23)
        self.assertEqual(clock.report(attempt + bad + valid), dict(clockAttempt=23000, clockSendError=23000))
        clock.observe(valid[-5:], 25)
        self.assertEqual(clock.report(attempt + bad + valid)["clockPacket"], 25000)

    def test_connection_requires_stereo_and_excludes_preview(self):
        phone = (b"Birch Bluetooth permission 1\nregisterPhone(BT Phone Handler{xx})\n"
                 b"BT PHONE STATE - IDLE\nBirch Stereo link 1 recover 0 at 33333\n"
                 b"procBtcmAutoconReq: rcvd ACC event but BT is OFF\n"
                 b"Birch Stereo snapshot no link\ninit: no such service 'synergy'\n")
        snapshot = b"Birch Stereo snapshot connected at 55200\n"
        event = b"Birch Stereo link 0 recover 1 at 88200\n"
        clock = startup.Timeline()
        clock.launch = 0
        clock.observe(phone, 34)
        self.assertEqual(clock.report(phone),
                         dict(btPhoneHandler=34000, btOffAtAutoConnect=34000,
                              noStereoAtCheck=34000, missingRadioService=34000))
        clock.observe(snapshot, 56)
        clock.observe(event, 89)
        raw = phone + snapshot + event
        self.assertEqual(clock.report(raw)["stereoEvent"], 89000)
        self.assertEqual(clock.report(raw)["stereoSnapshot"], 56000)
        self.assertEqual(clock.report(raw, demo=True), clock.report(phone))
        for demo in (True, False):
            result = gen4_vm.observations(raw, personal_home=True, demo=demo)["birchStartup"]
            self.assertTrue(result["bluetoothPermission"])
            self.assertEqual(result["firstStereoEventMs"], None if demo else 88200)
            self.assertEqual(result["stereoSnapshotMs"], None if demo else 55200)
        self.assertIsNone(gen4_vm.arrival("BT PHONE STATE - IDLE")["bluetoothPermission"])
        self.assertIs(gen4_vm.arrival("Birch Bluetooth permission 0")["bluetoothPermission"], False)

    def test_restart_deadline_and_missing_evidence(self):
        clock = startup.Timeline()
        self.assertEqual(clock.report(b"LAB_CLOCK_VISIBLE"), {})
        clock.launch = 0
        first = b"System server process 1000 has been created\nLAB_RESUMED\n"
        second = b"System server process 2000 has been created\nBirch Startup focused 70200\n"
        clock.observe(first, 24.11)
        clock.observe(second, 24.1101)
        self.assertEqual(len(clock.ends), 1)
        self.assertEqual(clock.report(first + second), {"resumeComplete": 24110})
        clock = startup.Timeline()
        clock.launch = 0
        clock.observe(first, 28)
        late = b"Birch Startup focused 140000"
        clock.observe(late, 141)
        self.assertEqual(clock.report(first + late), {"resumeComplete": 28000})
