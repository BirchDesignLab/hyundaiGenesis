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
from gen4lab.vm import host, panel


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


def viewer(stock, edited, result, theme):
    """Return a self-contained local comparison. Never embed paths or raw recipe text."""
    if theme not in skins.THEMES:
        raise ValueError("unknown theme")
    template = Path(__file__).with_name("gen4lab") / "vm" / "compare.html"
    page = template.read_text(encoding="utf-8")
    for key, data in (("STOCK", stock), ("EDITED", edited)):
        page = page.replace("{{" + key + "}}", base64.b64encode(panel.png(data)).decode("ascii"))
    for key in ("pixels", "changed", "matched"):
        page = page.replace("{{" + key + "}}", f"{result[key]:,}")
    return page.replace("{{theme}}", theme).replace("{{box}}", ", ".join(map(str, result["box"])))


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
    parser.add_argument("--frames", type=int, nargs=2, default=(3, 3), metavar=("STOCK", "EDITED"))
    parser.add_argument("--box", type=int, nargs=4, default=(80, 75, 800, 410),
                        metavar=("LEFT", "TOP", "RIGHT", "BOTTOM"),
                        help="right and bottom are exclusive, defaults exclude the clock and menu bars")
    args = parser.parse_args()
    try:
        recipe = skins.read_recipe(args.recipe)
        skins.require_fields(recipe, "format themes")
        groups = [g for g in recipe["themes"] if g["theme"] == args.theme]
        if recipe["format"] != skins.FORMAT or len(groups) != 1:
            raise ValueError("expected one matching theme in a studio recipe")
        stock = frame(args.stock, args.frames[0])
        edited = frame(args.edited, args.frames[1])
        result = compare(stock, edited, groups[0]["edits"], args.box)
        if args.check_themes:
            result["matchesByTheme"] = check_themes(stock, edited, recipe, args.box)
        print(json.dumps({"theme": args.theme, "frames": args.frames, **result}, indent=2))
        print("Check that both frames show the same map, scale and camera. Colors alone cannot identify a road.")
        if args.viewer:
            runs = host.LAB / "runs"
            if runs.resolve() != runs or not runs.is_dir():
                raise ValueError("expected a private VM output directory without links")
            page = viewer(stock, edited, result, args.theme)
            with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", suffix=".html",
                                             prefix="compare-", dir=runs, delete=False) as out:
                out.write(page)
                print(f"Private comparison: {out.name}")
    except (KeyError, TypeError, ValueError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
