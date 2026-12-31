"""All keys, record layouts and color samples here are synthetic."""
from pathlib import Path
import struct
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from gen4lab import features, scene, skins


def sample_key(kind, code, number, lo, hi, count=1, tag=None):
    return struct.pack("<BBHH14xBB6x", number, kind if tag is None else tag, code, count, lo, hi)


def make_sample(keys, name="SIMPLEWHITE"):
    header = bytearray(0x260)
    header[:10] = b"REDSKIN#\x01\x0e"
    values = []
    refs = []
    for kind in (1, 2):
        rows = [body for t, body in keys if kind == t]
        struct.pack_into("<H", header, 0x20 + 2*kind, len(rows))
        struct.pack_into("<H", header, 0x40 + 2*kind, len(rows))
        for body in rows:
            refs.append(struct.pack("<H28sH", 1, body, len(values)))
            record = bytearray(28 if kind == 1 else 40)
            record[4:8] = b"\xf0\xf0\xf0\xff" if name != "SIMPLENIGHT" else b"\x08\x09\x0a\xff"
            if kind == 2 and struct.unpack_from("<H", body, 2)[0] >= 2:
                record[16:20] = b"\x22\x33\x44\xff"
            values.append(record)
    return skins.Skin(name, bytes(header) + b"".join(refs) + b"".join(values))


def roads(name):
    keys = [(1, sample_key(1, 0x1411, 1, 5, 17))]
    for code in range(10):
        ranges = {2: ((14, 14), (15, 17)) if name == "SIMPLENIGHT" else ((14, 16), (17, 17)),
                  5: ((13, 17), (1, 12)), 8: ((13, 17), (6, 12), (1, 5))}.get(code, ((1, 17),))
        for i, (low, high) in reversed(list(enumerate(ranges, 1))):
            keys.append((2, sample_key(2, code, i, low, high)))
    return make_sample(keys, name)


class FeatureTests(unittest.TestCase):
    def test_inclusive_ranges_and_fallback_by_variant_not_row(self):
        group = features.read_groups(roads("SIMPLEWHITE"))[2, 8]
        self.assertEqual([features.resolve(group, n).number for n in (0, 1, 5, 6, 12, 13, 17, 18)],
                         [1, 3, 3, 2, 2, 1, 1, 1])
        self.assertGreater(group[0].ids[0], group[2].ids[0])

    def test_day_and_night_choose_independently(self):
        for name in skins.THEMES:
            group = features.read_groups(roads(name))[2, 2]
            self.assertEqual(features.resolve(group, 15).number, 2 if name == "SIMPLENIGHT" else 1)

    def test_type_is_part_of_identity(self):
        data = make_sample([(1, sample_key(1, 8, 1, 1, 17)), (2, sample_key(2, 8, 1, 1, 17))])
        self.assertEqual(set(features.catalog(features.read_groups(data))), {"1/0008", "2/0008"})
        self.assertEqual(features.describe(1, 0x6110)[1], "Palette")
        self.assertEqual(features.describe(12, 0x6110)[1], "E543 lookup")
        self.assertEqual(features.describe(1, 0x999)[0], "Clear color")

    def test_reject_malformed_variants(self):
        first = sample_key(2, 3, 1, 8, 15)
        for second in [sample_key(2, 3, 2, 15, 17), sample_key(2, 3, 2, 17, 16),
                       sample_key(2, 3, 3, 16, 17), sample_key(2, 3, 1, 16, 17),
                       sample_key(2, 3, 2, 16, 17, count=2), sample_key(2, 3, 2, 16, 17, tag=1)]:
            with self.subTest(second=second), self.assertRaises(ValueError):
                features.read_groups(make_sample([(2, first), (2, second)]))

    def test_road_inputs_and_unresolved_keys(self):
        self.assertEqual([features.road_class(n) for n in range(11)], [0, 1, 2, 3, 5, 5, 5, 8, 8, 9, 10])
        self.assertEqual(set(scene.ROAD_CODES), {features.road_class(i) for i in range(9)})
        self.assertEqual(features.describe(2, 0xcccc)[1], "Type only")

    def test_palette_coverage_and_round_trip(self):
        for name in skins.THEMES:
            sample = roads(name)
            groups = features.read_groups(sample)
            edits = scene.road_edits(sample, groups)
            self.assertEqual(len(edits), 18)
            edited, check = skins.compile_theme(sample, {"sha256": sample.sha, "edits": edits})
            expected = {sample.styles[v.ids[0]].field(c)
                        for k in (0, 1, 2, 3, 5, 8) for v in groups[2, k] for c in range(1 if k < 2 else 2)}
            self.assertEqual(set(check["rgbOffsets"]), expected)
            self.assertEqual(check["restored"], sample.sha)
            ratios = list(scene.road_contrast(sample, edited))
            self.assertEqual(len(ratios), 89)
            self.assertTrue(all(after > before for _, _, before, after in ratios))
            self.assertAlmostEqual(scene.luminance(b"\xff\xff\xff"), 1)

    def test_reject_hidden_shadow_instead_of_changing_alpha(self):
        skin = roads("SIMPLEWHITE")
        groups = features.read_groups(skin)
        data = bytearray(skin.data)
        data[skin.styles[groups[2, 8][0].ids[0]].field(1)+3] = 0
        with self.assertRaisesRegex(ValueError, "transparent"):
            scene.road_edits(skins.Skin(skin.theme, bytes(data)), groups)
