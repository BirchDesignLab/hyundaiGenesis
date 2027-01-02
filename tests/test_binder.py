"""Synthetic guest ftrace records. No device or firmware required."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from gen4lab.vm import binder


RAW = (b"LAB_BINDER_SIGNALS LAB_BINDER_TRACE_START\n"
       b"Start proc com.hkmc.telematics.service for broadcast test: pid=200 uid=1000\n")


def event(tid, sec, message):
    return f" worker-{tid} [001] ...1 {sec:.6f}: {message}\n".encode()


def send(transaction, node=6, dest=100, target=0, flags=16, reply=0):
    return (f"binder_transaction: transaction={transaction} dest_node={node} dest_proc={dest} "
            f"dest_thread={target} reply={reply} flags=0x{flags:x} code=0xb")


def receive(transaction):
    return f"binder_transaction_received: transaction={transaction}"


def history():
    return dict(servers=[dict(pid=100)], clock=dict(lastSecond=60),
                serverCrashes=[dict(pid=100, tid=102, signal="SIGSEGV", at=[55, 56])])


class BinderTests(unittest.TestCase):
    def test_signal_freezes_only_preceding_work_on_the_actual_receiver(self):
        signal = "signal_generate: sig=11 errno=0 code=1 comm=Binder Thread # pid=102 grp=0 res=0"
        lines = [event(102, 10, signal), event(200, 52, send(2)), event(101, 52.2, receive(2)),
                 event(200, 53, send(3, node=7)), event(102, 53.01, receive(3)),
                 event(103, 53.4, signal.replace("pid=102", "pid=103")),
                 event(102, 54, signal.replace("sig=11", "sig=6")), event(102, 55.2, signal),
                 event(102, 56, send(4, 0, 200, 200, reply=1)),
                 event(200, 57, send(5)), event(102, 58, receive(5))]
        trace = binder.summarize(lines, RAW, history())
        fault, = trace["crashThreads"]
        self.assertEqual(fault["signalSecond"], 55.2)
        call, = fault["requests"]
        self.assertEqual((call["transaction"], call["receiverTid"]), (3, 102))
        self.assertNotIn("reverseReplyAt", call)
        self.assertEqual(trace["telematicsCalls"][1]["reverseReplies"], 1)
        self.assertEqual(trace["telematicsCalls"][0]["received"], 2)
        self.assertEqual(binder.warnings(trace, history()), [])

    def test_delivery_and_reverse_reply_require_distinct_evidence(self):
        lines = [event(200, 50, send(1)), event(102, 51, receive(9)),
                 event(200, 52, send(2, flags=17)), event(102, 53, receive(2)),
                 event(102, 54, send(3, 0, 200, 200, reply=1)),
                 event(200, 55, send(4)), event(102, 56, receive(4)),
                 event(103, 56.2, send(5, 0, 200, 200, reply=1)),
                 event(201, 57, send(6)), event(102, 58, receive(6))]
        trace = binder.summarize(lines, RAW, history())
        fault, = trace["crashThreads"]
        self.assertNotIn("requests", fault)
        self.assertIn("system server crash without a matching signal in the trace", binder.warnings(trace, history()))
        self.assertEqual(len(fault["lastObservedWithoutSignal"]), 3)
        calls, = trace["telematicsCalls"]
        self.assertEqual((calls["sent"], calls["received"], calls["reverseReplies"]), (3, 2, 0))
        self.assertEqual(trace["requestsToServer"], 4)

    def test_incomplete_or_ambiguous_tracing_cannot_pass_silently(self):
        trace = binder.summarize([b"CPU:1 [LOST 25 EVENTS]\n", b"noise\n",
                                  event(200, 1, send(7)), event(102, 2, receive(7))], b"", history())
        self.assertEqual((trace["lostEvents"], trace["unparsed"]), (25, 1))
        self.assertFalse(trace["recentTelematics"])
        self.assertCountEqual(binder.warnings(trace, history()), [
            "guest Binder trace or signal markers missing", "guest Binder trace ended early",
            "incomplete Binder trace", "system server crash without a matching signal in the trace",
            "no telematics dispatch observed"])
