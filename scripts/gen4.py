#!/usr/bin/env python3
"""Check a stock Gen4 release, build the offline studio or verify a colour experiment."""
import argparse
import os
from pathlib import Path
import struct
import sys
import tempfile
import zipfile

# Keep isolated mode (-I). Import project code relative to this script only.
SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS))

from gen4lab.snapshot import Download, page
from gen4lab.skins import experiment, read_recipe
from gen4lab.scene import configure, road_contrast


ROOT = SCRIPTS.parent / "private" / "gen4"


def publish_local(html):
    ROOT.mkdir(parents=True, exist_ok=True)
    target = ROOT / "index.html"
    if target.exists():
        with target.open("rb") as old:
            if not old.read(128).startswith(b"<!doctype html>\n<!-- Gen4 studio snapshot -->"):
                raise ValueError(f"refusing to replace an unrelated file at {target}")
    with tempfile.NamedTemporaryFile(dir=ROOT, delete=False) as out:
        out.write(html.encode("utf-8"))
    os.replace(out.name, target)
    print(f"Offline studio: {target}")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(required=True, dest="command")
    for cmd in ("build", "stage", "check", "compatibility"):
        sub = commands.add_parser(cmd, help={
            "build": "create a private offline studio snapshot",
            "stage": "create an isolated experiment from a recipe",
            "check": "compare an existing experiment with its recipe",
            "compatibility": "inspect the stock E543 target, G45 startup and optional experiment",
        }[cmd])
        sub.add_argument("update", type=Path, help="folder containing the U.S. E543 .ver file")
        sub.add_argument("--reference", type=Path, help="require a matching saved .ver")
        if cmd == "compatibility":
            sub.add_argument("--recipe", type=Path, help="also compare a previously staged experiment")
        elif cmd == "build":
            sub.add_argument("--system", type=Path, help="optional matching extracted system directory")
            sub.add_argument("--location", type=float, nargs=2, metavar=("LAT", "LON"),
                             help="center the private road sample on decimal degrees (default Chicago)")
            group = sub.add_mutually_exclusive_group()
            group.add_argument("--example", action="store_true", help="also stage the two example palettes")
            group.add_argument("--roads", action="store_true", help="stage only the road palette for all four skins")
        else:
            sub.add_argument("recipe", type=Path, help="JSON change set exported by the studio")
    args = cli.parse_args()
    try:
        if args.update.resolve() in (ROOT, *ROOT.parents):
            raise ValueError("studio output must be outside the update tree")
        pack = Download(args.update, args.reference)
        if args.command == "compatibility":
            from gen4lab.compatibility import report
            report(pack, ROOT, args.recipe)
            return
        if args.command == "build":
            snapshot, skins = pack.snapshot(args.system, args.location)
            resources = snapshot["resources"]
            sample = snapshot["geometry"]
            print(f"Level 7: {sum(map(len, sample['groups']))} road paths, "
                  f"{sample['joined']} shared edge positions, {sample['unmatched']} unmatched")
            print(f"{sum(len(p) for _, _, p in sample['areas'])} polygons, "
                  f"{len({s for group in sample['names'] for s in group if s})} distinct road names")
            recipe = configure(snapshot, skins, roads_only=args.roads)
        else:
            skins, recipe = pack.skins(), read_recipe(args.recipe)
            resources = pack.resources(skins)
        print(f"G45: {len(skins)} skins share {resources['count']} textures, "
              f"{sum(row['slots'] for row in resources['themes'].values())} candidate references in range")
        if args.command == "build":
            publish_local(page(snapshot))
            if not (args.example or args.roads):
                return
        path, records = experiment(ROOT, skins, recipe, check=args.command == "check")
        for r in records:
            print(f"{r['file']}: {r['size']} bytes before and after, {len(r['rgbOffsets'])} RGB fields, "
                  f"{len(r['changedBytes'])} changed bytes, reversal verified")
        if args.command == "build" and args.roads:
            for skin in skins.values():
                cases = list(road_contrast(skin, (path / skin.name).read_bytes()))
                improved = sum(new > old for _, _, old, new in cases)
                print(f"{skin.theme}: {improved}/{len(cases)} pen/background ratios improved, "
                      f"minimum {min(x[2] for x in cases):.2f} -> {min(x[3] for x in cases):.2f}")
        print(f"Verified isolated experiment: {path}")
    except (ValueError, OSError, KeyError, struct.error, IndexError, zipfile.BadZipFile) as err:
        cli.error(str(err))


if __name__ == "__main__":
    main()
