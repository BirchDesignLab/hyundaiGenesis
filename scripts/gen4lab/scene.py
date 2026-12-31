"""Bind the synthetic town by feature code. Stage reversible RGB-only palettes."""
from gen4lab.features import TYPES, catalog, dictionary, feature_id, read_groups, resolve, road_class
from gen4lab.skins import FORMAT


# Geometry is our own. Assignment of a road class to a named street is illustrative.
# The body and shadow of each road come from the same record.
LAYERS = [
    ("main", "Main avenue", 2, 8, 0),
    ("cross", "Cross streets", 2, 5, 0),
    ("street", "Street grid", 2, 3, 0),
    ("link", "Connector", 2, 1, 0),
    ("side", "Side streets", 2, 2, 0),
    ("sub", "Road names", 7, 0x2100, 0),
    ("ink", "Default labels", 7, 1, 0),
    ("route", "Forward route", 9, 0x11, 1),
    ("ground", "Map background", 1, 0x1411, 0),
    ("block", "Alternate base", 1, 0x1410, 0),
    ("roof", "Roof background", 0, 0x2111, 0),
    ("water", "Water surface", 12, 0x6110, 0),
    ("park", "Green area", 1, 0x7120, 0),
    ("trees", "Tree sample", 1, 0x8250, 0),
]


# Incoming classes 0–8 resolve to six keys in the reference road renderer.
# Column order follows the code list, with shadow colors for codes 2, 3, 5, 8.
ROAD_CODES = (0, 1, 2, 3, 5, 8)
ROAD_PALETTES = {
    "SIMPLEWHITE": ("355D86", "31558C", "7C8894", "788995", "536B7D", "BB5319",
                    "6C7C87", "5E707B", "394F62", "86350F"),
    "SIMPLENIGHT": ("6894C7", "7BA7D3", "5B7182", "5C7587", "8DA9B9", "EFB062",
                    "293E50", "2D475C", "485F70", "915A32"),
    "SIMPLEBROWN": ("315579", "244776", "7D786C", "726D62", "494D52", "9D3F11",
                    "5F574B", "554F46", "36373B", "713312"),
    "SMARTBROWN": ("172D42", "142E52", "51483E", "4F4538", "342F2C", "6A230B",
                   "392F28", "352C23", "201C19", "41180D"),
}

SCENE_COLORS = {
    "ground": ("F6F0E3", "152332"), "block": ("EBE3D4", "1B2C3C"),
    "roof": ("D8CBB8", "2A3B4C"), "water": ("76B8C3", "154459"),
    "park": ("B5CCA4", "1B3937"), "trees": ("739F82", "28554B"),
    "ink": ("263A36", "DFEEE4"), "sub": ("374742", "C6DAE0"),
    "route": ("006D62", "5FE5CE"),
}


def paint(skin, variants, colors, slot=0):
    for variant in variants:
        ident = variant.ids[slot]
        for channel, rgb in colors.items():
            p = skin.styles[ident].field(channel)
            if not skin.data[p + 3]:
                raise ValueError("preset targets a transparent field")
            before = "#" + skin.data[p:p+3].hex().upper()
            if before != "#" + rgb:
                yield dict(id=ident, channel=channel, before=before, after="#" + rgb)


def road_edits(skin, groups):
    tones = ROAD_PALETTES[skin.theme]
    edits = []
    for i, code in enumerate(ROAD_CODES):
        colors = {0: tones[i]}
        if code >= 2:
            colors[1] = tones[i + 4]
        edits.extend(paint(skin, groups[2, code], colors))
    return edits


def luminance(rgb):
    def linear(byte):
        x = byte / 255.0
        return x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4
    r, g, b = rgb
    return 0.2126 * linear(r) + 0.7152 * linear(g) + 0.0722 * linear(b)


def road_contrast(skin, output):
    """Compare opaque pen and map background in the actual compiled files."""
    groups = read_groups(skin)

    def measure(data, a, b):
        values = []
        for ident in (a, b):
            p = skin.styles[ident].field(0)
            if data[p+3] != 255:
                raise ValueError("road comparison requires opaque RGB")
            values.append(luminance(data[p:p+3]) + 0.05)
        return max(values) / min(values)

    for level in range(1, 18):
        base = resolve(groups[1, 0x1411], level).ids[0]
        for code in ROAD_CODES:
            v = resolve(groups[2, code], level)
            if v.low <= level <= v.high:
                ident = v.ids[0]
                yield level, code, measure(skin.data, ident, base), measure(output, ident, base)


def configure(snapshot, skins, *, roads_only=False):
    """Resolve every skin independently. Day/night level ranges can differ."""
    snapshot["startRoads"] = roads_only
    snapshot["layers"] = {name: label for name, label, *_ in LAYERS}
    snapshot["scene"] = {name: [feature_id(kind, code), slot] for name, _, kind, code, slot in LAYERS}
    snapshot["roadMap"] = [road_class(i) for i in range(9)]
    snapshot["types"] = TYPES
    recipe = {"format": FORMAT, "themes": []}
    for model in snapshot["skins"]:
        skin = skins[model["name"]]
        groups = read_groups(skin)
        model["families"] = catalog(groups)
        book = snapshot.setdefault("book", dictionary(groups))
        if book.keys() != model["families"].keys():
            raise ValueError("feature families differ between skins")
        model["roads"] = road_edits(skin, groups)
        edits = list(model["roads"])
        for name, _, kind, code, slot in LAYERS:
            variants = groups[kind, code]
            if any(slot >= len(v.ids) for v in variants):
                raise ValueError(f"missing style slot for {name}")
            if name in SCENE_COLORS:
                color = SCENE_COLORS[name][skin.theme == "SIMPLENIGHT"]
                edits.extend(paint(skin, variants, {0: color}, slot))
        model["example"] = edits
        if roads_only or skin.theme in ("SIMPLEWHITE", "SIMPLENIGHT"):
            changes = model["roads"] if roads_only else edits
            recipe["themes"].append({"theme": skin.theme, "sha256": skin.sha,
                                     "edits": sorted(changes, key=lambda e: (e["id"], e["channel"]))})
    return recipe
