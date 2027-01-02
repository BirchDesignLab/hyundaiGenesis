"""Durable Birch preferences for a disposable guest. No Android data partition."""
import argparse
from contextlib import contextmanager
from pathlib import Path
import os
import re
import tempfile
import threading


# This is also the complete wire format on the write-only virtual port.
# Empty slots are zero, FM uses 1..103 and AM uses 128..246.
DEFAULT = b"BH\x01" + bytes(9)


def name(value):
    if not re.fullmatch(r"[a-z][a-z0-9-]{0,23}", value):
        raise argparse.ArgumentTypeError("use a lowercase profile name, 1-24 letters, digits or hyphens")
    return value


def checked(packet):
    if (len(packet) != len(DEFAULT) or packet[:3] != DEFAULT[:3] or packet[3] > 2
            or packet[4] > 1 or packet[5] > 1
            or any(103 < n < 128 or n > 246 for n in packet[6:])):
        raise ValueError("invalid Birch profile")
    # Older profiles used slot 2 for Emerald. Fall back to Forest in
    # memory and leave the file alone until the driver changes a setting.
    return packet[:3] + b"\0" + packet[4:] if packet[3] == 2 else packet


class Profile:
    """A full record replaces the old one atomically on each actual user change."""
    def __init__(self, lab, key):
        self.path = None
        self.current = DEFAULT
        self.pending = b""
        self.changes = 0
        if key is None:
            return  # Timings always start with the reference layout.
        folder = lab / "profiles"
        folder.mkdir(mode=0o700, exist_ok=True)
        self.path = folder / ("birch-" + name(key) + ".bin")
        if self.path.resolve() != self.path:
            raise ValueError("linked Birch profile")
        if self.path.exists():
            with self.path.open("rb") as stream:
                self.current = checked(stream.read(len(DEFAULT) + 1))

    def receive(self, chunk):
        self.pending += chunk
        while len(self.pending) >= len(DEFAULT):
            data, self.pending = self.pending[:len(DEFAULT)], self.pending[len(DEFAULT):]
            packet = checked(data)
            if self.path is None or packet == self.current:
                continue
            with tempfile.NamedTemporaryFile(dir=self.path.parent, delete=False) as tmp:
                tmp.write(packet)
                tmp.flush()
                os.fsync(tmp.fileno())
            try:
                os.replace(tmp.name, self.path)
            finally:
                Path(tmp.name).unlink(missing_ok=True)
            self.current = packet
            self.changes += 1

    @contextmanager
    def output(self):
        # The guest sees a serial port, never a host pathname or writable disk.
        errors = []
        reader, writer = os.pipe()

        def collect():
            with os.fdopen(reader, "rb", buffering=0) as stream:
                while data := stream.read(1024):
                    if not errors:
                        try:
                            self.receive(data)
                        except (ValueError, OSError) as exc:
                            errors.append(exc)

        pump = threading.Thread(target=collect)
        pump.start()
        try:
            yield writer
        finally:
            os.close(writer)
            pump.join()
        if errors:
            raise errors[0]
        if self.pending:
            raise ValueError("incomplete Birch preference update")
