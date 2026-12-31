"""Read the stock U.S. E543 package and report the limits of its evidence.

No Android or native code runs. A positive result means the evidence matches
this release. Only the car's existing software can decide to install it.
"""
import re
import zipfile
import zlib

from firmware import skn_dump, verify_update
from firmware.dexdump import Dex
from gen4lab import resources
from gen4lab.illumination import methods, require_sites
from gen4lab.skins import SKIN_DIR, THEMES, Skin, experiment, filename, read_recipe
from gen4lab.snapshot import VERSION


# Contiguous files located by matching a separate ext4 extraction byte for byte.
# These ranges are specific to the plain update.zip in this release.
IMAGE_SIZE = 313524224
APP = (44163072, 640792)
PROPS = (167841792, 1818)
VEHICLE = "DHAS.S4AMC.US"
INTERNAL = "ST.DH.NA.E543.250408"
NAV_LIBS = ("libMGDIQType", "libiEngine2", "libredEngine3D", "libredRelay_2", "libvitnavijni_45")


def system_files(archive):
    with zipfile.ZipFile(archive) as package:
        entries = [x for x in package.infolist() if x.filename == "system.img"]
        if len(entries) != 1 or entries[0].file_size != IMAGE_SIZE:
            raise ValueError("unrecognized E543 image layout")
        with package.open("system.img") as image:
            image.seek(APP[0])
            app = image.read(APP[1])
            image.seek(PROPS[0])
            props = image.read(PROPS[1])
    if (not app.startswith(b"dey\n036\0") or app[40:44] != b"dex\n"
            or len(app) != APP[1] or len(props) != PROPS[1]):
        raise ValueError("missing E543 navigation app or product properties")
    return app, props


def check_target(props, config, current, legacy):
    # The product list and target table both contain the model name.
    for data, key, sep, value in (
        (props, "ro.product.name", "=", "st_dh_na"),
        (props, "ro.product.manufacturer", "=", "hyundai"),
        (props, "ro.product.vehicleinfo", "=", VEHICLE),
        (props, "ro.build.product", "=", VERSION),
        (props, "ro.build.description", "=", INTERNAL),
        (config, "CONFIG_PRODUCT_SW_VERSION", "=", INTERNAL),
        (current, "SYSTEM", "=", INTERNAL),
        (legacy, "SYSTEM_VER", ":", INTERNAL),
    ):
        pairs = (line.partition(sep.encode()) for line in data.splitlines())
        values = [val.strip() for field, _, val in pairs if field.strip() == key.encode()]
        if values != [value.encode()]:
            raise ValueError(f"unexpected or ambiguous {key}")
    vendors = re.findall(rb"(?m)^\$ST_DH_NA[ \t]*:[ \t]*(\d+)[ \t]*\r?$", config)
    if vendors != [b"1"]:
        raise ValueError("missing or ambiguous Hyundai ST_DH_NA product entry")


def index_paths(raw, digits):
    """Inventory the named files only. Never resolve paths taken from an index."""
    paths = set()
    for line in raw.decode("ascii").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        path, _, digest = line.partition(" : ")
        if (not path.startswith("/") or path in paths or len(digest) != digits
                or not re.fullmatch("[0-9a-fA-F]+", digest)):
            raise ValueError("malformed or duplicate firmware index entry")
        paths.add(path)
    if not paths:
        raise ValueError("empty firmware index")
    return paths


def check_loader(app):
    """Check the sites on the st_dh_na / Hyundai branch in the stock app."""
    # Offsets are Dalvik code units from the start of each named method.
    sites = {
        "NaviGLThread.run": {"000a": "isSDCardInserted", "0064": "loadNaviLibrary"},
        "ProductInfo.getProductString": {"0000": "Build;->PRODUCT"},
        "ProductInfo.getProductRegion": {
            "0000": ", 2", "0008": "getProductString", "000e": "split",
            "0026": "'na'", "0028": "equalsIgnoreCase", "002e": ", 101"},
        "ProductInfo.isKiaVendor": {"0006": "BuildInfo;->VENDOR", "0011": "HYUNDAI", "0016": ", 0"},
        "NaviLoading.loadNaviLibrary": {
            "0011": "getProductRegion", "0015": ", 101", "0017": "0039",
            "0039": "/data/data/com.mnsoft.navi/BIN/", "0055": ", 100", "0057": "00c6",
            "00ca": ", 104", "00cc": "01bb", "01bb": ", 5",
            **dict(zip(("01bf", "01c4", "01c9", "01ce", "01ff"), map(repr, NAV_LIBS))),
            "01d2": "isKiaVendor", "01d6": "01fe", "0203": "00fa",
            "00fa": "libCheckUpdateNew", "0100": "'stlport_shared'", "011e": "'.so'",
            "013e": "System;->load("},
        "NaviFileUtil.libCheckUpdateNew": {
            "0005": "getExternalExtSDStorageDirectory", "0011": "'/BIN'",
            "001b": "/data/data/com.mnsoft.navi/BIN", "006e": "isKiaVendor", "0072": "00d9",
            "00e2": "/G45/Navi_Version_New.txt", "0108": "'/G45'",
            "011c": "naviVersionCompareInFile", "012f": "copying is not", "01fe": "fileFastCopy"},
        "NaviFileUtil.naviVersionCompareInFile": {
            "00a8": ", 3", "00ab": "Integer;->valueOf", "00cf": ", 3",
            "00d2": "Integer;->valueOf", "00f0": "if-le", "0103": "downgrade"},
    }
    dex = Dex(app)
    require_sites(methods(dex.dump(), sites), sites)
    literal = re.compile(r"\.skn\b|[/\\]skin[/\\]|std4_theme|\.ver\b", re.IGNORECASE)
    return sum(bool(literal.search(s)) for s in dex.strings)


def palette_counts(skins, recipe, shifts):
    """Count edited colours absent from every decoded stock field at a given precision.

    Truncation is a sensitivity check. Camera colour, blending, textures and
    other layers are outside this comparison.
    """
    def quantize(colour):
        return tuple(c >> shift for c, shift in zip(colour, shifts))

    stock = set()
    for skin in skins.values():
        for style in skin.styles:
            for delta in skn_dump.RGBA_OFFSETS.get(style.kind, ()):
                offset = style.offset + delta
                stock.add(quantize(skin.data[offset:offset + 3]))
    edited = {quantize(bytes.fromhex(edit["after"][1:]))
              for group in recipe["themes"] for edit in group["edits"]}
    return len(edited - stock), len(edited), len(stock)


def compare_experiment(pack, root, skins, recipe, texture_count):
    path, records = experiment(root, skins, recipe, check=True)
    results = []
    for record in records:
        name = record["file"]
        theme = next(key for key, skin in skins.items() if skin.name == name)
        changed = (path / name).read_bytes()
        candidate = Skin(theme, changed)
        if candidate.sha != record["result"] or candidate.styles != skins[theme].styles:
            raise ValueError(f"style layout changed for {theme}")
        resources.references(candidate, texture_count)
        matches = (len(changed), zlib.crc32(changed)) == pack.entries[f"{SKIN_DIR}/{name}"]
        results.append((theme, len(record["changedBytes"]), matches))
    return results


def report(pack, root, recipe_path):
    if not verify_update.verify_inventory(*pack.inventory):
        raise ValueError("stock input must match the complete download manifest")
    size = pack.manifest.stat().st_size + sum(n for n, _ in pack.entries.values())
    largest = max(n for n, _ in pack.entries.values())
    print(f"Stock bytes including .ver: {size:,}. Largest payload: {largest:,}.")
    app, props = system_files(pack.files["update/system/update.zip"])
    check_target(props, pack.read("update/update.ini"), pack.read("update/version.ini"),
                 pack.read("update/version.000"))
    print(f"Matched {VEHICLE}, Hyundai st_dh_na, {VERSION} and internal {INTERNAL}.")
    names = {f"{SKIN_DIR}/{filename(t)}" for t in THEMES}
    if names != {p for p in pack.entries if p.lower().endswith(".skn")}:
        raise ValueError("unexpected set of stock skins")
    for index, digits in (("checksum", 128), ("checksum.md5", 32)):
        paths = index_paths(pack.read("update/" + index), digits)
        if any(not p.startswith("/update/") or p[1:] not in pack.entries for p in paths):
            raise ValueError(f"unexpected path in update/{index}")
        print(f"update/{index}: {len(paths)} paths, all under /update/.")
    skins = pack.skins()
    textures = pack.resources(skins)["count"]
    hits = check_loader(app)
    for lib in NAV_LIBS:
        for suffix in (".enc", ".sign"):
            pack.read(f"BIN/G45/{lib}{suffix}")
    print(f"E543 startup matches BIN/G45, {resources.NAV}, {len(NAV_LIBS)} requested libraries.")
    print(f"Skin path or .ver literals in navigation app string table: {hits}.")
    print(f"Stock .ver lists {len(names)} skins sharing {textures} textures.")
    if recipe_path:
        recipe = read_recipe(recipe_path)
        results = compare_experiment(pack, root, skins, recipe, textures)
        for theme, count, matches in results:
            print(f"{theme}: {count} changed bytes, layout and references pass, "
                  f"matches stock .ver: {'yes' if matches else 'no'}")
        for label, shifts in (("RGB888", (0, 0, 0)), ("RGB666", (2, 2, 2)), ("RGB565", (3, 2, 3))):
            unique, count, stock = palette_counts(skins, recipe, shifts)
            print(f"{label}: {unique}/{count} distinct edit colors absent from {stock} stock style colors.")
    print("These offline checks cannot determine the E483 installer decision or behavior on physical media.")
    print("See docs/head-unit-vm.md for the separate G45 rendering results.")
