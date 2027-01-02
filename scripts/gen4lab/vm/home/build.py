"""Build the disposable VM's Home declarations and original instrument art."""
import argparse
import os
from pathlib import Path
import shutil
from struct import pack
import subprocess
import sys
import tempfile


HERE = Path(__file__).resolve().parent
OUTPUT = HERE.parents[3] / "private/gen4/arm-lab/home"

if __name__ == "__main__":
    sys.path.insert(0, str(HERE.parents[2]))
from gen4lab.vm import board, preferences


def artwork_sizes(folder):
    """Check every boot selection before replacing any working artwork."""
    sizes = {}
    for i, theme in enumerate(board.THEMES):
        for j, shortcut in enumerate(("Media", "CarPlay")):
            packet = bytearray(preferences.DEFAULT)
            packet[3], packet[5] = i, j
            files = board.startup_art(folder, bytes(packet))
            sizes[theme, shortcut] = sum(len(data) for _, data, _ in files)
    return sizes


def manifest():
    """One fixed API 10 manifest. Request cabin status for the read-only listener."""
    attrs = {"theme": 0x0000, "label": 0x0001, "name": 0x0003, "exported": 0x0010,
             "launchMode": 0x001d, "screenOrientation": 0x001e, "minSdkVersion": 0x020c,
             "versionCode": 0x021b, "targetSdkVersion": 0x0270}
    strings = list(attrs)

    def index(s):
        if s not in strings:
            strings.append(s)
        return strings.index(s)

    def chunk(kind, header, data):
        size = len(header) + 8
        return pack("<HHI", kind, size, size + len(data)) + header + data

    def node(kind, data):
        return chunk(kind, pack("<Ii", 1, -1), data)

    uri = index("http://schemas.android.com/apk/res/android")
    namespace = pack("<ii", index("android"), uri)
    body = bytearray(node(0x100, namespace))

    def element(tag, children=(), **values):
        name = pack("<ii", -1, index(tag))
        data = name + pack("<6H", 20, 20, len(values), 0, 0, 0)
        # Android's style resolver walks attribute IDs in increasing order.
        for key, value in sorted(values.items(), key=lambda item: attrs.get(item[0], -1)):
            if isinstance(value, str):
                kind, value = 3, index(value)
            elif key == "theme":
                kind = 1
            elif isinstance(value, bool):
                kind = 18
            else:
                kind = 16
            # Gingerbread reads the package name as a raw XML string.
            raw = value if kind == 3 else -1
            data += pack("<iiiHBBI", uri if key in attrs else -1, index(key), raw, 8, 0, kind, value)
        body.extend(node(0x102, data))
        for child in children:
            child()
        body.extend(node(0x103, name))

    def intent():
        element("intent-filter", [
            lambda: element("action", name="android.intent.action.MAIN"),
            lambda: element("category", name="android.intent.category.HOME"),
            lambda: element("category", name="android.intent.category.DEFAULT")])

    def app():
        element("application", [
            lambda: element("uses-library", name="com.windriver"),
            lambda: element("activity", [intent], name="com.android.launcher2.Launcher",
                            exported=True, launchMode=2, screenOrientation=0, theme=0x01030007),
            lambda: element("service", name="com.android.launcher2.service.MyService", exported=True)],
            label="Birch Home")

    element("manifest", [lambda: element("uses-sdk", minSdkVersion=10, targetSdkVersion=10),
            lambda: element("uses-permission", name="android.permission.BLUETOOTH"),
            lambda: element("uses-permission", name="com.hkmc.permission.AUTOMOTIVE_STATE"), app],
            package="com.android.launcher", versionCode=1)
    body.extend(node(0x101, namespace))
    offsets, data = bytearray(), bytearray()
    for s in strings:
        offsets.extend(pack("<I", len(data)))
        data.extend(pack("<H", len(s)) + s.encode("utf-16le") + bytes(2))
    data.extend(bytes(-len(data) % 4))
    pool = chunk(1, pack("<5I", len(strings), 0, 0, 28 + len(offsets), 0), offsets + data)
    ids = chunk(0x180, b"", b"".join(pack("<I", 0x01010000 + i) for i in attrs.values()))
    return chunk(3, b"", pool + ids + body)


def build(jdk, ghidra):
    jdk = jdk.resolve()
    base = ghidra.resolve() / "Ghidra"
    jars = []
    for folder, library in (("Features/FileFormats", "dexlib2"), ("Framework/Generic", "guava"),
                            ("Framework/Generic", "failureaccess"), ("Framework/Generic", "bcpkix"),
                            ("Framework/Generic", "bcutil"), ("Framework/Generic", "bcprov")):
        found = list((base / folder / "lib").glob(library + "-*.jar"))
        if len(found) != 1:
            raise ValueError("expected one bundled " + library + " in " + str(base))
        jars.append(str(found[0]))
    if OUTPUT.resolve() != OUTPUT:
        raise ValueError("linked lab directory")
    OUTPUT.mkdir(mode=0o700, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=OUTPUT) as temp:
        java = jdk / "bin" / ("java.exe" if os.name == "nt" else "java")
        (Path(temp) / "AndroidManifest.xml").write_bytes(manifest())
        subprocess.run([java, "-Djava.awt.headless=true", HERE / "Scenery.java", "."], cwd=temp, check=True)
        sizes = artwork_sizes(Path(temp))
        subprocess.run([java, "-cp", os.pathsep.join(jars), HERE / "Bridge.java"], cwd=temp, check=True)
        pkg = Path(temp) / "Birch.apk"
        shutil.copyfile(jdk / "include/jni.h", OUTPUT / "jni.h")
        for ext in ("*.gz", "*.alpha"):
            for image in Path(temp).glob(ext):
                image.replace(OUTPUT / image.name)
        pkg.replace(OUTPUT / pkg.name)
    print("VM Home declarations and instrument art:", OUTPUT)
    print(f"Decoded Android artwork holds {sum(board.ART.values()):,} bytes of pixels.")
    for (theme, shortcut), size in sizes.items():
        print(f"{theme} / {shortcut} packs {size:,} bytes of artwork.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jdk", type=Path, required=True)
    parser.add_argument("--ghidra", type=Path, required=True)
    args = parser.parse_args()
    build(args.jdk, args.ghidra)
