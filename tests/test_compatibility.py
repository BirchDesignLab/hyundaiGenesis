"""Synthetic stock inputs and a local, reversible palette experiment."""
from io import BytesIO
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import zipfile
import zlib

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from gen4lab import compatibility as compat, skins
from test_resources import themed


class PackageTests(unittest.TestCase):
    def test_image_ranges_stay_in_matching_member(self):
        app = b"dey\n036\0" + bytes(32) + b"dex\n"
        props = b"product=test"
        buf = BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("system.img", bytes(5) + app + bytes(3) + props)
        with self.assertRaisesRegex(ValueError, "layout"):
            compat.system_files(buf)
        with patch.multiple(compat, APP=(5, len(app)), PROPS=(8 + len(app), len(props)),
                            IMAGE_SIZE=8 + len(app) + len(props)):
            self.assertEqual(compat.system_files(buf), (app, props))
            with patch.object(compat, "APP", (6, len(app))), self.assertRaisesRegex(ValueError, "app"):
                compat.system_files(buf)

    def test_product_region_and_versions_must_agree(self):
        props = (b"ro.product.name=st_dh_na\nro.product.manufacturer=hyundai\n"
                 b"ro.product.vehicleinfo=DHAS.S4AMC.US\nro.build.product=ST.DH.USA.E543.250408\n"
                 b"ro.build.description=ST.DH.NA.E543.250408\n")
        cfg = (b"CONFIG_PRODUCT_SW_VERSION = ST.DH.NA.E543.250408\r\n"
               b"$ST_DH_NA : 1\r\n$ST_DH_NA : {1,0}\r\n")
        ini = b"SYSTEM=ST.DH.NA.E543.250408"
        legacy = b"SYSTEM_VER : ST.DH.NA.E543.250408"
        compat.check_target(props, cfg, ini, legacy)
        for args in ((props.replace(b"AMC", b"XXX"), cfg, ini, legacy),
                     (props, cfg + b"$ST_DH_NA : 0\n", ini, legacy),
                     (props, cfg, ini + b"\n" + ini, legacy),
                     (props, cfg, ini, legacy.replace(b"E543", b"E540"))):
            with self.assertRaises(ValueError):
                compat.check_target(*args)

    def test_firmware_index_keeps_any_skin_entries_visible(self):
        row = b"/update/sample : ab01\n"
        extra = b"/Data/Res/SKIN/sample.skn : 23cD\n"
        self.assertEqual(compat.index_paths(b"# header\n\n" + row + extra, 4),
                         {"/update/sample", "/Data/Res/SKIN/sample.skn"})
        for bad in (b"", row + row, row + b"bad\n", row.replace(b"ab01", b"xxxx"), row[:-2]):
            with self.assertRaises(ValueError):
                compat.index_paths(bad, 4)

    def test_only_existing_experiment_is_compared(self):
        source = themed(2)
        stocks = {source.theme: source}
        name = f"{skins.SKIN_DIR}/{source.name}"
        pack = SimpleNamespace(entries={name: (len(source.data), zlib.crc32(source.data))})
        recipe = {"format": skins.FORMAT, "themes": [
            {"theme": source.theme, "sha256": source.sha, "edits": [
                {"id": 0, "channel": 0, "before": "#000000", "after": "#010203"}]}]}
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with self.assertRaisesRegex(ValueError, "absent"):
                compat.compare_experiment(pack, root, stocks, recipe, 2)
            self.assertEqual(list(root.iterdir()), [])
            path, _ = skins.experiment(root, stocks, recipe)
            original = {p.name: p.read_bytes() for p in path.iterdir()}
            self.assertEqual(compat.compare_experiment(pack, root, stocks, recipe, 2),
                             [(source.theme, 3, False)])
            with self.assertRaisesRegex(ValueError, "outside"):
                compat.compare_experiment(pack, root, stocks, recipe, 1)
            self.assertEqual(original, {p.name: p.read_bytes() for p in path.iterdir()})

    def test_colour_comparison_counts_collisions_after_truncation(self):
        skin = themed(0)
        edit = {"themes": [{"edits": [{"after": value} for value in
                                      ("#000001", "#000001", "#070707", "#050505")]}]}
        self.assertEqual(compat.palette_counts({"one": skin}, edit, (0, 0, 0)), (3, 3, 1))
        self.assertEqual(compat.palette_counts({"one": skin}, edit, (2, 2, 2)), (1, 2, 1))
