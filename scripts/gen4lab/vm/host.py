"""Run the local ARM guest under Bubblewrap, without privileged host devices."""
import os
from pathlib import Path
import subprocess

from . import board


ROOT = board.HERE.parents[2]
LAB = ROOT / "private/gen4/arm-lab"
KERNEL = LAB / "kernel/arm-3.18"
QEMU = LAB / "vm/usr/bin/qemu-system-arm"
MACHINE = ["-machine", "virt", "-cpu", "cortex-a15", "-m", "1024", "-smp", "2"]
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


def display(run):
    # Only ABI dependencies from this exact system.img are used for linking.
    for name in ("libdl.so", "libc.so", "liblog.so"):
        subprocess.run(["debugfs", "-R", f"dump /lib/{name} {name}", "system.img"],
                       cwd=run, check=True)
        if not (run / name).is_file():
            raise ValueError(f"missing {name} in E543")
    build = LAB / "build/usr"
    env = dict(os.environ, PATH=f"{build}/bin:{os.environ['PATH']}",
               LD_LIBRARY_PATH=f"{build}/lib/x86_64-linux-gnu:{build}/lib")
    subprocess.run([
        build / "bin/arm-linux-gnueabi-gcc-11", "-Wall", "-Wextra", "-Werror",
        "-mfloat-abi=softfp", "-march=armv7-a", "-mfpu=vfpv3-d16", "-O2", "-nostdlib",
        "-fPIC", "-ffreestanding", "-shared", "-Wl,--hash-style=sysv,-soname,gralloc.virt.so,--no-undefined",
        "-o", "gralloc.virt.so", board.HERE / "gralloc.c", "-L.", "-ldl", "-lc", "-llog",
    ], env=env, cwd=run, check=True)
    return (run / "gralloc.virt.so").read_bytes()


def command(run, card, edited=False):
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
    return [*cmd, "-drive", "file=/system.img,format=raw,if=none,readonly=on,id=system",
            "-device", "virtio-blk-device,drive=system"]


def boot(run, ramdisk, card, log, seconds, edited=False, home=False):
    device_tree(run)
    driver = display(run)
    fstab = None
    if card is not None:
        fstab = subprocess.check_output(["debugfs", "-R", "cat /etc/vold.fstab", "system.img"],
                                         cwd=run, text=True)
    (run / "boot.cpio").write_bytes(ramdisk + board.additions(driver, fstab, home))
    with log.open("xb") as output, log.with_suffix(".reads").open("xb") as reads:
        outcome = subprocess.run(["timeout", "-k", "2", str(seconds), *command(run, card, edited)],
                                 stdin=subprocess.DEVNULL, stdout=output, stderr=reads)
    if outcome.returncode not in (0, 124):
        raise RuntimeError(f"VM exit {outcome.returncode}, inspect {log} and the accompanying .reads file")
    return outcome.returncode == 124
