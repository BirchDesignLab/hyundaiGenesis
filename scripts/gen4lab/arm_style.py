"""Exercise the unmodified, older E543 system renderer with Ghidra's ARM emulator.

Only the style reader and key selection run here. The environment supplies
ordinary file and allocation services in emulated memory. No guest path can
access a host file. No Android services, SD runtime or GPU are emulated.
"""
import struct
import threading


# Locations in Ghidra's default E543 system ELF import at base 0x10000.
CTOR = 0xF82F8
INIT = 0xF7CBC
CHECK = 0xF8440
LOAD = 0xF859C
LOAD_THEME = 0xF9460
LOOKUP = 0xF8058
FIRST_STYLE = 0x73254
INIT_RESOURCE = 0x128274
INIT_TEXTURE = 0x128B74
OPTION_POINTER = 0x1901C8
CALLS = {
    0x69D54: "fopen", 0x69D3C: "fread", 0x69D18: "fclose", 0x6A0FC: "ftell",
    0x69A00: "new", 0x69A60: "delete", 0x1303A0: "allocate", 0x130318: "release",
    0x69A84: "memcpy", 0x69F10: "memset", 0x6A09C: "strcmp", 0x69F34: "qsort",
    0x69D00: "new", 0x69B50: "delete",
    0x6A150: "new", 0x69E68: "mutex_init", 0x69ACC: "mutex_init",
}

# Guest addresses outside the ELF mappings. Each test starts with a fresh machine.
OBJECT = 0x2000000
PATH = 0x2002000
HANDLE = 0x2004000
OPTIONS = 0x2006000
RESOURCE = 0x200A000
RETURN = 0x2100000
STACK = 0x2200000
HEAP = 0x3000000
MAX_IO = 1 << 20


def wide(text):
    return text.encode("utf-16le") + b"\0\0"


def sort_keys(data, count, size, comparator):
    # Compare_Key_Obj orders the first unsigned word of the 20-byte key.
    if size != 20 or comparator != 0xF7DE1 or len(data) != count * size:
        raise ValueError(f"unexpected key sort {count}, {size}, {comparator:#x}")
    records = [data[i:i + size] for i in range(0, len(data), size)]
    return b"".join(sorted(records, key=lambda row: int.from_bytes(row[:4], "little")))


class StyleMachine:
    def __init__(self, program, path, files):
        from ghidra.pcode.emu import PcodeEmulator
        from ghidra.pcode.exec import PcodeExecutorStatePiece
        from ghidra.program.model.lang import RegisterValue
        from java.math import BigInteger
        import jpype

        if str(program.getLanguageID()) != "ARM:LE:32:v8" or program.getImageBase().getOffset() != 0x10000:
            raise ValueError("unexpected Ghidra ELF import")
        self.files = files
        self.opened = []
        self.handles = {}
        self.positions = {}
        self.reads = {}
        self.heap = HEAP
        self.allocations = {}
        language = program.getLanguage()
        self.array = jpype.JArray(jpype.JByte)
        space = program.getAddressFactory().getDefaultAddressSpace()
        self.address = space.getAddress
        self.emu = PcodeEmulator(language)
        self.thread = self.emu.newThread()
        self.state = self.thread.getState()
        self.memory = self.emu.getSharedState()
        self.reason = PcodeExecutorStatePiece.Reason.INSPECT
        self.thumb = RegisterValue(language.getRegister("TMode"), BigInteger.ONE)
        names = [f"r{i}" for i in range(13)] + ["sp", "lr"]
        self.regs = {r: language.getRegister(r) for r in names}
        for reg in names:
            self.write_reg(reg, 0)
        for reg in ("d8", "d9"):
            self.state.setVar(language.getRegister(reg), self.array(8))
        for block in program.getMemory().getBlocks():
            start = block.getStart()
            if block.isInitialized() and start.getAddressSpace() == space:
                buf = self.array(int(block.getSize()))
                if block.getBytes(start, buf) != len(buf):
                    raise ValueError("short ELF segment")
                self.memory.setVar(start, len(buf), False, buf)
            elif start.getAddressSpace() == space and not block.isInitialized():
                for offset in range(0, int(block.getSize()), MAX_IO):
                    size = min(MAX_IO, int(block.getSize()) - offset)
                    self.memory.setVar(start.add(offset), size, False, self.array(size))
        for pc in (*CALLS, RETURN):
            self.emu.addBreakpoint(self.address(pc), "1:1")
        self.put(PATH, wide(path))
        self.put(OBJECT, bytes(4096))
        self.put(RESOURCE, bytes(4096))
        self.put(OPTIONS, bytes(8192))
        self.put(OPTION_POINTER, struct.pack("<I", OPTIONS))

    def get(self, at, size):
        if not 0 < size <= MAX_IO:
            raise ValueError(f"unexpected read length {size}")
        return bytes(self.memory.getVar(self.address(at), size, False, self.reason))

    def put(self, at, data):
        if not 0 < len(data) <= MAX_IO:
            raise ValueError(f"unexpected write length {len(data)}")
        self.memory.setVar(self.address(at), len(data), False, self.array(data))

    def word(self, at, size=4):
        return int.from_bytes(self.get(at, size), "little")

    def text(self, at):
        return self.get(at, 520).decode("utf-16le", "replace").split("\0", 1)[0]

    def read_reg(self, reg):
        return int.from_bytes(bytes(self.state.getVar(self.regs[reg], self.reason)), "little")

    def write_reg(self, reg, value):
        self.state.setVar(self.regs[reg], self.array(struct.pack("<I", value & 0xffffffff)))

    def service(self, name):
        a, b, c, d = (self.read_reg(r) for r in ("r0", "r1", "r2", "r3"))
        if name == "fopen":
            path = self.get(a, 512).split(b"\0", 1)[0].decode("utf-8")
            if self.get(b, 4).split(b"\0", 1)[0] not in (b"rb", b"r") or path in self.handles.values():
                raise ValueError("unexpected file open")
            self.opened.append(path)
            if path not in self.files:
                return 0
            handle = HANDLE + len(self.opened) * 4
            self.handles[handle] = path
            self.positions[path] = 0
            self.reads[path] = []
            return handle
        if name in ("fread", "fclose", "ftell"):
            handle = d if name == "fread" else a
            if handle not in self.handles:
                raise ValueError("invalid virtual file handle")
            path = self.handles[handle]
            if name == "fclose":
                del self.handles[handle]
                return 0
            if name == "ftell":
                return self.positions[path]
            if b != 1 or c > MAX_IO:
                raise ValueError("unexpected fread request")
            start = self.positions[path]
            chunk = self.files[path][start:start + c]
            if len(chunk) != c:
                raise ValueError(f"renderer requested {c} bytes at {start}, past end of file")
            if chunk:
                self.put(a, chunk)
            self.reads[path].append((start, c))
            self.positions[path] += c
            return c
        if name == "mutex_init":
            return 0  # No concurrency in this test.
        if name in ("new", "allocate"):
            count = a if name == "new" else b
            at = self.heap
            self.heap += (max(1, count) + 7) & ~7
            if count > MAX_IO or self.heap > HEAP + 8 * MAX_IO:
                raise ValueError("unexpected allocator request")
            self.allocations[at] = count
            return at
        if name in ("delete", "release"):
            at = a if name == "delete" else b
            if at and self.allocations.pop(at, None) is None:
                raise ValueError("unknown emulated allocation")
            return 0
        if name in ("memset", "memcpy"):
            if c > MAX_IO:
                raise ValueError("unexpected memory length")
            if c:
                self.put(a, self.get(b, c) if name == "memcpy" else bytes([b & 255]) * c)
            return a
        if name == "strcmp":
            left, right = (self.get(ptr, 32).split(b"\0", 1)[0] for ptr in (a, b))
            return (left > right) - (left < right)
        if name == "qsort":
            self.put(a, sort_keys(self.get(a, b * c), b, c, d))
            return 0
        raise ValueError(f"unknown service {name}")

    def call(self, pc, *args):
        from ghidra.pcode.exec import InterruptPcodeExecutionException

        self.write_reg("sp", STACK)
        self.write_reg("lr", RETURN | 1)
        for index, arg in enumerate(args):
            self.write_reg(f"r{index}", arg)
        for _ in range(30000):
            self.thread.overrideCounter(self.address(pc))
            self.thread.overrideContext(self.thumb)
            try:
                self.thread.run()
            except InterruptPcodeExecutionException:
                pc = self.thread.getCounter().getOffset()
                self.thread.dropInstruction()
            except Exception as error:
                raise RuntimeError(f"emulator stopped at {self.thread.getCounter()}: {error}") from error
            else:
                raise RuntimeError("emulator stopped outside a service")
            if pc == RETURN:
                if self.read_reg("sp") != STACK:
                    raise ValueError("unbalanced stack")
                return self.read_reg("r0")
            if pc not in CALLS:
                raise ValueError(f"unexpected service address {pc:#x}")
            result = self.service(CALLS[pc])
            self.write_reg("r0", result)
            pc = self.read_reg("lr")
            if not pc & 1:
                raise ValueError(f"expected Thumb return, found {pc:#x}")
            pc &= ~1
        raise RuntimeError("too many emulator service calls")

    def __enter__(self):
        self.watchdog = threading.Timer(120, lambda: self.emu.setSuspended(True))
        self.watchdog.start()
        return self

    def __exit__(self, *exc):
        self.watchdog.cancel()
