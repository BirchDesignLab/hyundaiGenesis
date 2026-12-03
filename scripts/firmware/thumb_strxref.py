"""Read-only: list PC-relative string references made by a Thumb function.

Decodes only two 16-bit Thumb instructions, enough for ARM PIC string loads:
  LDR  Rt, [PC, #imm8*4]   (0b01001 ttt iiiiiiii)  -> literal word w
  ADD  Rd, PC              (0x4478 | d, low regs)  -> Rd = w + addr + 4
For each LDR-literal it looks ahead up to 24 halfwords for ADD Rt,PC on the
same register and prints the resolved address and the string there (ASCII or
UTF-16LE). Nothing is executed. Assumes file offset == vaddr (first LOAD seg).
Halfword alignment is assumed; 32-bit Thumb-2 instructions are skipped over
blindly, so a few references may be missed (never invented).

Usage: python -I thumb_strxref.py <lib.so> <start-hex> <end-hex>
"""
import re
import struct
import sys


def string_at(d, a):
    m = re.match(rb"(?:[\x20-\x7e]\x00){3,}", d[a:a + 400])
    if m:
        return "u16:" + m.group().decode("utf-16le")
    m = re.match(rb"[\x20-\x7e\t\n]{3,}", d[a:a + 200])
    if m:
        return m.group().decode()
    return "(no string)"


def main():
    path = sys.argv[1]
    start, end = int(sys.argv[2], 16) & ~1, int(sys.argv[3], 16)
    with open(path, "rb") as fh:
        d = fh.read()
    seen = set()
    for pc in range(start, end, 2):
        (hw,) = struct.unpack_from("<H", d, pc)
        if hw >> 11 == 0b10100:  # ADR Rd, label (16-bit): direct address
            t = ((pc + 4) & ~3) + (hw & 0xFF) * 4
            if t not in seen:
                seen.add(t)
                print(f"adr@0x{pc:x} -> 0x{t:x}  {string_at(d, t)!r}")
            continue
        if hw in (0xF8DF, 0xF85F):  # LDR.W Rt, [PC, #+/-imm12]
            (h2,) = struct.unpack_from("<H", d, pc + 2)
            rt, imm = h2 >> 12, h2 & 0xFFF
            lit = ((pc + 4) & ~3) + (imm if hw == 0xF8DF else -imm)
        elif hw >> 11 == 0b01001:  # LDR Rt, [PC, #imm8*4]
            rt, imm = (hw >> 8) & 7, (hw & 0xFF) * 4
            lit = ((pc + 4) & ~3) + imm
        else:
            continue
        if rt > 7:
            continue
        if lit + 4 > len(d):
            continue
        (w,) = struct.unpack_from("<I", d, lit)
        for q in range(pc + 2, min(pc + 50, end), 2):
            (h2,) = struct.unpack_from("<H", d, q)
            if h2 == 0x4478 | rt:
                t = (w + q + 4) & 0xFFFFFFFF
                if t not in seen and 0 <= t < len(d):
                    seen.add(t)
                    print(f"ldr@0x{pc:x} add@0x{q:x} -> 0x{t:x}  {string_at(d, t)!r}")
                break


if __name__ == "__main__":
    main()
