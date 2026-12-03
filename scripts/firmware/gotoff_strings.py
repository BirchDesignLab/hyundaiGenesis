"""Read-only: find GOT-relative (GOTOFF) string literals in an ARM PIC .so.

Old GCC PIC code keeps literals of the form (string - GOT) in the pool and adds
the GOT base at run time. For each aligned 32-bit word in [text_start,
text_end) this prints words where GOT + word lands in [ro_start, ro_end), with
the string found there and the dynamic symbol (function) that contains the
literal. Nothing is executed.

Usage: python -I gotoff_strings.py <lib.so> <got-hex> <text_start> <text_end> <ro_start> <ro_end>
Symbols are read with a minimal ELF32 .dynsym parser.
"""
import re
import struct
import sys


def dynsyms(d):
    e_shoff, = struct.unpack_from("<I", d, 0x20)
    e_shentsize, e_shnum = struct.unpack_from("<HH", d, 0x2E)
    secs = [struct.unpack_from("<IIIIIIIIII", d, e_shoff + i * e_shentsize) for i in range(e_shnum)]
    out = []
    for s in secs:
        if s[1] == 11:  # SHT_DYNSYM
            strtab = secs[s[6]]
            for o in range(s[4], s[4] + s[5], 16):
                name, value, size, info, _, shndx = struct.unpack_from("<IIIBBH", d, o)
                if size and (info & 0xF) == 2:
                    n = d[strtab[4] + name:].split(b"\0")[0].decode()
                    out.append((value & ~1, size, n))
    return sorted(out)


def main():
    p = sys.argv[1]
    got, ts, te, rs, re_ = (int(x, 16) for x in sys.argv[2:7])
    with open(p, "rb") as fh:
        d = fh.read()
    syms = dynsyms(d)

    def owner(a):
        for v, sz, n in syms:
            if v <= a < v + sz:
                return n
        return "?"

    for o in range(ts & ~3, te, 4):
        (w,) = struct.unpack_from("<I", d, o)
        t = (got + w) & 0xFFFFFFFF
        if rs <= t < re_:
            m = re.match(rb"[\x20-\x7e]{2,}", d[t:t + 120])
            s = m.group().decode() if m else "(bin)"
            print(f"lit@0x{o:x} [{owner(o)}] -> 0x{t:x} {s!r}")


if __name__ == "__main__":
    main()
