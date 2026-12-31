"""Studio regressions. All binary inputs are constructed in memory."""
import copy
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from firmware import axml_dump
from gen4lab import skins, snapshot
import gen4


def make_skin(theme="SIMPLEWHITE", keys=((b"test", (0, 1)),)):
    header = bytearray(0x260)
    header[:10] = b"REDSKIN#\x01\x0e"
    struct.pack_into("<H", header, 0x24, len(keys))
    struct.pack_into("<H", header, 0x44, 2)
    refs = b"".join(struct.pack(f"<H28s{len(ids)}H", len(ids), key, *ids) for key, ids in keys)
    road = b"\0\xaa\xaa\xaa\x01\x02\x03\x7f" + struct.pack("<f", 2.5)
    road += bytes(4) + b"\x04\x05\x06\xff" + struct.pack("<f", 3) + bytes(16)
    return skins.Skin(theme, bytes(header) + refs + road * 2)


class ExperimentTests(unittest.TestCase):
    def setUp(self):
        self.skin = make_skin()
        self.sources = {self.skin.theme: self.skin}
        self.edit = {"id": 1, "channel": 1, "before": "#040506", "after": "#F90537"}
        self.group = {"theme": self.skin.theme, "sha256": self.skin.sha, "edits": [self.edit]}
        self.recipe = {"format": skins.FORMAT, "themes": [self.group]}
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_exact_delta_and_restoration(self):
        files, (result,) = skins.compile_recipe(self.sources, self.recipe)
        at = 0x260 + 34 + 40 + 16
        self.assertEqual(result["rgbOffsets"], [at])
        self.assertEqual(result["changedBytes"], [at, at + 2])
        self.assertEqual(result["restored"], self.skin.sha)
        self.assertEqual(files[self.skin.name], self.skin.data[:at] + b"\xf9\x05\x37" + self.skin.data[at+3:])

    def test_reordered_ids_match_by_key_and_reference_slot(self):
        other = make_skin("SIMPLENIGHT", ((b"test", (1, 0)),))
        links = {}
        first, second = self.skin.web(links), other.web(links)
        self.assertEqual(first["rows"][0][-1], second["rows"][1][-1])
        self.assertNotEqual(first["rows"][0][-1], second["rows"][0][-1])

    def test_ambiguous_or_missing_references_do_not_enable_edits(self):
        for keys in (((b"same", (0,)), (b"same", (1,))), ((b"a", (1, 1)),), ((b"b", (1,)),)):
            with self.subTest(keys=keys), self.assertRaises(ValueError):
                make_skin(keys=keys)

    def test_no_offset_or_alpha_escape(self):
        for bad in ({"id": -1}, {"id": True}, {"id": 0.5}, {"id": 2}, {"channel": 2},
                    {"channel": False}, {"channel": -1}, {"after": "#333333ee"}, {"after": 6},
                    {"after": "#040506"}, {"before": "#040507"}, {"offset": 42}, {"file": "other"}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.group["edits"] = [dict(self.edit, **bad)]
                skins.compile_recipe(self.sources, self.recipe)

    def test_entire_batch_validated_before_any_writes(self):
        other = make_skin("SIMPLENIGHT")
        self.sources[other.theme] = other
        self.recipe["themes"].append(dict(self.group, theme=other.theme, sha256="wrong"))
        with self.assertRaisesRegex(ValueError, "hash"):
            skins.experiment(self.root, self.sources, self.recipe)
        self.assertFalse(list(self.root.iterdir()))

    def test_duplicates_rejected(self):
        self.recipe["themes"].append(copy.deepcopy(self.group))
        with self.assertRaisesRegex(ValueError, "repeated"):
            skins.compile_recipe(self.sources, self.recipe)
        self.recipe["themes"].pop()
        self.group["edits"].append(self.edit)
        with self.assertRaisesRegex(ValueError, "duplicate"):
            skins.compile_recipe(self.sources, self.recipe)
        duplicate = self.root / "test.json"
        duplicate.write_text('{"format":1,"format":2}')
        with self.assertRaisesRegex(ValueError, "repeated"):
            skins.read_recipe(duplicate)

    def test_check_never_creates_and_stage_never_repairs(self):
        with self.assertRaises(ValueError):
            skins.experiment(self.root, self.sources, self.recipe, check=True)
        self.assertFalse(list(self.root.iterdir()))
        dest, report = skins.experiment(self.root, self.sources, self.recipe)
        saved = skins.read_recipe(dest / "recipe.json")
        self.assertEqual((dest, report), skins.experiment(self.root, self.sources, saved, check=True))
        (dest / self.skin.name).write_bytes(b"damage")
        for check in (True, False):
            with self.assertRaisesRegex(ValueError, "differs"):
                skins.experiment(self.root, self.sources, self.recipe, check=check)
            self.assertEqual((dest / self.skin.name).read_bytes(), b"damage")

    def test_interrupted_write_leaves_no_partial_bundle(self):
        original = Path.open

        def fail_receipt(path, mode="r", *args, **kwargs):
            if path.name == "receipt.json" and mode == "xb":
                raise OSError("interrupted")
            return original(path, mode, *args, **kwargs)

        with patch.object(Path, "open", fail_receipt), self.assertRaisesRegex(OSError, "interrupted"):
            skins.experiment(self.root, self.sources, self.recipe)
        self.assertFalse(list((self.root / "experiments").iterdir()))

    def test_self_contained_html_and_escaping(self):
        doc = snapshot.page({"label": "</script><script>alert(0)</script>"})
        self.assertNotIn("<script>alert", doc)
        self.assertIn(r"\u003c/script>", doc)
        for token in ("/*snapshot*/", "/*studio.js*/", "/*map.js*/", "/*style.css*/"):
            self.assertNotIn(token, doc)

    def test_refuse_to_replace_unrelated_page(self):
        dest = self.root / "index.html"
        dest.write_bytes(b"personal page")
        with patch.object(gen4, "ROOT", self.root), self.assertRaisesRegex(ValueError, "unrelated"):
            gen4.publish_local("new")
        self.assertEqual(dest.read_bytes(), b"personal page")


class ManifestTests(unittest.TestCase):
    def test_only_receiver_filters_count_toward_boot(self):
        nodes = [((), "manifest", {"package": "test"}),
                 (("manifest",), "application", {"persistent": "true"}),
                 (("application",), "activity", {"name": "NotReceiver"}),
                 (("activity", "intent-filter"), "action", {"name": snapshot.BOOT})]
        self.assertEqual(snapshot.inspect_app(nodes)["boot"], [])
        nodes.extend([(("application",), "receiver", {"name": "Startup"}),
                      (("receiver", "intent-filter"), "action", {"name": snapshot.BOOT})])
        app = snapshot.inspect_app(nodes)
        self.assertEqual(app["boot"], ["Startup"])
        self.assertTrue(app["persistent"])

    def test_binary_xml_chunk_lengths(self):
        # A minimal document containing a single <manifest> node.
        string = b"\x08\x08manifest\0\0"
        pool = struct.pack("<HH7I", 1, 28, 32+len(string), 1, 0, 0x100, 32, 0, 0) + string
        start = struct.pack("<HHIIIiiHHHHHH", 0x102, 16, 36, 1, 0, -1, 0, 20, 20, 0, 0, 0, 0)
        end = struct.pack("<HHIIIii", 0x103, 16, 24, 1, 0, -1, 0)
        raw = struct.pack("<HHI", 3, 8, 8+len(pool)+len(start)+len(end)) + pool + start + end
        self.assertEqual(list(axml_dump.nodes(raw)), [((), "manifest", {})])
        bad = bytearray(raw)
        struct.pack_into("<I", bad, 8+len(pool)+4, 0)
        with self.assertRaisesRegex(ValueError, "chunk"):
            list(axml_dump.nodes(bad))


if __name__ == "__main__":
    unittest.main()
