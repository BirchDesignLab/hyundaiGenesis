"""Synthetic map menu, palette and callback checks. No vehicle inputs required."""
from pathlib import Path
import struct
import sys
import unittest
from unittest.mock import patch
import zlib

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from gen4lab import illumination, map_modes


class MenuTests(unittest.TestCase):
    def test_resource_ranges_are_contiguous(self):
        header = struct.pack("<4s4I", b"GKPG", 1, 1, 3, 0)
        for offset in (91, 92, 93):
            data = header + struct.pack("<64sII", b"R\\test", offset, 3) + b"123"
            if offset == 92:
                self.assertEqual(map_modes.resources(data), {"R/test": b"123"})
            else:
                with self.assertRaises(ValueError):
                    map_modes.resources(data)

    def test_label_offsets_count_utf16_units_including_terminator(self):
        data = struct.pack("<HH32sHH", 1, 4, b"LID_SET_TEST", 1, 3) + "xAé\0".encode("utf-16le")
        self.assertEqual(map_modes.language(data), {"LID_SET_TEST": "Aé"})
        for bad in (data[:2], data[:-1], data[:-2] + b"!x"):
            with self.assertRaises(ValueError):
                map_modes.language(bad)

    def test_layout_uses_position_instead_of_hardcoding_label_order(self):
        data = bytearray(2000)
        data[:4] = b"LIUX"
        for i, key in enumerate(("MOCHA", "MILK", "CAFFE_LATTE")):
            pos = 56 + i * 636
            x = 10 + i * 260
            struct.pack_into("<4H16s", data, pos - 8, x, 202, 212, 224, f"map_st{i+1}".encode())
            struct.pack_into("<4H", data, pos + 308 - 40, x, 160, 212, 26)
            struct.pack_into("<32s", data, pos + 308, ("LID_SET_" + key).encode())
        rows = map_modes.layout(data)
        self.assertEqual(rows[0]["asset"], "map_st1")
        self.assertEqual(rows[0]["labelKey"], "LID_SET_MOCHA")
        data[56 + 308 - 40] += 1
        with self.assertRaises(ValueError):
            map_modes.layout(data)

    def test_sprite_box_and_bounded_inflation(self):
        def sprite(raw, x=1):
            index = struct.pack("<I32s4H64x", 1, b"test", x, 0, 1, 2)
            payload = zlib.compress(raw)
            return index + struct.pack("<4I", 2, 2, 4, len(payload)) + payload
        rgba = bytes(range(16))
        self.assertEqual(list(map_modes.atlas(sprite(rgba), {"test"})),
                         [("test", 1, 2, rgba[4:8] + rgba[12:16])])
        for bad in (sprite(rgba, 2), sprite(rgba[:-1]), sprite(rgba * 1000), sprite(rgba)[:-1]):
            with self.assertRaises(ValueError):
                list(map_modes.atlas(bad, {"test"}))


class PaletteTests(unittest.TestCase):
    def setUp(self):
        self.shared = [[bytes([v+i]*3) for v in (190, 10, 140, 80)] for i in (0, 5, 10)]
        self.rows = [{"colours": ["#" + group[i].hex() for group in self.shared]} for i in (3, 0, 2)]

    def test_blind_assignment_and_independent_scorings(self):
        with patch.object(map_modes, "base_colours", return_value=self.shared):
            result = map_modes.infer(self.rows, {})
        self.assertEqual(result["trials"], 24)
        self.assertEqual(result["night"], "SIMPLENIGHT")
        self.assertEqual(result["dimmer"], 3)
        self.assertEqual(result["error"], 0)
        self.assertEqual([r["theme"] for r in result["choices"]],
                         ["SMARTBROWN", "SIMPLEWHITE", "SIMPLEBROWN"])
        self.assertTrue(all(r["nextError"] > r["error"] for r in result["choices"]))

    def test_distinctness_constraint_cannot_force_a_match(self):
        with patch.object(map_modes, "base_colours", return_value=self.shared):
            with self.assertRaisesRegex(ValueError, "independent"):
                map_modes.infer([self.rows[0], self.rows[1], self.rows[1]], {})

    def test_one_colour_channel_can_veto_the_mapping(self):
        for group in self.shared:
            for i in range(len(group)):
                group[i] = group[i][:2] + b"\x00"
        with patch.object(map_modes, "base_colours", return_value=self.shared):
            with self.assertRaisesRegex(ValueError, "per-channel"):
                map_modes.infer(self.rows, {})


class CallbackTests(unittest.TestCase):
    def test_capture_is_scoped_to_one_method(self):
        target = "Listener.event"
        intro = "  METHOD virtual Ltest/Listener;->event(I)V"
        lines = [intro, "      0000: return-void", "  METHOD virtual Ltest/Listener;->other()V",
                 "      0000: unknown"]
        self.assertEqual(illumination.methods(lines, [target]), {target: ["0000: return-void"]})
        with self.assertRaises(ValueError):
            illumination.methods(lines + lines, [target])
        with self.assertRaises(ValueError):
            illumination.require_sites({target: ["0000: unrelated"]}, {target: {"0000": "required"}})

    def test_synthetic_switch_and_branch(self):
        body = ["0000: packed-switch v5, 0010", "0003: return-void",
                "0004: if-eqz v5, 0003", "0006: const/4 v2, 9",
                "0007: invoke-test {v2, v5}, Test->MessageQueueVROffer()", "000a: return-void",
                "0010: packed-switch-data first=0 targets=[4, 4]"]
        for mode, expected in ((0, None), (1, (9, 1)), (2, None)):
            self.assertEqual(illumination.trace(body, auto=False, cached=2, loading=False, dim=mode),
                             (False, 2, expected))

    def test_unmodelled_instructions_and_loops_stop_analysis(self):
        for instruction in ("unsupported", "goto 0000", "goto 0004"):
            with self.assertRaises(ValueError):
                illumination.trace(["0000: " + instruction], auto=True, cached=1, loading=True, light=True)
