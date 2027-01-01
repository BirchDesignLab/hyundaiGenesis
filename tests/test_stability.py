"""Serial evidence for stationary Home runs. No private log fixtures."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import gen4_live
import gen4_vm
from gen4lab.vm import stability


BOOT = "setting system clock to 2026-12-31 23:59:00 UTC (0)\nTimeZone=UTC\n"
SERVER = "System server process 42 has been created\nEntered the Android system server!\n"
REPLIES = "LAB_COLD_REPLY LAB_DESKTOP_ON LAB_DESKTOP_REPLY LAB_ALARM_OPEN " + "LAB_VOLUME_REPLY " * 4


def clock(second):
    date, offset = ("2026.12.31(23:59", second) if second < 60 else (
        f"2027.1.1(0:{second // 60 - 1}", second % 60)
    return f"TimePolicyService Send time to CLOCK : {date}:{offset}) AM_PM : 1\n"


class StabilityTests(unittest.TestCase):
    def test_launcher_binding_can_be_interleaved_on_the_shared_uart(self):
        start = "Launcher startBinding\n"
        end = "Launcher AnotherService reading map files finishBindingItems"
        self.assertTrue(gen4_vm.home_bound(start + end))
        self.assertTrue(gen4_vm.home_bound("Launcher finishBindingItems"))
        self.assertFalse(gen4_vm.home_bound(end))
        self.assertFalse(gen4_vm.home_bound(start + "OtherActivity finishBindingItems"))
        self.assertFalse(gen4_vm.home_bound(start + "Launcher " + "x" * 128 + " finishBindingItems"))

    def test_controller_endpoints_and_failed_writes_are_distinct(self):
        primary = "MicomD socket create: 20 (type:RW)"
        self.assertFalse(stability.summarize(primary)["secondarySocket"])
        failed = "socket create: 11  submicom  writing to submicom failed "
        self.assertEqual(stability.summarize(failed * 2)["spiWriteFailures"], 2)
        self.assertTrue(stability.summarize(failed)["secondarySocket"])
        log = ("SubMicomD socket create: 5 LAB_SPI_CONNECTED LAB_SPI_READ "
               "SXM65H service is now ready")
        history = stability.summarize(log)
        for key in ("secondarySocket", "spiConnected", "spiRead", "radioService"):
            self.assertTrue(history[key])
        self.assertEqual(history["spiWriteFailures"], 0)

    def test_split_minute_tag_needs_a_known_receiver_and_nearby_tag(self):
        tick = stability.TICK
        log = (f"{stability.MINUTE}  PID : 33\nPowerOffService OtherTag {tick}  PID : 33\n"
               f"PowerOffService OtherTag {tick}  PID : 44\n" + " " * 150 +
               f"{tick}  PID : 33")
        result = stability.summarize(log)
        self.assertEqual((result["minutes"], result["splitMinuteTags"]), (2, 1))

    def test_noon_and_midnight_are_different_in_the_factory_clock(self):
        for marker, base in ((1, "00"), (2, "12")):
            log = (f"setting system clock to 2026-12-31 {base}:59:59 UTC\nTimeZone=UTC\n"
                   f"Send time to CLOCK : 2026.12.31(12:59:59) AM_PM : {marker}\n"
                   f"Send time to CLOCK : 2026.12.31(1:0:0) AM_PM : {marker}\n")
            self.assertEqual(stability.clock_samples(log)[2], [0, 1])

    def test_tombstone_then_recovery_is_not_a_clean_run(self):
        log = (BOOT + SERVER + REPLIES + clock(48) + stability.PREVIEW + stability.MINUTE +
               clock(50) + "DEBUG pid: 42, tid: 133  >>> system_server <<<\n"
               "  DEBUG signal 11 (SIGSEGV), code 1\n" + clock(51) +
               "dalvikvm | sysTid=1330 nice=0\nstats\n  dalvikvm  at wrong.thread()\n"
               "dalvikvm | sysTid=133 nice=0\nstats\n  dalvikvm  at example.Listener$Stub.onTransact(A)\n" +
               stability.PREVIEW + "Zygote Exit zygote because system server (42) has terminated\n" +
               "FATAL EXCEPTION: Worker\n" + SERVER.replace("42", "43") + REPLIES +
               clock(92) + stability.PREVIEW + stability.MINUTE + clock(93))
        state = gen4_vm.observations(log.replace("Service Send", "Service\0Send").encode())
        self.assertTrue(state["systemServerCrash"] and state["homePreview"])
        history = state["stability"]
        self.assertTrue(history["serverRestarted"])
        self.assertEqual(history["serverCrashes"], [{
            "at": [50, 51], "pid": 42, "tid": 133, "signal": "SIGSEGV",
            "laterThreadFrame": "example.Listener$Stub.onTransact",
            "laterThreadFrameCounts": {"example.Listener$Stub.onTransact": 1},
            "previewsBefore": 1, "minutesBefore": 1}])
        self.assertEqual(history["serverExits"], [{"at": [51, 92], "pid": 42}])
        self.assertEqual(history["javaFailures"], [{"at": [51, 92], "thread": "Worker"}])
        first, second = history["servers"]
        self.assertEqual(first["started"], [None, 48])
        self.assertEqual(first["previews"]["count"], 2)
        self.assertEqual(second["previews"]["first"], [92, 93])
        self.assertEqual(second["volumeReplies"], 4)
        self.assertEqual(history["minutes"], 2)

    def test_thread_samples_stay_with_the_crashed_server(self):
        crash = "DEBUG pid: 42, tid: 133  >>> system_server <<<\n"
        frame = "dalvikvm | sysTid=133 nice=0\nstats\n  dalvikvm  at example.Listener.wait()\n"
        log = (SERVER + frame + crash + frame * 2 + frame.replace(".wait", ".wake") +
               SERVER.replace("42", "43") + frame)
        evidence = stability.summarize(log)["serverCrashes"][0]
        self.assertEqual(evidence["laterThreadFrame"], "example.Listener.wait")
        self.assertEqual(evidence["laterThreadFrameCounts"],
                         {"example.Listener.wait": 2, "example.Listener.wake": 1})

    def test_detect_restart_without_a_tombstone_or_every_pid(self):
        for log in (SERVER * 2, SERVER + "Entered the Android system server!"):
            state = gen4_vm.observations(log.encode())
            self.assertFalse(state["systemServerCrash"])
            self.assertTrue(state["stability"]["serverRestarted"])
        history = stability.summarize(">>> system_server <<<" + SERVER)
        self.assertIsNone(history["serverCrashes"][0]["signal"])
        self.assertIsNone(history["serverCrashes"][0].get("pid"))

    def test_no_guessed_time_on_clock_change_or_missing_zone(self):
        for log in (BOOT.replace("UTC\n", "Missing/Zone\n") + clock(30),
                    BOOT + clock(45) + clock(38), BOOT + "TimeZone=Etc/GMT\n" + clock(12),
                    BOOT + clock(45) + "timezoneID = America/Chicago\n" + clock(46),
                    BOOT + clock(45) + "Send time to CLOCK : 2027.1.1(1:0:3)",
                    BOOT + "Send time to CLOCK : 2026.13.1(1:2:3)", clock(31)):
            history = stability.summarize(log + SERVER + stability.MINUTE)
            self.assertEqual(history["servers"][0]["minutes"]["first"], [None, None])
            self.assertEqual(history["minutes"], 1)
            self.assertIsNone(history["clock"]["lastSecond"])

    def test_incomplete_coverage_is_visible_even_on_a_clean_start(self):
        log = BOOT + SERVER + REPLIES + "Start proc com.mnsoft.navi for broadcast\n"
        for second in range(30, 210, 2):
            log += clock(second)
            if second % 60 == 0:
                log += stability.MINUTE
            log += stability.PREVIEW
        history = stability.summarize(log)
        self.assertEqual(stability.home_warnings(history, 210, True, 0), [])
        self.assertEqual(stability.home_warnings(history, 210, False, 6),
                         ["panel input recorded", "ended before the time limit"])
        self.assertIn("no recent previews", stability.home_warnings(history, 360, True, 0))
        self.assertIn("guest clock missing near the end", stability.home_warnings(history, 360, True, 0))
        history = stability.summarize(log.replace(clock(120) + stability.MINUTE, clock(120)))
        self.assertIn("gap over 90s in logged minutes", stability.home_warnings(history, 210, True, 0))

    def test_unattended_preserves_worker_status_and_does_not_open_a_window(self):
        command = ["gen4_live.py", "update", "--stock", "--unattended"]
        with tempfile.TemporaryDirectory() as tmp, patch.object(gen4_live.host, "LAB", Path(tmp).resolve()), \
                patch.object(sys, "argv", command), patch.object(gen4_live, "Window") as window, \
                patch.object(gen4_live.subprocess, "Popen") as popen, patch("builtins.print"):
            (Path(tmp) / "runs").mkdir()
            worker = popen.return_value
            worker.stdin = None

            def finish():
                session, = (Path(tmp) / "runs").glob("live-????????????????")
                (session / "report.json").write_text("{}")
                return 3

            worker.wait.side_effect = finish
            self.assertEqual(gen4_live.main(), 3)
            self.assertIn("--unattended", popen.call_args.args[0])
            window.assert_not_called()
