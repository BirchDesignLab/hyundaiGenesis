"""Assemble one private offline snapshot from the owner's local files."""
from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path
import zlib

from firmware import axml_dump, rendering, skn_dump, verify_update
from gen4lab import map_modes, resources, roads
from gen4lab.illumination import verify_navigation
from gen4lab.skins import FORMAT, SKIN_DIR, THEMES, Skin, filename, digest


HERE = Path(__file__).resolve().parent
VERSION = "ST.DH.USA.E543.250408"
MAP = "NAM.19.47.47.461.001.3"
BOOT = "android.intent.action.BOOT_COMPLETED"


def inspect_app(nodes):
    components = Counter()
    app = {"boot": [], "actions": [], "persistent": False}
    for parents, tag, attrs in nodes:
        if tag == "manifest":
            app["package"] = attrs["package"]
            app["uid"] = attrs.get("sharedUserId")
        elif tag == "application":
            app["persistent"] = attrs.get("persistent") == "true"
        elif tag in ("activity", "receiver", "service", "provider"):
            components[tag] += 1
            if tag == "receiver":
                receiver = attrs["name"]
        elif tag == "action" and parents[-2:] == ("receiver", "intent-filter"):
            action = attrs["name"]
            app["actions"].append(action)
            if action == BOOT:
                app["boot"].append(receiver)
    if not app.get("package"):
        raise ValueError("missing manifest package")
    app["actions"] = sorted(set(app["actions"]))
    app["components"] = dict(components)
    return app


def inventory_system(system):
    if not system:
        return None
    props = {}
    for line in (system / "build.prop").read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.startswith("#"):
            key, val = line.split("=", 1)
            props[key.strip()] = val.strip()
    if props.get("ro.build.id") != "E543" or props.get("ro.product.model") != "st_dh_na":
        raise ValueError("expected an extracted E543 st_dh_na system")
    apps = []
    for p in sorted((system / "app").glob("*.apk")):
        app = inspect_app(axml_dump.manifest(p))
        odex = p.with_suffix(".odex")
        app.update(name=p.stem, apk=p.stat().st_size, odex=odex.stat().st_size if odex.is_file() else 0)
        apps.append(app)
    if not apps:
        raise ValueError("no APKs in the supplied system/app folder")
    return {"build": props["ro.build.id"], "model": props["ro.product.model"],
            "android": props["ro.build.version.release"], "apps": apps}


class Download:
    def __init__(self, folder, reference=None):
        self.inventory = verify_update.inventory(folder, reference)
        self.manifest, version, self.entries, self.files = self.inventory
        if self.manifest.stem != "2014_16_Genesis_8_in_touch_USA" or version != VERSION:
            raise ValueError("expected the U.S. Genesis 8-inch E543 release")
        if self.read("Data/Nation/NA/Map/SDMODULE.bin").rstrip(b"\0\r\n").decode("ascii") != MAP:
            raise ValueError("unsupported map release")

    def read(self, name):
        if name not in self.entries or name not in self.files:
            raise ValueError(f"missing required input {name}")
        buf = self.files[name].read_bytes()
        if self.entries[name] != (len(buf), zlib.crc32(buf)):
            raise ValueError(f"size or CRC mismatch for {name}")
        return buf

    def skins(self):
        return {name: Skin(name, self.read(f"{SKIN_DIR}/{filename(name)}")) for name in THEMES}

    def resources(self, skins):
        nav = self.read("BIN/G45/Navi_Version_New.txt").decode("ascii").strip()
        return resources.inspect(nav, self.read(f"{SKIN_DIR}/{resources.IMAGE}"), skins)

    def snapshot(self, system, location=None):
        if not verify_update.verify_inventory(*self.inventory):
            raise ValueError("the download must match the complete manifest")
        snapshot = {
            "checked": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "version": VERSION, "map": MAP, "manifest": self.manifest.name,
            "manifestSha": digest(self.manifest.read_bytes()),
            "manifestSize": self.manifest.stat().st_size,
            "nav": resources.NAV,
            "payloads": [[s, length, f"{crc:08x}"] for s, (length, crc) in sorted(self.entries.items())],
            "system": inventory_system(system),
            "geometry": roads.sample(self.files, location),
            "format": FORMAT, "channels": skn_dump.RGBA_OFFSETS, "strides": skn_dump.STYLE_SIZE,
        }
        identities = {}
        skins = self.skins()
        snapshot["resources"] = self.resources(skins)
        snapshot["skins"] = [skin.web(identities) for skin in skins.values()]
        archives = [
            rendering.parse(self.read(f"Data/Nation/NA/STD45/VIT_NA_Rendering_{v}.hafmma"))
            for v in rendering.VARIANTS
        ]
        rows = list(rendering.compare(archives))
        snapshot["junctions"] = rendering.viewer_html(rows)
        menu = map_modes.infer(map_modes.previews(self.read(map_modes.PACKAGE)), skins)
        menu["sharedNights"] = sum(len(images) > 1 for _, images in rows)
        menu["display"] = verify_navigation(system) if system else None
        snapshot["menu"] = menu
        return snapshot, skins


def page(snapshot):
    template = (HERE / "index.html").read_text(encoding="utf-8")
    for name in ("style.css", "map.js", "copy.js", "studio.js", "guide.js"):
        template = template.replace("/*" + name + "*/", (HERE / name).read_text(encoding="utf-8"))
    # Even a manifest label containing HTML cannot end the data script.
    data = json.dumps(snapshot, separators=(",", ":"), allow_nan=False).replace("<", r"\u003c")
    return template.replace("/*snapshot*/", data)
