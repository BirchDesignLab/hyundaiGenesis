"""One private session, one viewer. The guest only sees a connected serial port."""
from pathlib import Path
import re
import socket
import struct
import subprocess
import tempfile
import time

from . import panel


POLL, DOWN, MOVE, UP, HOME, MAP, MENUS, SETUP = range(8)
BUTTONS = {HOME: "Home", MAP: "Map", MENUS: "All Menus", SETUP: "Setup"}
PACKET = struct.Struct("<HHH")


def directory(runs, key):
    if not re.fullmatch(r"[0-9a-f]{16}", key):
        raise ValueError("expected a 16-digit lowercase hex session ID")
    folder = runs / ("live-" + key)
    if folder.resolve() != folder:
        raise ValueError("linked live directory")
    return folder


def touch(op, x, y):
    if op not in (DOWN, MOVE, UP) or not 0 <= x < panel.WIDTH or not 0 <= y < panel.HEIGHT:
        raise ValueError("invalid touch")
    return PACKET.pack(op, x, y)


def button(op):
    if op not in BUTTONS:
        raise ValueError("unknown panel button")
    return PACKET.pack(op, 0, 0)


def publish(folder, pixels):
    if len(pixels) != panel.SIZE:
        raise ValueError("short live frame")
    out = tempfile.NamedTemporaryFile(dir=folder, delete=False)
    path = Path(out.name)
    try:
        with out:
            out.write(pixels)
        # The Windows reader can briefly hold a sharing lock.
        for _ in range(20):
            try:
                path.replace(folder / "screen.rgb565")
                return
            except PermissionError:
                time.sleep(0.01)
        raise OSError("live screen is locked")
    finally:
        path.unlink(missing_ok=True)


def serve(folder, port, guest):
    stop = folder / "stop"

    def receive(size):
        data = bytearray()
        while len(data) < size:
            try:
                block = port.recv(size - len(data))
                if not block:
                    raise EOFError()
                data.extend(block)
            except socket.timeout:
                if stop.exists() or guest.poll() is not None:
                    raise EOFError()
        return data

    port.settimeout(0.25)
    pressed = False
    last = refresh = 0
    with (folder / "touch").open("rb", buffering=0) as source:
        while guest.poll() is None and not stop.exists():
            packet = source.read(PACKET.size)
            if packet and len(packet) < PACKET.size:
                source.seek(-len(packet), 1)
                packet = b""
            if packet:
                op, x, y = PACKET.unpack(packet)
                if op in BUTTONS:
                    if pressed or x or y:
                        raise ValueError("invalid button press")
                    port.sendall(button(op))
                else:
                    if (op == DOWN) == pressed:
                        raise ValueError("out of order touch")
                    port.sendall(touch(op, x, y))
                    pressed = op != UP
                if receive(1) != b"\0":
                    raise ValueError("unexpected touch response")
                if op == DOWN:
                    # Let Android see the press. Service a queued release before
                    # spending another round trip on a full framebuffer poll.
                    time.sleep(0.04)
                    refresh = time.monotonic() + 0.015
                elif not pressed:
                    refresh = 0
                last = time.monotonic()
            elif time.monotonic() < refresh:
                time.sleep(0.01)
            if time.monotonic() >= refresh:
                port.sendall(PACKET.pack(POLL, 0, 0))
                status = receive(1)
                if status == b"\1":
                    publish(folder, receive(panel.SIZE))
                elif status != b"\0":
                    raise ValueError("unexpected display response")
                now = time.monotonic()
                refresh = now + (0.04 if now - last < 2 else 0.35)


def run(folder, args, **options):
    folder.mkdir(mode=0o700, exist_ok=True)
    if (folder / "stop").exists():
        raise RuntimeError("live session cancelled")
    (folder / "touch").touch(exist_ok=False)
    vm, port = socket.socketpair()
    with vm, port:
        fd = vm.fileno()
        args = [*args, "-chardev", f"socket,id=live,fd={fd}", "-device",
                "virtserialport,bus=boardserial.0,nr=3,chardev=live,name=live"]
        options["pass_fds"] = (*options["pass_fds"], fd)
        with subprocess.Popen(args, **options) as guest:
            vm.close()
            try:
                serve(folder, port, guest)
            except (EOFError, ConnectionError):
                if not (folder / "stop").exists() and guest.poll() is None:
                    guest.wait(timeout=5)
            finally:
                if guest.poll() is None:
                    guest.terminate()
                    try:
                        guest.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        guest.kill()
                        guest.wait()
                (folder / "closed").touch(exist_ok=False)
            return guest
