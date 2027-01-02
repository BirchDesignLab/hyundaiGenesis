"""One private session, a read-only scanout and a fixed touch protocol."""
from contextlib import contextmanager, ExitStack
import mmap
import os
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
AV, RADIO, MEDIA, SEEK_DOWN, SEEK_UP, TUNE_DOWN, TUNE_ENTER, TUNE_UP = range(16, 24)
BACK, VOL_DOWN, VOL_UP, MUTE = range(24, 28)
MODE, PREV, NEXT, QUIETER, LOUDER, SILENCE = range(32, 38)
FRONT = {AV: "AV", RADIO: "Radio", MEDIA: "Media", SEEK_DOWN: "Seek −", SEEK_UP: "Seek +",
         TUNE_DOWN: "Tune −", TUNE_ENTER: "Enter", TUNE_UP: "Tune +", BACK: "Back",
         VOL_DOWN: "Vol −", VOL_UP: "Vol +", MUTE: "Mute"}
WHEEL = {MODE: "Mode", PREV: "Previous", NEXT: "Next", QUIETER: "Vol −", LOUDER: "Vol +", SILENCE: "Mute"}
VOLUME_KEYS = (VOL_DOWN, VOL_UP, MUTE, QUIETER, LOUDER, SILENCE)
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
    if op not in BUTTONS and op not in FRONT and op not in WHEEL:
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


@contextmanager
def scanout():
    """QEMU owns a disposable GiB. Map only the board's visible RGB565 area."""
    fd = os.memfd_create("gen4-guest")
    try:
        os.ftruncate(fd, 1024 << 20)
        # virt RAM starts at 0x40000000. board.screen reserves the last
        # 8 MiB at 0x7f800000 for simplefb. No guest-controlled offset.
        with mmap.mmap(fd, panel.SIZE, access=mmap.ACCESS_READ, offset=1016 << 20) as screen:
            yield fd, screen
    finally:
        os.close(fd)


def serve(folder, port, guest, screen, drive=None, launched=None):
    stop = folder / "stop"

    def acknowledge():
        while True:
            try:
                block = port.recv(1)
                if not block:
                    raise EOFError()
                if block != b"\0":
                    raise ValueError("unexpected touch response")
                return
            except socket.timeout:
                if stop.exists() or guest.poll() is not None:
                    raise EOFError()

    port.settimeout(0.25)
    acknowledge()  # The virtual input device is registered.
    pressed = False
    last = refresh = release_at = 0
    shown = black = bytes(panel.SIZE)
    lit = False
    with (folder / "touch").open("rb", buffering=0) as source:
        while guest.poll() is None and not stop.exists():
            if drive and drive.tick(time.monotonic(), shown):
                # Only the automatic circuit requests one fixed Home tile tap.
                # Keep the external touch stream independent for input checks.
                if pressed:
                    raise ValueError("panel already pressed during automatic tour")
                port.sendall(touch(DOWN, 620, 210))
                acknowledge()
                time.sleep(0.08)
                port.sendall(touch(UP, 620, 210))
                acknowledge()
            packet = source.read(PACKET.size)
            if packet and len(packet) < PACKET.size:
                source.seek(-len(packet), 1)
                packet = b""
            if packet:
                op, x, y = PACKET.unpack(packet)
                if op in BUTTONS or op in FRONT or op in WHEEL:
                    if (pressed and op not in VOLUME_KEYS) or x or y:
                        raise ValueError("invalid button press")
                    port.sendall(button(op))
                else:
                    if (op == DOWN) == pressed:
                        raise ValueError("out of order touch")
                    # Keep very short clicks legible to Android. Poll for
                    # visible feedback during the minimum hold, not after it.
                    if op == UP:
                        delay = release_at - time.monotonic()
                        if delay > 0:
                            time.sleep(delay)
                    port.sendall(touch(op, x, y))
                    pressed = op != UP
                acknowledge()
                last = time.monotonic()
                if op == DOWN:
                    release_at = last + .018
                refresh = last + .004 if op == DOWN else 0
            elif time.monotonic() < refresh:
                time.sleep(.002 if time.monotonic() - last < .25 else .008)
            if time.monotonic() >= refresh:
                frame = screen[:]
                if frame != shown:
                    # Avoid publishing a scanout still being copied by SurfaceFlinger.
                    time.sleep(0.002)
                    if frame == screen[:]:
                        publish(folder, frame)
                        illuminated = frame != black
                        if launched is not None and illuminated != lit:
                            lit = illuminated
                            # Monotonic host times of transitions to/from all black.
                            # No frame contents, keyboard input or Android time here.
                            with (folder / "display.tsv").open("a", encoding="ascii") as out:
                                out.write(f"{time.monotonic()-launched:.3f}\t{int(lit)}\n")
                        shown = frame
                now = time.monotonic()
                refresh = now + (.004 if now - last < .25 else .012 if now - last < 2 else .08)


def run(folder, args, drive=None, timeline=None, **options):
    folder.mkdir(mode=0o700, exist_ok=True)
    if (folder / "stop").exists():
        raise RuntimeError("live session cancelled")
    (folder / "touch").touch(exist_ok=False)
    vm, port = socket.socketpair()
    with vm, port, scanout() as (ram, screen), ExitStack() as stack:
        fd = vm.fileno()
        args = [*args, "-object", f"memory-backend-file,id=labram,size=1024M,share=on,mem-path=/proc/self/fd/{ram}",
                "-machine", "memory-backend=labram,dump-guest-core=off",
                "-chardev", f"socket,id=live,fd={fd}", "-device",
                "virtserialport,bus=boardserial.0,nr=3,chardev=live,name=live"]
        options["pass_fds"] = (*options["pass_fds"], fd, ram)
        if drive:
            gps, state = drive.connect(stack, folder)
            args += ["-chardev", f"socket,id=gps,fd={gps.fileno()}", "-device",
                     "virtconsole,bus=boardserial.0,nr=4,chardev=gps",
                     "-chardev", f"socket,id=vehicle,fd={state.fileno()}", "-device",
                     "virtserialport,bus=boardserial.0,nr=5,chardev=vehicle,name=vehicle"]
            options["pass_fds"] += (gps.fileno(), state.fileno())
        launched = time.monotonic()
        if timeline is not None:
            timeline.launch = launched
        with subprocess.Popen(args, **options) as guest:
            vm.close()
            if drive:
                gps.close()
                state.close()
            try:
                serve(folder, port, guest, screen, drive, launched)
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
