"""Virtual board files for the U.S. E543 system, built only in the private lab."""
import gzip
from pathlib import Path
import re
import struct

from . import preferences


HERE = Path(__file__).resolve().parent
DALVIK = {"factory": "", "interpreter": "dalvik.vm.execution-mode int:fast",
          "jit20": "dalvik.vm.extra-opts -Xjitthreshold:20"}
DALVIK_HELP = ("keep E543 defaults, use the fast interpreter without JIT, "
               "or request earlier compilation at threshold 20 for diagnosis")
HARDWARE = ("alsa.ibox", "gps.ibox", "gralloc.default", "gralloc.imx5x",
            "lights.ibox", "overlay.imx5x")
VIRTUAL_SD = "/devices/a003e00.virtio_mmio/virtio31/block/vdb"


def screen(tree):
    """Reserve the final 8 MiB of the VM's GiB for the RGB565 framebuffer."""
    if (tree.count("/dts-v1/;") != 1 or tree.count("psci {") != 1 or
            "memory@40000000" not in tree or "framebuffer@" in tree):
        raise ValueError("unexpected QEMU virt device tree")
    return tree.replace("/dts-v1/;", "/dts-v1/;\n/memreserve/ 0x7f800000 0x00800000;").replace(
        "psci {", """framebuffer@7f800000 {
        compatible = "simple-framebuffer";
        reg = <0 0x7f800000 0 0x00800000>;
        width = <800>;
        height = <480>;
        stride = <1600>;
        format = "r5g6b5";
        status = "okay";
    };
    psci {""")


def storage(fstab):
    """Give vold the sysfs location of the second virtio device."""
    lines = fstab.splitlines()
    indices = [i for i, line in enumerate(lines)
               if line.split()[:2] == ["dev_mount", "extsd"]]
    if len(indices) != 1:
        raise ValueError("expected one external SD volume")
    i = indices[0]
    if lines[i].split()[2:4] != ["/mnt/extsd", "auto"]:
        raise ValueError("unknown external SD configuration")
    lines[i] = f"dev_mount extsd /mnt/extsd auto {VIRTUAL_SD}"
    return ("\n".join(lines) + "\n").encode("ascii")


def stock_ramdisk(boot):
    if len(boot) < 2048 or boot[:8] != b"ANDROID!" or boot[48:64].rstrip(b"\0") != b"KRNL.E543.250408":
        raise ValueError("expected E543 Android boot container")
    kernel, _, size, _, _, _, _, page = struct.unpack_from("<8I", boot, 8)
    if (kernel, size, page) != (3032984, 149311, 2048):
        raise ValueError("unrecognized E543 boot layout")
    start = page + ((kernel + page - 1) // page) * page
    image = boot[start:start + size]
    if len(image) != size or image[:4] != b"\x27\x05\x19\x56":
        raise ValueError("invalid RAM disk wrapper")
    archive = gzip.decompress(image[64:])
    if len(archive) != 255232 or not archive.startswith(b"070701"):
        raise ValueError("unexpected Android root archive")
    return archive


def entry(name, data, index, mode=0o100644):
    """One SVR4 newc member. Only fixed guest names belong here."""
    if not re.fullmatch(r"[a-zA-Z0-9_!.]+(?:/[a-zA-Z0-9_.]+)*", name) or ".." in name:
        raise ValueError("invalid guest path")
    fields = (index, mode, 0, 0, 1, 0, len(data), 0, 0, 0, 0, len(name) + 1, 0)
    header = b"070701" + b"".join(b"%08x" % n for n in fields) + name.encode() + b"\0"
    return header + bytes(-len(header) % 4) + data + bytes(-len(data) % 4)


THEMES = ("Forest", "Walnut", "Emerald")
ART = tuple(theme + suffix for theme in THEMES
            for suffix in ("Trim", "Cabin")) + ("Gallery",)


def art_size(name):
    if name == "Gallery":
        return 720, 132
    return (700, 400) if name.endswith("Trim") else (800, 480)


def startup_art(folder, profile):
    """Panel-ready landscapes, early screens and the selected instrument sheets."""
    theme = THEMES[preferences.checked(profile)[3]]
    names = {"arrival.565": theme + ("CarPlay.565" if profile[5] else "Media.565"),
             "notice.565": theme + "Notice.565"}
    for name in (*THEMES, theme + "Trim", theme + "Cabin"):
        filename = name + (".565" if name in THEMES else ".rgba")
        names[filename] = filename
    result = []
    for dest, filename in names.items():
        path = folder / filename
        w, h = art_size(path.stem)
        size = w * h * (2 if path.suffix == ".565" else 4)
        if path.resolve() != path or not path.is_file() or path.stat().st_size != size:
            raise ValueError("rebuild the Birch startup art")
        result.append(("birch/" + dest, path.read_bytes(), 0o100444))
    clock = folder / "Clock.alpha"
    if clock.resolve() != clock or not clock.is_file() or clock.stat().st_size != 22 * 14 * 36:
        raise ValueError("rebuild the Birch startup clock")
    result.append(("birch/clock", clock.read_bytes(), 0o100444))
    return result


def home_files(listing, apk, library, images, split, profile, demo, folder):
    """A boot-local view of /system/app. All other apps point at the read-only mount."""
    names = set()
    for row in listing.splitlines():
        if not row.strip() or row == "/0/000000/0/0//0/" or re.fullmatch(r"/\d+/040755/0/0/\.{1,2}//", row):
            continue
        match = re.fullmatch(r"/\d+/100644/0/0/([A-Za-z0-9_]+\.(?:apk|odex|expkg))/\d+/", row)
        if not match or match[1] in names:
            raise ValueError("unexpected E543 app entry")
        names.add(match[1])
    stock = {"Launcher2.apk", "Launcher2.odex"}
    if (not stock <= names or len(names) != 118 or "Birch.apk" in names
            or not apk.startswith(b"PK\x03\x04") or library[:6] != b"\x7fELF\x01\x01"
            or library[16:20] != b"\x03\0\x28\0"):
        raise ValueError("unexpected E543 apps or VM Home build")
    if set(images) != set(ART):
        raise ValueError("rebuild the Birch artwork")
    for name, data in images.items():
        size = art_size(name)
        if (not data.startswith(b"\x89PNG\r\n\x1a\n\0\0\0\rIHDR" + struct.pack(">II", *size))
                or len(data) > 1600000):
            raise ValueError(f"invalid Birch artwork for {name}")
    # The current finish already travels as raw sheets.
    profile = preferences.checked(profile)
    active = THEMES[profile[3]]
    art = [(f"birch/{name}.png", images[name], 0o100644) for name in ART
           if not name.startswith(active)]
    art.append(("birch/profile", profile, 0o100444))
    art.extend(startup_art(folder, profile))
    if demo:
        art.append(("birch/demo", b"", 0o100444))
    if split:
        art.append(("birch/split", b"", 0o100644))
    return [("stockapps", b"", 0o40755), ("labapps", b"", 0o40755), ("birch", b"", 0o40755), *art,
            ("birch.so", library, 0o100755), ("labapps/Birch.apk", apk, 0o100644),
            *((f"labapps/{name}", f"/stockapps/{name}".encode(), 0o120777)
              for name in sorted(names - stock))]


def additions(driver, sink, coldboot, alarm, spi, fstab=None, home=False, gpu=None, touch=None, start="map",
              drive=False, dalvik="factory", trace_binder=False, personal=None, baseline=False):
    """A second initramfs archive. No changes to the vendor init or /system."""
    if start not in ("home", "map") or (start == "home" and touch is None):
        raise ValueError("expected a live Home session or the map probe")
    if drive and (start != "home" or gpu is None or not fstab):
        raise ValueError("the drive needs a live Home board with Mesa and a card")
    if driver[:6] != b"\x7fELF\x01\x01" or driver[16:20] != b"\x03\0\x28\0":
        raise ValueError("expected a 32-bit ARM shared display module")
    files = [("stockhw", b"", 0o40755), ("labhw", b"", 0o40755)]
    services = [("labcan", sink), ("labboot", coldboot), ("labalarm", alarm), ("labspi", spi)]
    if touch is not None:
        services.append(("labtouch", touch))
    for name, binary in services:
        if binary[:6] != driver[:6] or binary[16:20] != b"\x02\0\x28\0":
            raise ValueError("expected a 32-bit ARM guest service")
        files.append((name, binary, 0o100755))
    for name in HARDWARE:
        files.append((f"labhw/{name}.so", f"/stockhw/{name}.so".encode(), 0o120777))
    files.append(("labhw/gralloc.virt.so", driver, 0o100755))
    config = (HERE / "init.virt.rc").read_text(encoding="ascii")
    if personal is not None:
        if start != "home" or gpu is None or not fstab:
            raise ValueError("Birch requires the live Home board with Mesa and a card")
        files.extend(home_files(*personal))
        if not baseline:
            # The factory reader expects a big-endian cache revision after
            # successful extraction of each E543 satellite resource set.
            files.extend([("labcache.sh", (HERE / "labcache.sh").read_bytes(), 0o100444),
                          ("sxm.version", struct.pack(">I", 1606), 0o100444)])
            config += "\n" + (HERE / "birch.rc").read_text(encoding="ascii")
        # Output-only lab device. The host accepts exactly a fixed set of
        # finish, clock, dock and station values. No filesystem passthrough.
        config = config.replace("on boot\n", "on boot\n    mkdir /dev/birch 0755 shell shell\n"
                                             "    chmod 0222 /dev/vport0p7\n")
        config = config.replace("    mount none /system/lib/hw",
                                "    mount none /system/app /stockapps bind\n"
                                "    mount none /labapps /system/app bind\n"
                                "    mount none /system/lib/hw")
    if dalvik not in DALVIK:
        raise ValueError("unknown Dalvik configuration")
    if DALVIK[dalvik]:
        # The stock boot action can start Zygote before the board's boot
        # action. Set the diagnostic mode during the earlier filesystem stage.
        config = config.replace("on fs\n", f"on fs\n    setprop {DALVIK[dalvik]}\n")
    if trace_binder:
        if touch is None:
            raise ValueError("Binder tracing requires a live board")
        files.extend([("labdebug", b"", 0o40700),
                      ("labtrace.sh", (HERE / "labtrace.sh").read_bytes(), 0o100644)])
        config += """
on property:sys.boot_completed=1
    mount debugfs debugfs /labdebug nosuid nodev noexec mode=0700
    start labtrace

service labtrace /system/bin/sh /labtrace.sh
    disabled
    oneshot
    console
"""
    if drive:
        # G45 opens its own serial receiver. Neither Android's location
        # provider nor a privileged app on the system image is needed.
        config = config.replace("on boot\n", """on boot
    chown system gps /dev/hvc1
    chmod 0660 /dev/hvc1
    symlink /dev/hvc1 /dev/ttyGPS1
    chown shell shell /dev/vport0p5
    chmod 0400 /dev/vport0p5
""")
    if gpu is not None:
        if gpu[:6] != driver[:6] or gpu[16:20] != driver[16:20]:
            raise ValueError("expected a 32-bit ARM display driver")
        files.extend([("stockegl", b"", 0o40755), ("labegl", b"", 0o40755),
                      ("labegl/egl.cfg", b"0 0 android\n0 1 lab\n", 0o100644),
                      ("labegl/libGLES_android.so", b"/stockegl/libGLES_android.so", 0o120777),
                      ("labegl/libGLES_lab.so", gpu, 0o100755)])
        config = config.replace("    setprop debug.egl.hw 0",
                                "    chown root inet /dev/vport0p2\n    chmod 0660 /dev/vport0p2\n"
                                "    setprop debug.egl.hw 1")
        config = config.replace("    mount none /system/lib/hw",
                                "    mount none /system/lib/egl /stockegl bind\n"
                                "    mount none /labegl /system/lib/egl bind\n"
                                "    mount none /system/lib/hw")
    if touch is not None:
        files.append(("labbuttons.sh", (HERE / "labbuttons.sh").read_bytes(), 0o100644))
        config = config.replace("on boot\n", """on boot
    chown root graphics /dev/vport0p3
    chmod 0660 /dev/vport0p3
    chown root input /dev/uinput
    chmod 0660 /dev/uinput
    chown root input /dev/input/uinput
    chmod 0660 /dev/input/uinput
""")
        config = config.replace("service labvolume ", """service labtouch /system/bin/sh /labbuttons.sh
    user shell
    group input graphics
    console
    oneshot

service labvolume """)
        config = config.replace("/labcheck.sh\n", f"/labcheck.sh live {start}\n")
    elif home:
        config = config.replace("/labcheck.sh\n", "/labcheck.sh home\n")
    if fstab is None:
        config = config.split("service labvolume ")[0]
        config = config.replace("    mount none /labvold.fstab /system/etc/vold.fstab bind\n", "")
    else:
        files.append(("labvold.fstab", storage(fstab), 0o100644))
        files.append(("labvolume.sh", (HERE / "labvolume.sh").read_bytes(), 0o100644))
    files.extend([("init.virt.rc", config.encode("ascii"), 0o100644),
                  ("labpower.sh", (HERE / "labpower.sh").read_bytes(), 0o100644),
                  ("labcheck.sh", (HERE / "labcheck.sh").read_bytes(), 0o100644),
                  ("TRAILER!!!", b"", 0)])
    return b"".join(entry(name, data, i, mode)
                    for i, (name, data, mode) in enumerate(files, start=1))
