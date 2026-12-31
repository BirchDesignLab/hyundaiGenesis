"""Synthetic guest memory only. No Ghidra, firmware or data files required."""
from pathlib import Path
import struct
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import gen4_emu
from gen4lab import arm_style as arm, renderer
from test_resources import themed


class Memory:
    def __init__(self):
        self.allocations = {}
        self.ram = {}
        self.heap = arm.HEAP
        self.regs = {}

    def allocate(self, data):
        at = self.heap
        self.allocations[at] = len(data)
        self.put(at, data)
        self.heap += len(data)
        return at

    def put(self, at, data):
        self.ram.update(enumerate(data, at))

    def get(self, at, size):
        return bytes(self.ram.get(i, 0) for i in range(at, at + size))

    def word(self, at, size=4):
        return int.from_bytes(self.get(at, size), "little")

    def read_reg(self, name):
        return self.regs.get(name, 0)

    def request(self, action, *args):
        self.regs = {f"r{i}": v for i, v in enumerate(args)}
        return arm.StyleMachine.service(self, action)


class ServicesTests(unittest.TestCase):
    def test_report_distinguishes_the_system_library_and_quotes_its_data(self):
        page = gen4_emu.report_page(dict(g45Executed=False, experiment="</script><script>"))
        self.assertIn("E543 system renderer", page)
        self.assertIn(r"\u003c/script>", page)
        self.assertNotIn("/*report*/", page)
        with self.assertRaises(ValueError):
            gen4_emu.report_page(dict(g45Executed=True))

    def test_virtual_file_is_read_only_and_cannot_open_host_paths(self):
        vm = Memory()
        vm.files, vm.handles, vm.positions, vm.reads, vm.opened = {"skin": b"abcd"}, {}, {}, {}, []
        vm.put(1000, b"rb\0")
        vm.put(2000, b"skin\0")
        vm.put(3000, b"README.md\0")
        self.assertEqual(vm.request("fopen", 3000, 1000), 0)
        handle = vm.request("fopen", 2000, 1000)
        self.assertEqual(vm.request("fread", 4000, 1, 3, handle), 3)
        self.assertEqual(vm.get(4000, 3), b"abc")
        self.assertEqual(vm.request("ftell", handle), 3)
        with self.assertRaisesRegex(ValueError, "past end"):
            vm.request("fread", 4000, 1, 2, handle)
        vm.request("fclose", handle)
        with self.assertRaisesRegex(ValueError, "handle"):
            vm.request("fread", 4000, 1, 1, handle)
        vm.put(1000, b"wb\0")
        with self.assertRaisesRegex(ValueError, "open"):
            vm.request("fopen", 2000, 1000)

    def test_numeric_key_sort_and_allocator_guards(self):
        a, b = struct.pack("<I16x", 0x80000000), struct.pack("<I16x", 1)
        self.assertEqual(arm.sort_keys(a + b, 2, 20, 0xF7DE1), b + a)
        with self.assertRaises(ValueError):
            arm.sort_keys(a + b, 2, 20, 0)
        vm = Memory()
        ptr = vm.request("new", 7)
        self.assertEqual(vm.request("new", 6), ptr + 8)
        vm.request("delete", ptr)
        with self.assertRaises(ValueError):
            vm.request("delete", ptr)
        with self.assertRaises(ValueError):
            vm.request("new", arm.MAX_IO + 1)


class NativeEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.skin = themed(0)
        self.vm = vm = Memory()
        self.raw = self.skin.data[-40:]
        self.body = vm.allocate(self.raw)
        self.obj = vm.allocate(struct.pack("<12xII4x", 2, self.body))
        self.refs = vm.allocate(struct.pack("<I", self.obj))
        table = vm.allocate(struct.pack("<4sI12x", b"road", self.refs))
        index = vm.allocate(struct.pack("<I", self.obj))
        vm.put(arm.OBJECT + 0xA7C, struct.pack("<HHII", 1, 1, table, index))

    def test_loaded_object_and_link_must_both_match(self):
        self.assertEqual(renderer.inspect_tables(self.vm, self.skin), ((self.obj,), [self.raw]))
        self.vm.put(self.refs, bytes(4))
        with self.assertRaisesRegex(ValueError, "native key"):
            renderer.inspect_tables(self.vm, self.skin)

    def test_loaded_object_change_is_detected_without_rendering(self):
        self.vm.put(self.body + 4, b"\xff")
        with self.assertRaisesRegex(ValueError, "native style"):
            renderer.inspect_tables(self.vm, self.skin)

    def test_paired_results_check_offsets_and_query_selection(self):
        query = dict(id=0, code=8, level=12, pen="old")
        before = (dict(queries=[query]), [self.raw])
        after = (dict(queries=[dict(query, pen="new")]), [self.raw[:4] + b"\x01" + self.raw[5:]])
        receipt = dict(changedBytes=[self.skin.styles[0].offset + 4])
        result = renderer.compare(self.skin, before, after, receipt)
        self.assertEqual((result["changedBytes"], result["changedQueries"]), (1, 1))
        with self.assertRaisesRegex(ValueError, "receipt"):
            renderer.compare(self.skin, before, before, receipt)
        after[0]["queries"][0]["id"] = 1
        with self.assertRaisesRegex(ValueError, "selection"):
            renderer.compare(self.skin, before, after, receipt)
