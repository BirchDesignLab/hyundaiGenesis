#!/usr/bin/env python3
"""Count recipe color changes in registered pairs of private VM panel frames."""
import argparse
import base64
from collections import Counter
import json
from pathlib import Path
import struct
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gen4lab import skins
from gen4lab.vm import host, panel, vehicle


LABELS = {"SIMPLEWHITE": "Milk", "SIMPLEBROWN": "Caffé Latte",
          "SMARTBROWN": "Mocha", "SIMPLENIGHT": "Night"}
HOME_BOX = (4, 78, 399, 410)  # Preview above the street banner, excluding the clock.
DRIVE_LABELS = {"start": "Start", "east": "East", "stop": "Stop", "turn": "Turn",
                "south": "South", "finish": "Park", "lamps": "Night", "day": "Day"}


def word(rgb):
    r, g, b = skins.rgb(rgb)
    return ((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3)


def frame(path, index):
    if path.suffix != ".rgb565" or not path.is_file() or not 1 <= index <= 3:
        raise ValueError("expected a VM .rgb565 file and capture number 1, 2 or 3")
    with path.open("rb") as source:
        source.seek((index - 1) * panel.SIZE)
        raw = source.read(panel.SIZE)
    if len(raw) != panel.SIZE:
        raise ValueError(f"capture {index} incomplete or absent in {path.name}")
    return raw


def compare(stock, edited, edits, box):
    if len(stock) != panel.SIZE or len(edited) != panel.SIZE:
        raise ValueError("need two complete 800 x 480 RGB565 frames")
    left, top, right, bottom = box
    if not (0 <= left < right <= panel.WIDTH and 0 <= top < bottom <= panel.HEIGHT):
        raise ValueError("invalid comparison rectangle")
    # Quantization can merge several recipe colors. Count a pixel only once.
    pairs = set()
    for edit in edits:
        skins.require_fields(edit, "id channel before after")
        before, after = word(edit["before"]), word(edit["after"])
        if before != after:
            pairs.add((before, after))
    if not pairs:
        raise ValueError("no distinct RGB565 transitions in this theme")
    pixels = Counter()
    for y in range(top, bottom):
        start, end = 2*(panel.WIDTH*y + left), 2*(panel.WIDTH*y + right)
        fmt = f"<{right-left}H"
        pixels.update(zip(struct.unpack(fmt, stock[start:end]), struct.unpack(fmt, edited[start:end])))
    matches = []
    for a, b in sorted(pairs):
        if pixels[a, b]:
            matches.append({"from565": f"{a:04x}", "to565": f"{b:04x}", "count": pixels[a, b],
                            "destinationInStock": sum(n for (x, _), n in pixels.items() if x == b)})
    return {"box": list(box), "pixels": pixels.total(),
            "changed": sum(n for (a, b), n in pixels.items() if a != b),
            "matched": sum(m["count"] for m in matches), "transitions": matches}


def plate(stock, edited, result, theme, stage=None):
    """Keep capture paths, recipe strings and guest logs out of the HTML."""
    if theme not in LABELS:
        raise ValueError("unknown theme")
    row = {"theme": theme, "label": LABELS[theme], "box": ", ".join(str(int(i)) for i in result["box"])}
    row["home"] = tuple(result["box"]) == HOME_BOX
    if stage is not None:
        if stage not in DRIVE_LABELS or not row["home"]:
            raise ValueError("expected a Home drive capture")
        row.update(drive=True, label=DRIVE_LABELS[stage])
    for key, data in (("stock", stock), ("edited", edited)):
        row[key] = "data:image/png;base64," + base64.b64encode(panel.png(data)).decode("ascii")
    for key in ("pixels", "changed", "matched"):
        row[key] = f"{int(result[key]):,}"
    return row


def gallery(rows):
    template = Path(__file__).with_name("gen4lab") / "vm" / "compare.html"
    return template.read_text(encoding="utf-8").replace("{{panels}}", json.dumps(rows))


def viewer(stock, edited, result, theme):
    return gallery([plate(stock, edited, result, theme)])


def check_themes(stock, edited, recipe, box):
    """Use the other recipe palettes as controls on the very same two frames."""
    scores = {}
    for group in recipe["themes"]:
        name = group["theme"]
        if name not in skins.THEMES or name in scores:
            raise ValueError("unexpected or duplicate control theme")
        scores[name] = compare(stock, edited, group["edits"], box)["matched"]
    if set(scores) != set(skins.THEMES):
        raise ValueError("expected a four-theme recipe for the control comparison")
    return scores


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stock", type=Path)
    parser.add_argument("edited", type=Path)
    parser.add_argument("recipe", type=Path)
    parser.add_argument("--theme", choices=skins.THEMES, default="SIMPLEWHITE")
    parser.add_argument("--viewer", action="store_true", help="save a local comparison slider in the private lab")
    parser.add_argument("--check-themes", action="store_true", help="score all four palettes on these same pixels")
    gallery_mode = parser.add_mutually_exclusive_group()
    gallery_mode.add_argument("--gallery", action="store_true",
                              help="read THEME.rgb565 from each input directory and save a four-theme viewer")
    gallery_mode.add_argument("--drive", action="store_true",
                              help="compare the eight Home captures from two unattended drive directories")
    parser.add_argument("--frames", type=int, nargs=2, metavar=("STOCK", "EDITED"),
                        help="frame indices, 1 for Home captures or 3 for full map probes by default")
    area = parser.add_mutually_exclusive_group()
    area.add_argument("--home", action="store_true", help="compare the map tile on two saved Home screens")
    area.add_argument("--box", type=int, nargs=4, default=(80, 75, 800, 410),
                      metavar=("LEFT", "TOP", "RIGHT", "BOTTOM"),
                      help="right and bottom are exclusive, defaults exclude the clock and menu bars")
    args = parser.parse_args()
    box = HOME_BOX if args.home or args.drive else args.box
    if args.drive:
        pairs = [("SIMPLENIGHT" if s == "lamps" else "SIMPLEWHITE", s, f"drive-{s}.rgb565")
                 for _, s in vehicle.CAPTURES]
    elif args.gallery:
        pairs = [(theme, None, f"{theme}.rgb565") for theme in LABELS]
    else:
        pairs = [(args.theme, None, None)]
    indices = (1, 1) if args.gallery or args.drive else args.frames or ((1, 1) if args.home else (3, 3))
    try:
        recipe = skins.read_recipe(args.recipe)
        skins.require_fields(recipe, "format themes")
        rows = []
        for theme, stage, filename in pairs:
            groups = [g for g in recipe["themes"] if g["theme"] == theme]
            if recipe["format"] != skins.FORMAT or len(groups) != 1:
                raise ValueError("expected one matching theme in a studio recipe")
            stock = frame(args.stock / filename if filename else args.stock, indices[0])
            edited = frame(args.edited / filename if filename else args.edited, indices[1])
            result = compare(stock, edited, groups[0]["edits"], box)
            if stage:
                result["stage"] = stage
            if args.check_themes or filename:
                result["matchesByTheme"] = check_themes(stock, edited, recipe, box)
            print(json.dumps({"theme": theme, "frames": indices, **result}, indent=2))
            if args.viewer or filename:
                rows.append(plate(stock, edited, result, theme, stage))
        print("Check that both frames show the same map, scale and camera. Colors alone cannot identify a road.")
        if rows:
            runs = host.LAB / "runs"
            if runs.resolve() != runs or not runs.is_dir():
                raise ValueError("expected a private VM output directory without links")
            page = gallery(rows)
            with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", suffix=".html",
                                             prefix="compare-", dir=runs, delete=False) as out:
                out.write(page)
                print(f"Private comparison: {out.name}")
    except (KeyError, TypeError, ValueError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
