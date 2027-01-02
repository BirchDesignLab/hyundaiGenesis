"""Correlate guest Binder metadata with Android's native crash reports."""
from collections import Counter, deque
import gzip
import re


# ftrace prints the sending TID on a transaction and the actual receiving
# TID on transaction_received. A destination thread of zero is common.
EVENT = re.compile(rb"-(\d+) +\[\d+\]\s+\S+ +(\d+\.\d+): "
                   rb"(binder_transaction(?:_received)?|signal_generate): (.*)")
SEND = re.compile(rb"transaction=(\d+) dest_node=(\d+) dest_proc=(\d+) dest_thread=(\d+) "
                  rb"reply=([01]) flags=0x([0-9a-f]+) code=0x([0-9a-f]+)")
SIGNAL = re.compile(rb"sig=(\d+) .*?\bpid=(\d+)\b")
LOST = re.compile(rb"LOST (\d+) EVENTS?")
SIGNALS = {6: "SIGABRT", 7: "SIGBUS", 11: "SIGSEGV"}
CLIENT = re.compile(rb"Start proc com\.hkmc\.telematics\.service for [^\n]{1,200}?: pid=(\d+)\b")
LIMIT = 4096


def summarize(lines, raw, history):
    """Stream a compressed trace in bounded space. No Parcel decoding."""
    servers = {s["pid"] for s in history["servers"]}
    clients = {int(m[1]) for m in CLIENT.finditer(raw)}
    faults = {(f["pid"], f["tid"]): f for f in history["serverCrashes"] if "tid" in f}
    recent = {key: deque(maxlen=12) for key in faults}
    at_signal = {}
    calls, replies = {}, {}
    last_client = deque(maxlen=12)
    codes, received, returned = Counter(), Counter(), Counter()
    start = end = None
    lost = unmatched = evicted = sent = 0
    for line in lines:
        event = EVENT.search(line)
        if not event:
            drop = LOST.search(line)
            if drop:
                lost += int(drop[1])
            elif line.strip():
                unmatched += 1
            continue
        tid, sec, kind, fields = int(event[1]), float(event[2]), event[3], event[4]
        if start is None:
            start = sec
        end = sec
        if kind == b"signal_generate":
            hit = SIGNAL.match(fields)
            if not hit:
                unmatched += 1
                continue
            for key, fault in faults.items():
                if (key[1] != int(hit[2]) or key in at_signal or
                        SIGNALS.get(int(hit[1])) != fault["signal"]):
                    continue
                # Guest clocks need not be synchronized precisely. Do not
                # attribute an unrelated earlier signal to the crash.
                low, high = fault["at"]
                if low is not None and high is not None and low-5 <= sec <= high+5:
                    at_signal[key] = {"signalSecond": sec, "requests": [dict(x) for x in recent[key]]}
            continue
        if kind == b"binder_transaction_received":
            receipt = re.fullmatch(rb"transaction=(\d+)\s*", fields)
            if not receipt:
                unmatched += 1
                continue
            request = calls.pop(int(receipt[1]), None)
            if request is None:
                continue
            request.update(receivedAt=sec, receiverTid=tid)
            key = request["serverPid"], tid
            if key in recent:
                recent[key].append(request)
            if request["clientTid"] in clients:
                received[request["serverPid"], request["node"], request["code"]] += 1
                last_client.append(request)
            # One-way transactions have no synchronous reply. A reply has
            # its own transaction ID. Match only the reverse thread pair.
            if not request["oneWay"]:
                replies[tid, request["clientTid"]] = request
                if len(replies) > LIMIT:
                    replies.pop(next(iter(replies)))
                    evicted += 1
            continue
        match = SEND.fullmatch(fields.rstrip())
        if not match:
            unmatched += 1
            continue
        serial, node, dest, target, reply = map(int, match.groups()[:5])
        if reply:
            request = replies.pop((tid, target), None)
            if request is not None:
                request["reverseReplyAt"] = sec
                if target in clients:
                    returned[request["serverPid"], request["node"], request["code"]] += 1
            continue
        if dest not in servers:
            continue
        sent += 1
        if tid not in clients and not faults:
            continue
        code = int(match[7], 16)
        calls[serial] = dict(transaction=serial, node=node, code=code, clientTid=tid, serverPid=dest,
                             sentAt=sec, oneWay=bool(int(match[6], 16) & 1))
        if tid in clients:
            codes[dest, node, code] += 1
        if len(calls) > LIMIT:
            calls.pop(next(iter(calls)))
            evicted += 1
    by_thread = []
    for key in faults:
        item = dict(serverPid=key[0], tid=key[1], signalSecond=None)
        if key in at_signal:
            item.update(at_signal[key])
        else:
            # The trace may start late or lack a clock. Never label later
            # requests as evidence from before the fault.
            item["lastObservedWithoutSignal"] = list(recent[key])
        by_thread.append(item)
    return {
        "traceStarted": b"LAB_BINDER_TRACE_START" in raw, "traceStopped": b"LAB_BINDER_TRACE_STOP" in raw,
        "signalsEnabled": b"LAB_BINDER_SIGNALS" in raw, "firstSecond": start, "lastSecond": end,
        "lostEvents": lost, "unparsed": unmatched, "evicted": evicted, "requestsToServer": sent,
        "telematicsMainPids": sorted(clients), "telematicsCalls": [
            dict(serverPid=k[0], node=k[1], code=k[2], sent=codes[k],
                 received=received[k], reverseReplies=returned[k]) for k in sorted(codes)],
        "recentTelematics": list(last_client), "crashThreads": by_thread,
    }


def read(path, raw, history):
    with gzip.open(path, "rb") as stream:
        return summarize(stream, raw, history)


def warnings(trace, history):
    problems = []
    if not (trace["traceStarted"] and trace["signalsEnabled"] and trace["requestsToServer"]):
        problems.append("guest Binder trace or signal markers missing")
    clock = history["clock"]["lastSecond"]
    if trace["traceStopped"] or (clock and (trace["lastSecond"] or 0) < clock - 15):
        problems.append("guest Binder trace ended early")
    if trace["lostEvents"] or trace["evicted"] or trace["unparsed"]:
        problems.append("incomplete Binder trace")
    if sum(t["signalSecond"] is not None for t in trace["crashThreads"]) < len(history["serverCrashes"]):
        problems.append("system server crash without a matching signal in the trace")
    if not trace["recentTelematics"]:
        problems.append("no telematics dispatch observed")
    return problems
