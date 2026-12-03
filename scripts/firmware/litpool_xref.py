"""Poor man's xref for a stripped static ARM (Thumb, PIC) ELF: which code loads which string.

Usage: python -I litpool_xref.py <elf> <regex> [window]
Finds the Thumb-16 idiom   ldr Rd,[pc,#imm] ... add Rd,pc   (string address = literal + PC),
plus plain absolute literal words, resolves them to printable strings, lists the references
in code order and prints the neighbourhood of each reference whose string matches <regex>.
Read-only; not a disassembler. Output is a hint about which strings share a function.
"""
import re
import struct
import sys


def main():
    path, pat = sys.argv[1], re.compile(sys.argv[2])
    win = int(sys.argv[3]) if len(sys.argv) > 3 else 12
    data = open(path, "rb").read()
    phoff, = struct.unpack_from("<I", data, 0x1C)
    phentsize, phnum = struct.unpack_from("<HH", data, 0x2A)
    segs = []
    for i in range(phnum):
        p_type, p_off, p_vaddr, _, p_filesz, _, _, _ = struct.unpack_from("<8I", data, phoff + i * phentsize)
        if p_type == 1:
            segs.append((p_off, p_vaddr, p_filesz))

    def off2va(o):
        for so, sv, sz in segs:
            if so <= o < so + sz:
                return sv + o - so

    def va2off(v):
        for so, sv, sz in segs:
            if sv <= v < sv + sz:
                return so + v - sv

    strs = {}
    for m in re.finditer(rb"[\x20-\x7e\t\n]{3,}\x00", data):
        va = off2va(m.start())
        if va is not None:
            strs[va] = m.group()[:-1].decode("latin-1")

    refs = []
    n = len(data)
    for o in range(0, n - 2, 2):
        h, = struct.unpack_from("<H", data, o)
        if h & 0xF800 != 0x4800:
            continue
        rd, imm = (h >> 8) & 7, (h & 0xFF) * 4
        va = off2va(o)
        if va is None:
            continue
        lit_va = ((va + 4) & ~3) + imm
        lo = va2off(lit_va)
        if lo is None or lo + 4 > n:
            continue
        lit, = struct.unpack_from("<I", data, lo)
        for k in range(1, 8):
            o2 = o + 2 * k
            if o2 + 2 > n:
                break
            h2, = struct.unpack_from("<H", data, o2)
            if h2 == (0x4478 | rd):
                tgt = (lit + off2va(o2) + 4) & 0xFFFFFFFF
                if tgt in strs:
                    refs.append((o, strs[tgt]))
                break
    refs.sort()
    hits = [i for i, (_, s) in enumerate(refs) if pat.search(s)]
    last = -1
    for h in hits:
        lo, hi = max(0, h - win, last + 1), min(len(refs), h + win + 1)
        if lo >= hi:
            continue
        print("----")
        for i in range(lo, hi):
            o, s = refs[i]
            print("%s %06x  %r" % ("=>" if i in hits else "  ", o, s[:70]))
        last = hi - 1
    print("total string refs resolved:", len(refs))


if __name__ == "__main__":
    main()
