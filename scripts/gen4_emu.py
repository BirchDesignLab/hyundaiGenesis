#!/usr/bin/env python3
"""Run the E543 system skin reader on stock and previously staged files.

Requires PyGhidra and the matching JDK. Nothing is installed on a device.
"""
import argparse
import json
import os
from pathlib import Path
import sys
import tempfile
import zipfile

SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS))

from gen4lab import renderer
from gen4lab.snapshot import Download

ROOT = SCRIPTS.parent / "private" / "gen4"


def report_page(report):
    if report.get("g45Executed") is not False:
        raise ValueError("this page describes system renderer results only")
    template = (SCRIPTS / "gen4lab" / "arm_report.html").read_text(encoding="utf-8")
    payload = json.dumps(report, allow_nan=False, separators=(",", ":")).replace("<", r"\u003c")
    return template.replace("/*report*/", payload)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("update", type=Path, help="stock U.S. 8-inch E543 download")
    parser.add_argument("--reference", type=Path, help="previously saved .ver")
    parser.add_argument("--recipe", type=Path, required=True, help="recipe of an existing experiment")
    parser.add_argument("--ghidra", type=Path, default=os.environ.get("GHIDRA_INSTALL_DIR"),
                        help="Ghidra installation folder, defaults to GHIDRA_INSTALL_DIR")
    parser.add_argument("--save", action="store_true", help="keep new JSON and HTML reports under private/gen4")
    args = parser.parse_args()
    if not args.ghidra or not args.ghidra.is_dir():
        parser.error("supply the installed Ghidra directory")
    if args.update.resolve() in (ROOT, *ROOT.parents):
        parser.error("studio output must be outside the stock download")
    try:
        pack = Download(args.update, args.reference)
        report = renderer.run(pack, ROOT, args.recipe, args.ghidra)
        if args.save:
            with tempfile.NamedTemporaryFile("w", dir=ROOT, prefix="system-renderer-", suffix=".json",
                                             delete=False, encoding="utf-8") as output:
                json.dump(report, output, indent=2)
                output.write("\n")
            page = Path(output.name).with_suffix(".html")
            with page.open("x", encoding="utf-8") as html:
                html.write(report_page(report))
            print(f"Private results: {output.name}\nInteractive report: {page}")
    except (ImportError, OSError, ValueError, KeyError, RuntimeError, zipfile.BadZipFile) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
