#!/usr/bin/env python3
"""Open the E543 desktop panel or run the same virtual board unattended."""
import argparse
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
import threading
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gen4lab.snapshot import Download
from gen4lab.vm import board, host, interaction, live, media, panel, preferences, replay, response


def mounted(path):
    """Translate a local Windows drive for the default WSL automount."""
    if not path.is_absolute() or len(path.drive) != 2 or path.drive[1] != ":":
        raise ValueError("use local drive paths for the WSL lab")
    return "/mnt/" + path.drive[0].lower() + path.as_posix()[2:]


def command(args, key):
    launcher = [sys.executable]
    path = str
    if sys.platform == "win32":
        launcher = ["wsl.exe", "-d", "Ubuntu-22.04", "--exec", "/usr/bin/python3"]
        path = mounted
    vm = host.ROOT / "scripts/gen4_vm.py"
    cmd = [*launcher, "-I", "-u", path(vm), path(args.update.resolve()),
           "--live", key, "--start", args.start, "--mesa", "--seconds", str(args.seconds)]
    if sys.platform == "win32":
        cmd.append("--desktop-readback")
    if args.unattended:
        cmd.append("--unattended")
    if args.birch:
        cmd.append("--birch")
        if args.birch_baseline:
            cmd.append("--birch-baseline")
        if args.measure_home or args.measure_controls:
            cmd.append("--birch-reference")
        if args.birch_profile:
            cmd += ["--birch-profile", args.birch_profile]
        if args.birch_demo:
            cmd.append("--birch-demo")
    if args.drive:
        cmd.append("--drive")
    if args.tour:
        cmd += ["--tour", str(args.tour)]
    if args.trace_binder:
        cmd.append("--trace-binder")
    if args.dalvik != "factory":
        cmd += ["--dalvik", args.dalvik]
    if args.reference:
        cmd += ["--reference", path(args.reference.resolve())]
    return cmd + (["--recipe", path(args.recipe.resolve())] if args.recipe else ["--stock"])


def check_card(args, folder, stream):
    try:
        with stream:
            pack = Download(args.update.resolve(), args.reference)
            media.send_readback(pack, stream, folder / "stop")
    except (BrokenPipeError, InterruptedError):
        pass
    except (OSError, ValueError, KeyError, RuntimeError) as exc:
        with folder.with_suffix(".readback.log").open("x", encoding="utf-8") as out:
            print(str(exc), file=out)


def readback_percent(folder):
    try:
        data = (folder / "readback").read_bytes()
        # A newly appended line can be only partly visible across WSL.
        last = data.rpartition(b"\n")[0].rpartition(b"\n")[-1]
        if last.isdigit() and len(last) <= 3 and int(last) <= 100:
            return int(last)
    except (FileNotFoundError, PermissionError):
        pass
    return 0


def last_fix(folder):
    """Read the last complete line even during a WSL append."""
    try:
        with (folder / "telemetry.jsonl").open("rb") as stream:
            stream.seek(max(0, stream.seek(0, 2) - 1024))
            line = stream.read(1024).rpartition(b"\n")[0].rpartition(b"\n")[-1]
        if line:
            return json.loads(line)
    except (FileNotFoundError, PermissionError, ValueError):
        pass


KEYS = {"Left": live.TUNE_DOWN, "Right": live.TUNE_UP, "Return": live.TUNE_ENTER,
        "Escape": live.BACK, "BackSpace": live.BACK, "Home": live.HOME, "Up": live.LOUDER,
        "Down": live.QUIETER, "bracketleft": live.PREV, "bracketright": live.NEXT,
        "m": live.MODE, "r": live.RADIO, "a": live.MEDIA, "s": live.SILENCE}


class Window:
    def __init__(self, tk, root, folder, process, label, drive=False):
        self.tk, self.root, self.folder, self.process = tk, root, folder, process
        self.start = time.monotonic()
        self.pressed = self.raw = self.modified = None
        self.motion = self.saved = self.last_touch = 0
        self.ended = False
        self.drive = drive
        birch = label.startswith("Birch Home / ")
        root.title("Genesis   /   E543   /   " + label)
        root.resizable(False, False)
        root.configure(bg="#111820")
        root.protocol("WM_DELETE_WINDOW", self.stop)
        bar = tk.Frame(root, bg="#111820", padx=16, pady=11)
        bar.pack(fill="x")
        brand = "GENESIS   /   BIRCH" if birch else "GENESIS   /   G45"
        tk.Label(bar, text=brand, font=("Segoe UI", 12, "bold"),
                 fg="#f6f7fb", bg="#111820").pack(side="left")
        if birch and "Simulated phone" in label:
            tk.Label(bar, text="Preview", font=("Segoe UI", 10), fg="#efcf98",
                     bg="#111820", padx=10).pack(side="left")
        self.clock = tk.Label(bar, font=("Consolas", 10), fg="#c0cbd7", bg="#111820")
        self.clock.pack(side="right")
        self.buttons = []
        for op, text in live.BUTTONS.items():
            if birch and op == live.MENUS:
                text = "Menu"
            b = tk.Button(bar, text=text, state="disabled", padx=10, relief="flat", cursor="hand2",
                          font=("Segoe UI", 10), fg="white", bg="#334352",
                          command=lambda op=op: self.button(op))
            b.pack(side="left", padx=4)
            self.buttons.append(b)
        self.screen = tk.Canvas(root, width=panel.WIDTH, height=panel.HEIGHT, bg="#060a0f",
                                highlightthickness=0, borderwidth=0)
        self.screen.pack()
        self.stage = self.screen.create_text(400, 200, text="Preparing the virtual head unit", fill="white",
                                             font=("Segoe UI", 17))
        self.screen.create_rectangle(220, 242, 580, 248, fill="#263b49", outline="")
        self.progress = self.screen.create_rectangle(220, 242, 220, 248, fill="#90dcd3", outline="")
        self.screen.create_text(400, 279, text="The display will appear as Android starts.",
                                fill="#b5c7d3", font=("Segoe UI", 10))
        self.display = self.screen.create_image(0, 0, anchor="nw")
        self.screen.bind("<ButtonPress-1>", lambda e: self.pointer(live.DOWN, e))
        self.screen.bind("<B1-Motion>", lambda e: self.pointer(live.MOVE, e))
        self.screen.bind("<ButtonRelease-1>", lambda e: self.pointer(live.UP, e))
        root.bind("<FocusOut>", self.release)
        self.front_panel()
        root.bind("<KeyPress>", self.key)
        self.screen.bind("<MouseWheel>", self.knob)
        self.screen.bind("<Button-4>", self.knob)
        self.screen.bind("<Button-5>", self.knob)
        if drive:
            self.drive_bar()
        bar = tk.Frame(root, bg="#111820", padx=14, pady=12)
        bar.pack(fill="x")
        self.status = tk.Label(bar, text="Starting the local lab…", font=("Segoe UI", 10),
                               bg="#111820", fg="#c9d6e5", anchor="w", justify="left", wraplength=422)
        self.status.pack(side="left")
        options = dict(relief="flat", font=("Segoe UI", 10), padx=14, pady=5, cursor="hand2")
        self.end = tk.Button(bar, text="Stop VM", command=self.stop, bg="#334352", fg="white", **options)
        self.end.pack(side="right")
        self.save_button = tk.Button(bar, text="Save frame", command=self.save, bg="#98e6d8",
                                     fg="#101a20", state="disabled", **options)
        self.save_button.pack(side="right", padx=10)
        if sys.platform == "win32":
            tk.Button(bar, text="Open folder", command=lambda: os.startfile(self.folder),
                      bg="#233141", fg="white", **options).pack(side="right")
        self.poll()

    def front_panel(self):
        """Keep the physical shortcuts separate from the factory LCD."""
        tk = self.tk
        for name, controls, color in (("PANEL", live.FRONT, "#253444"), ("WHEEL", live.WHEEL, "#193633")):
            strip = tk.Frame(self.root, bg="#0a1016", padx=8, pady=3)
            strip.pack(fill="x")
            tk.Label(strip, text=name, width=7, bg="#0a1016", fg="#b1c6c0",
                     font=("Segoe UI", 9, "bold")).grid(row=0, column=0)
            for col, (op, label) in enumerate(controls.items(), 1):
                strip.columnconfigure(col, weight=1)
                button = tk.Button(strip, text=label, state="disabled", cursor="hand2",
                                   bg=color, activebackground="#445b72", relief="flat",
                                   fg="#99e6d6" if op == live.AV else "#f6f7fb", activeforeground="white",
                                   font=("Segoe UI", 10, "bold"), padx=4, pady=4,
                                   command=lambda op=op: self.button(op))
                button.grid(row=0, column=col, sticky="ew", padx=2)
                self.buttons.append(button)

    def key(self, event):
        if not event.state & 0x0c and event.keysym in KEYS:
            self.button(KEYS[event.keysym])
            return "break"

    def knob(self, event):
        delta = getattr(event, "delta", 0)
        up = event.num == 4 or (event.num != 5 and delta > 0)
        if event.state & 4:
            self.button(live.LOUDER if up else live.QUIETER)
        else:
            self.button(live.TUNE_UP if up else live.TUNE_DOWN)
        return "break"

    def drive_bar(self):
        tk = self.tk
        bar = tk.Frame(self.root, bg="#1a2835", padx=14, pady=9)
        bar.pack(fill="x")
        tk.Label(bar, text="SIMULATED", font=("Segoe UI", 9, "bold"),
                 fg="#90dcd3", bg="#1a2835").pack(side="left")
        self.instruments = tk.Label(bar, text="Waiting for the Home map", font=("Consolas", 11),
                                    bg="#1a2835", fg="#f6f7fb", padx=12)
        self.instruments.pack(side="left")
        options = dict(relief="flat", padx=14, pady=4, font=("Segoe UI", 10), state="disabled", cursor="hand2")
        self.go = tk.Button(bar, text="Start drive", command=lambda: self.control(b"D"),
                            bg="#98e6d8", fg="#101a20", **options)
        self.go.pack(side="right")
        self.lamps = tk.Button(bar, text="Lights off", command=lambda: self.control(b"0" if self.lit else b"1"),
                               bg="#334352", fg="white", **options)
        self.lamps.pack(side="right", padx=10)
        self.lit = self.driving = False
        self.next_sample = 0

    def control(self, value):
        if self.ended or value not in (b"D", b"0", b"1") or (value == b"D" and self.driving):
            return
        with (self.folder / "controls").open("ab", buffering=0) as stream:
            stream.write(value)
        if value == b"D":
            self.driving = True
            self.go.configure(state="disabled")
        else:
            self.lit = value == b"1"
            self.lamps.configure(text="Lights on" if self.lit else "Lights off")

    def instruments_update(self):
        self.next_sample = time.monotonic() + 0.25
        fix = last_fix(self.folder)
        if not fix or not fix["ready"]:
            return
        if not self.driving:
            self.go.configure(state="normal")
        self.lamps.configure(state="normal")
        self.instruments.configure(text=f'{fix["gear"]}   {fix["mph"]:4.1f} mph   '
                                        f'{fix["course"]:03.0f}°   {fix["phase"]}')

    def pointer(self, op, event):
        if self.ended or self.raw is None or (op == live.DOWN) != (self.pressed is None):
            return
        now = time.monotonic()
        if op == live.MOVE and now - self.motion < 0.018:
            return
        self.motion = now
        self.send(op, max(0, min(panel.WIDTH - 1, event.x)), max(0, min(panel.HEIGHT - 1, event.y)))

    def send(self, op, x, y):
        self.enqueue(live.touch(op, x, y))
        self.pressed = None if op == live.UP else (x, y)

    def button(self, op):
        if (self.pressed is None or op in live.VOLUME_KEYS) and self.raw is not None and not self.ended:
            self.enqueue(live.button(op))

    def enqueue(self, packet):
        self.last_touch = time.monotonic()
        with (self.folder / "touch").open("ab", buffering=0) as stream:
            stream.write(packet)

    def release(self, event=None):
        if self.pressed is not None and not self.ended:
            self.send(live.UP, *self.pressed)

    def save(self):
        if self.raw is None:
            return
        name = "capture-" + secrets.token_hex(4)
        with (self.folder / (name + ".rgb565")).open("xb") as out:
            out.write(self.raw)
        with (self.folder / (name + ".png")).open("xb") as out:
            out.write(panel.png(self.raw))
        self.status.configure(text=f"Saved {name} as PNG and RGB565 in this session.")
        self.saved = time.monotonic()

    def stop(self):
        self.release()
        if not self.ended:
            (self.folder / "stop").touch()
        self.root.destroy()

    def poll(self):
        seconds = int(time.monotonic() - self.start)
        self.clock.configure(text=f"{seconds // 60:02d}:{seconds % 60:02d}   /   800 × 480")
        if self.process.poll() is not None or (self.folder / "closed").exists():
            self.ended = True
            self.status.configure(text=f"VM stopped. See {self.folder.name}.log and .build.log under runs.")
            self.end.configure(text="Close")
            for b in self.buttons:
                b.configure(state="disabled")
            if self.drive:
                self.go.configure(state="disabled")
                self.lamps.configure(state="disabled")
            self.screen.configure(cursor="arrow")
            return
        if self.drive and time.monotonic() >= self.next_sample:
            self.instruments_update()
        frame = self.folder / "screen.rgb565"
        try:
            stamp = frame.stat().st_mtime_ns
            if stamp != self.modified:
                raw = frame.read_bytes()
                if self.raw is not None or raw != bytes(panel.SIZE):
                    pixels = panel.ppm(raw)
                    if self.raw is None:
                        self.photo = self.tk.PhotoImage(data=pixels, format="PPM")
                        self.screen.itemconfigure(self.display, image=self.photo)
                        self.screen.configure(cursor="hand2")
                        self.save_button.configure(state="normal")
                        for b in self.buttons:
                            b.configure(state="normal")
                    else:
                        self.photo.configure(data=pixels, format="PPM")
                    self.raw = raw
                self.modified = stamp
        except (FileNotFoundError, PermissionError):
            pass
        if self.raw is None:
            verified = (self.folder / "verified").exists()
            percent = 100 if verified else readback_percent(self.folder)
            title = f"Reading the virtual card   {percent}%"
            info = "Checking every file against the update manifest."
            if verified:
                title = "Starting Android" if (self.folder / "touch").exists() else "Building the virtual board"
                info = "Card verified. Waiting for the first display frame."
            self.screen.itemconfigure(self.stage, text=title)
            self.screen.coords(self.progress, 220, 242, 220 + 3.6 * percent, 248)
            self.status.configure(text=info)
        elif time.monotonic() - self.saved > 5:
            self.status.configure(text="Scroll to turn the dial. Enter to select. Esc to go back. Audio is silent.")
        active = time.monotonic() - self.last_touch < .3
        self.root.after(100 if self.raw is None else 5 if active else 12, self.poll)


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("update", type=Path, help="stock E543 download directory")
    parser.add_argument("--reference", type=Path, help="independent copy of the release .ver")
    parser.add_argument("--start", choices=("home", "map"), default="home",
                        help="stay on Home (default) or open the full G45 map")
    parser.add_argument("--birch", action="store_true", help="use the optional Birch launcher in this VM boot")
    parser.add_argument("--birch-baseline", action="store_true",
                        help="compare the same Birch build with the earlier service schedule")
    parser.add_argument("--birch-profile", type=preferences.name, help="use a separate local driver profile")
    parser.add_argument("--birch-demo", action="store_true", help="preview simulated cabin and phone data in Birch")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--stock", action="store_true")
    source.add_argument("--recipe", type=Path, help="a checked four-theme experiment")
    parser.add_argument("--seconds", type=int, help="90–7200 excluding verification, default 3600 or tour budget")
    parser.add_argument("--unattended", action="store_true",
                        help="skip Tk, run the selected scenario and wait for its report and exit code")
    parser.add_argument("--measure-home", type=Path, nargs=2, metavar=("HOME", "GRID"),
                        help="time 11 parked menu round trips with private RGB565 reference frames")
    parser.add_argument("--measure-controls", action="store_true",
                        help="check the opening choice, 60 taps and 30 physical shortcuts in Birch")
    parser.add_argument("--dalvik", choices=board.DALVIK, default="factory", help=board.DALVIK_HELP)
    parser.add_argument("--trace-binder", action="store_true",
                        help="record guest Binder dispatch metadata in the private session logs")
    parser.add_argument("--drive", action="store_true",
                        help="add simulated GPS, gear and lights. With --unattended run the drive automatically")
    parser.add_argument("--tour", type=int, choices=range(1, 5), metavar="LAPS",
                        help="drive 1–4 long circuits. With --unattended turn on FM from Home before departure")
    args = parser.parse_args(argv)
    if args.seconds is None:
        args.seconds = (3600, 1650, 2700, 4000, 5000)[args.tour or 0]
    if args.measure_home and (args.tour or args.unattended):
        parser.error("--measure-home runs its own parked test")
    if args.measure_controls and (not args.birch or args.measure_home or args.unattended):
        parser.error("--measure-controls needs its own parked --birch session")
    if args.birch and (args.start != "home" or args.tour):
        parser.error("--birch starts on Home and supports the short drive only")
    if args.birch_baseline and not args.birch:
        parser.error("--birch-baseline requires --birch")
    if (args.birch_profile or args.birch_demo) and (not args.birch or args.measure_home or args.measure_controls):
        parser.error("profiles and demo require --birch without timing options")
    args.drive = args.drive or bool(args.tour or args.measure_home or args.measure_controls)
    if not 90 <= args.seconds <= 7200:
        parser.error("expected 90 to 7200 seconds")
    if (args.drive or args.unattended) and args.start != "home":
        parser.error("--drive and --unattended start on Home")
    return args


def main():
    args = parse_args()
    runs = host.LAB / "runs"
    key = secrets.token_hex(8)
    folder = live.directory(runs, key)
    if not runs.is_dir():
        sys.exit("set up the lab and build the virtual card first")
    required = ["Birch.apk", "jni.h", *(name+".png" for name in board.ART)]
    required.extend(theme+".565" for theme in board.THEMES)
    if args.birch and not all((host.LAB / "home" / f).is_file() for f in required):
        sys.exit("build the private app first using scripts/gen4lab/vm/home/build.py")
    if args.measure_home:
        try:
            refs = response.references(args.measure_home, runs, args.birch)
        except (ValueError, OSError) as exc:
            sys.exit(str(exc))
    cmd = command(args, key)
    if not (args.unattended or args.measure_home or args.measure_controls):
        import tkinter as tk
        root = tk.Tk()
    folder.mkdir(mode=0o700)
    print(f"Private session: {folder}", flush=True)
    flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
    # Use distinct files for WSL's output streams. Compiler diagnostics and
    # the session report otherwise compete for the same Windows file offset.
    with (folder.with_suffix(".log").open("xb") as output,
          folder.with_suffix(".build.log").open("xb") as diagnostics):
        pipe = subprocess.PIPE if sys.platform == "win32" else subprocess.DEVNULL
        process = subprocess.Popen(cmd, stdin=pipe, stdout=output,
                                   stderr=diagnostics, creationflags=flags)
    try:
        if process.stdin is not None:
            threading.Thread(target=check_card, args=(args, folder, process.stdin), daemon=True).start()
        if args.measure_home or args.measure_controls:
            timing = (interaction.measure(folder, process, host.LAB / "home/ForestMedia.565") if args.measure_controls else
                      response.measure(folder, process, refs, args.birch))
            print(json.dumps(timing, indent=2), flush=True)
            result = process.wait()
            return result or (0 if timing["complete"] and (folder / "report.json").is_file() else 3)
        if args.unattended:
            result = process.wait()
            report = folder / "report.json"
            if report.is_file():
                print(report.read_text(encoding="utf-8"))
                if args.tour:
                    try:
                        print("Private drive review:", replay.write(folder))
                    except (OSError, ValueError, KeyError) as exc:
                        print(f"Drive review unavailable: {exc}", file=sys.stderr)
                        return result or 3
            else:
                print("Missing report. Check the private build and read-back logs.", file=sys.stderr)
                return result or 3
            return result
        label = "Edited roads" if args.recipe else "Stock card"
        if args.birch:
            person = args.birch_profile or ("preview" if args.birch_demo else "driver")
            preview = " / Simulated phone and climate" if args.birch_demo else ""
            label = f"Birch Home / {person} / {label}{preview}"
        if args.dalvik != "factory":
            label += " / " + args.dalvik
        Window(tk, root, folder, process, label, args.drive)
        root.mainloop()
    finally:
        if process.poll() is None:
            (folder / "stop").touch()


if __name__ == "__main__":
    sys.exit(main())
