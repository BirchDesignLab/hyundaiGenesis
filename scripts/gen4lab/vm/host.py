"""Run the local ARM guest under Bubblewrap, without privileged host devices."""
from contextlib import contextmanager, nullcontext
import gzip
import os
from pathlib import Path
import socket
import subprocess
import threading
import time

from . import board, live


ROOT = board.HERE.parents[2]
LAB = ROOT / "private/gen4/arm-lab"
KERNEL = LAB / "kernel/arm-3.18"
QEMU = LAB / "vm/usr/bin/qemu-system-arm"
MACHINE = ["-machine", "virt", "-cpu", "cortex-a15", "-m", "1024", "-smp", "4"]
HEADLESS = ["-no-user-config", "-nodefaults", "-display", "none", "-nic", "none", "-monitor", "none"]
LIBS = "/vm/usr/lib/x86_64-linux-gnu:/vm/lib/x86_64-linux-gnu"


def tools_env():
    return dict(os.environ, LD_LIBRARY_PATH=LIBS.replace("/vm/", f"{LAB}/vm/"))


def device_tree(run):
    env = tools_env()
    dtc = LAB / "vm/usr/bin/dtc"
    subprocess.run([QEMU, *HEADLESS, *MACHINE, "-machine", "dumpdtb=base.dtb",
                    "-serial", "none"], cwd=run, env=env, check=True)
    source = subprocess.check_output([dtc, "-q", "-I", "dtb", "-O", "dts", "base.dtb"],
                                     cwd=run, env=env, text=True)
    subprocess.run([dtc, "-q", "-I", "dts", "-O", "dtb", "-o", "screen.dtb"],
                   cwd=run, env=env, text=True, input=board.screen(source), check=True)


def peripherals(run, mesa, interactive=False, drive=False, profile=None, split=False, demo=False):
    # Only ABI dependencies from this exact system.img are used for linking.
    libraries = ["libdl.so", "libc.so", "liblog.so"]
    if mesa:
        libraries.append("libandroid.so")
    if profile:
        libraries.extend(("libjnigraphics.so", "libz.so"))
    for name in libraries:
        subprocess.run(["debugfs", "-R", f"dump /lib/{name} {name}", "system.img"],
                       cwd=run, check=True)
        if not (run / name).is_file():
            raise ValueError(f"missing {name} in E543")
    build = LAB / "build/usr"
    env = dict(os.environ, PATH=f"{build}/bin:{os.environ['PATH']}",
               LD_LIBRARY_PATH=f"{build}/lib/x86_64-linux-gnu:{build}/lib")
    cc = [
        build / "bin/arm-linux-gnueabi-gcc-11", "-Wall", "-Wextra", "-Werror",
        "-mfloat-abi=softfp", "-march=armv7-a", "-mfpu=vfpv3-d16", "-O2", "-nostdlib",
        "-ffreestanding", "-Wl,--hash-style=sysv,--no-undefined",
    ]
    art = ["-DBIRCH_ART", "-lz"] if profile else []
    subprocess.run([*cc, "-fPIC", "-shared", "-Wl,-soname,gralloc.virt.so",
                    "-o", "gralloc.virt.so", board.HERE / "gralloc.c", "-L.", "-ldl", "-lc", "-llog", *art],
                   env=env, cwd=run, check=True)
    services = [("labcan", "can_sink.c"), ("labboot", "coldboot.c"),
                ("labalarm", "alarm.c"), ("labspi", "spi_sink.c")]
    if interactive:
        services.append(("labtouch", "touch.c"))
    for name, source in services:
        flags = ["-DLAB_PANEL"] if name == "labboot" and interactive else []
        if name == "labboot" and drive:
            flags.append("-DLAB_DRIVE")
        subprocess.run([*cc, *flags, "-fno-pie", "-no-pie", "-Wl,-dynamic-linker,/system/bin/linker,-rpath-link,.",
                        "-o", name, board.HERE / source, "-L.", "-lc", *(art if name == "labtouch" else [])],
                       env=env, cwd=run, check=True)
    gpu = None
    if mesa:
        from .mesa import batch_header, scalar_wrappers
        (run / "gl_batch.inc").write_text(batch_header(), encoding="ascii")
        (run / "gl_calls.inc").write_text("\n".join(scalar_wrappers()) + "\n", encoding="ascii")
        subprocess.run([*cc, "-fPIC", "-shared", "-I.", "-Wl,-soname,libGLES_lab.so", "-o", "libGLES_lab.so",
                        board.HERE / "egl.c", "-L.", "-lc", "-llog", "-landroid"], env=env, cwd=run, check=True)
        gpu = (run / "libGLES_lab.so").read_bytes()
    personal = None
    if profile:
        home = LAB / "home"
        listing = subprocess.check_output(["debugfs", "-R", "ls -p /app", "system.img"], cwd=run, text=True)
        # Only the portable JNI declarations are needed from the host JDK.
        # The target uses ARM32 Bionic, not Windows' jni_md.h or host libc.
        (run / "jni_md.h").write_text(
            "#define JNIEXPORT\n#define JNIIMPORT\n#define JNICALL\n"
            "typedef int jint; typedef long long jlong; typedef signed char jbyte;\n", encoding="ascii")
        (run / "stdio.h").touch()
        (run / "stdarg.h").write_text("typedef __builtin_va_list va_list;\n", encoding="ascii")
        subprocess.run([*cc, "-fPIC", "-shared", "-I.", "-I", home, "-Wl,-soname,birch.so",
                        "-o", "birch.so", board.HERE / "home/home.c", "-L.", "-lc", "-llog", "-landroid",
                        "-ljnigraphics", "-lz"],
                       env=env, cwd=run, check=True)
        personal = (listing, (home / "Birch.apk").read_bytes(), (run / "birch.so").read_bytes(),
                    split, profile.current, demo, home)
    return dict(driver=(run / "gralloc.virt.so").read_bytes(), sink=(run / "labcan").read_bytes(),
                coldboot=(run / "labboot").read_bytes(), alarm=(run / "labalarm").read_bytes(),
                spi=(run / "labspi").read_bytes(), gpu=gpu, personal=personal,
                touch=(run / "labtouch").read_bytes() if interactive else None)


def command(run, card, edited=False, panel_fd=None, gpu_fd=None):
    # No physical disk, writable share, monitor, USB or interactive console.
    cmd = [LAB / "tools/bwrap", "--unshare-all", "--die-with-parent", "--new-session",
           "--cap-drop", "ALL", "--clearenv", "--ro-bind", "/usr/lib", "/usr/lib",
           "--symlink", "usr/lib", "/lib", "--ro-bind", "/usr/lib64", "/usr/lib64",
           "--symlink", "usr/lib64", "/lib64", "--ro-bind", LAB / "vm", "/vm",
           "--ro-bind", KERNEL, "/kernel", "--ro-bind", run / "boot.cpio", "/ramdisk",
           "--ro-bind", run / "screen.dtb", "/screen.dtb",
           "--ro-bind", run / "system.img", "/system.img"]
    if edited:
        if card is None:
            raise ValueError("missing stock parent for virtual edits")
        cmd += ["--ro-bind", run / "styles.qcow2", "/styles.qcow2"]
    if card is not None:
        if (not card.is_file() or card.resolve() != card or card.parent != LAB / "media"
                or card.stat().st_size != 32_000_000_000):
            raise ValueError("expected a private 32 GB virtual card file")
        cmd += ["--ro-bind", card, "/card.img"]
    cmd += ["--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp", "--setenv",
            "LD_LIBRARY_PATH", LIBS, "--chdir", "/", "/vm/usr/bin/qemu-system-arm",
            "-L", "/vm/usr/share/qemu", *HEADLESS, *MACHINE, "-accel", "tcg",
            "-serial", "stdio", "-trace", "enable=virtio_blk_handle_read",
            "-no-reboot", "-kernel", "/kernel", "-initrd", "/ramdisk",
            "-dtb", "/screen.dtb", "-append",
            "console=ttyAMA0 androidboot.console=ttyAMA0 androidboot.hardware=virt "
            "androidboot.media=virt loglevel=7 panic=0 mem=1016M qemu=1"]
    # On QEMU 6.2 virt, the first added device takes the higher MMIO slot.
    # Linux enumerates in reverse order, so /system always gets vda.
    if card is not None:
        cmd += ["-blockdev", "driver=raw,file.driver=file,file.filename=/card.img,"
                "read-only=on,node-name=base"]
        if edited:
            cmd += ["-blockdev", "driver=qcow2,file.driver=file,file.filename=/styles.qcow2,"
                    "backing=base,read-only=on,node-name=edited"]
        cmd += ["-device", "virtio-blk-device,drive=" + ("edited" if edited else "base")]
    cmd += ["-drive", "file=/system.img,format=raw,if=none,readonly=on,id=system",
            "-device", "virtio-blk-device,drive=system",
            "-chardev", "null,id=micom",
            "-device", "virtio-serial-device,id=boardserial,bus=virtio-mmio-bus.0",
            "-device", "virtconsole,bus=boardserial.0,nr=0,chardev=micom",
            "-chardev", "null,id=panel" if panel_fd is None else f"file,id=panel,path=/proc/self/fd/{panel_fd}",
            "-device", "virtserialport,bus=boardserial.0,nr=1,chardev=panel,name=panel"]
    if gpu_fd is not None:
        cmd += ["-chardev", f"socket,id=gpu,fd={gpu_fd}",
                "-device", "virtserialport,bus=boardserial.0,nr=2,chardev=gpu,name=gpu"]
    return cmd


def mesa_command():
    return [LAB / "tools/bwrap", "--unshare-all", "--new-session", "--die-with-parent",
            "--cap-drop", "ALL", "--clearenv", "--ro-bind", "/usr/lib", "/usr/lib",
            "--symlink", "usr/lib", "/lib", "--ro-bind", "/usr/lib64", "/usr/lib64",
            "--symlink", "usr/lib64", "/lib64", "--ro-bind", "/usr/share/glvnd", "/usr/share/glvnd",
            "--ro-bind", "/usr/bin/python3.10", "/usr/bin/python3.10",
            "--ro-bind", board.HERE / "mesa.py", "/mesa.py", "--dev", "/dev", "--proc", "/proc",
            "--tmpfs", "/tmp", "--setenv", "LIBGL_ALWAYS_SOFTWARE", "1",
            "--setenv", "EGL_PLATFORM", "surfaceless", "--setenv", "MESA_SHADER_CACHE_DISABLE", "true",
            "--setenv", "LP_NUM_THREADS", "2", "--chdir", "/", "/usr/bin/python3.10", "-I", "/mesa.py"]


@contextmanager
def graphics(log, enabled):
    if not enabled:
        yield None
        return
    # Neither process has a NIC, a real GPU or a shared writable directory.
    vm, backend = socket.socketpair()
    with vm, backend, log.with_suffix(".mesa").open("xb") as diagnostics:
        with subprocess.Popen(mesa_command(), stdin=backend, stdout=backend, stderr=diagnostics) as worker:
            backend.close()
            try:
                yield vm.fileno()
            finally:
                vm.close()
                try:
                    worker.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    worker.kill()
        if worker.returncode:
            raise RuntimeError("Mesa worker failed, inspect the private .mesa file")


@contextmanager
def log_pipe(path, observe=None):
    """Keep emulated UART writes off the Windows filesystem hot path."""
    errors = []
    sink = gzip.open(path, "xb", compresslevel=1) if path.suffix == ".gz" else path.open("xb", buffering=8192)
    with sink as target:
        reader, writer = os.pipe()

        def drain():
            try:
                with os.fdopen(reader, "rb", buffering=0) as source:
                    while chunk := source.read(65536):
                        target.write(chunk)
                        if observe:
                            observe(chunk)
            except OSError as exc:
                errors.append(exc)

        with os.fdopen(writer, "wb", buffering=0) as stream:
            pump = threading.Thread(target=drain)
            pump.start()
            try:
                yield stream
            finally:
                stream.close()
                pump.join()
        if errors:
            raise errors[0]


def boot(run, ramdisk, card, log, seconds, edited=False, home=False, mesa=False, session=None,
         start="map", clock_offset=None, drive=None, dalvik="factory", trace_binder=False,
         profile=None, split=False, demo=False, timeline=None, baseline=False):
    device_tree(run)
    devices = peripherals(run, mesa, session is not None, drive is not None, profile, split, demo)
    fstab = None
    if card is not None:
        fstab = subprocess.check_output(["debugfs", "-R", "cat /etc/vold.fstab", "system.img"],
                                         cwd=run, text=True)
    extra = board.additions(**devices, fstab=fstab, home=home, start=start, drive=drive is not None,
                            dalvik=dalvik, trace_binder=trace_binder, baseline=baseline)
    (run / "boot.cpio").write_bytes(ramdisk + extra)
    trace = log_pipe(log.with_suffix(".binder.gz")) if trace_binder else nullcontext()

    def observe(chunk):
        if timeline is not None:
            timeline.observe(chunk, time.monotonic())
        if drive:
            drive.observe(chunk)

    with (log_pipe(log, observe) as output, log_pipe(log.with_suffix(".reads")) as reads,
          trace as binder, (profile.output() if profile else nullcontext()) as settings,
          log.with_suffix(".rgb565").open("xb") as panel, graphics(log, mesa) as gpu_fd):
        fd = panel.fileno()
        args = command(run, card, edited, fd, gpu_fd)
        fds = [fd]
        if gpu_fd is not None:
            fds.append(gpu_fd)
        if binder is not None:
            fds.append(binder.fileno())
            args += ["-chardev", f"file,id=trace,path=/proc/self/fd/{binder.fileno()}",
                     "-device", "virtserialport,bus=boardserial.0,nr=6,chardev=trace,name=trace"]
        if settings is not None:
            fds.append(settings)
            args += ["-chardev", f"file,id=profile,path=/proc/self/fd/{settings}",
                     "-device", "virtserialport,bus=boardserial.0,nr=7,chardev=profile,name=profile"]
        if clock_offset is not None or drive is not None:
            # WSL's wall clock can lag the desktop. Seed only QEMU's virtual RTC.
            epoch = int(time.time() + (clock_offset or 0))
            if drive is not None:
                drive.clock.seed(time.monotonic(), epoch)
            args += ["-rtc", "base=" + time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(epoch))]
        timed = ["timeout", "-k", "2", str(seconds), *args]
        options = dict(stdin=subprocess.DEVNULL, stdout=output, stderr=reads,
                       pass_fds=tuple(fds))
        if session is None:
            outcome = subprocess.run(timed, **options)
        else:
            folder = live.directory(LAB / "runs", session)
            outcome = live.run(folder, timed, drive=drive, timeline=timeline, **options)
            if (folder / "stop").exists() and outcome.returncode in (-15, 143):
                return False
    if outcome.returncode not in (0, 124):
        raise RuntimeError(f"VM exit {outcome.returncode}, inspect {log} and the accompanying .reads file")
    return outcome.returncode == 124
