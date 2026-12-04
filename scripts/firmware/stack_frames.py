#!/usr/bin/env python3
"""Find message frames built byte by byte on the stack and handed to one sender function.

Reads a listing written by ghidra_decompile.py (<name>.asm, V850 syntax). For every call to
the sender it prints the enclosing function and the constant bytes stored at small stack
offsets just before the call. Unknown bytes print as "..".

  python -I scripts/firmware/stack_frames.py LISTING.asm SENDER_ADDR_HEX [--byte1 F3]

--byte1 keeps only frames whose byte at offset 1 has that value.
Output describes vendor firmware: keep it under private/.
"""
import argparse
import re

FUNC = re.compile(r"^; ===== (\S+) @ ram:([0-9a-f]+)")
INS = re.compile(r"^ram:([0-9a-f]+)\s+(\S+)\s*(.*?)\s*(?:;.*)?$")
IMM = re.compile(r"^(-?0x[0-9a-f]+),(r\d+)$")
MOVEA = re.compile(r"^(-?0x[0-9a-f]+),r0,(r\d+)$")
STORE = re.compile(r"^(r\d+),(0x[0-9a-f]+)\[sp\]$")
COPY = re.compile(r"^(r\d+),(r\d+)$")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("listing")
    ap.add_argument("sender")
    ap.add_argument("--byte1")
    a = ap.parse_args()
    sender = int(a.sender, 16)
    want = int(a.byte1, 16) if a.byte1 else None

    fn, reg, buf = "?", {}, {}
    for line in open(a.listing, encoding="utf-8", errors="replace"):
        m = FUNC.match(line)
        if m:
            fn, reg, buf = m.group(1), {}, {}
            continue
        m = INS.match(line)
        if not m:
            continue
        addr, op, args = m.group(1), m.group(2), m.group(3).replace(" ", "")
        if op in ("mov", "movea"):
            mm = IMM.match(args) if op == "mov" else MOVEA.match(args)
            if mm:
                reg[mm.group(2)] = int(mm.group(1), 16) & 0xFF
                continue
            mm = COPY.match(args)
            if op == "mov" and mm:
                src = mm.group(1)
                reg[mm.group(2)] = 0 if src == "r0" else reg.get(src)
                continue
        if op == "st.b":
            mm = STORE.match(args)
            if mm:
                src = mm.group(1)
                buf[int(mm.group(2), 16)] = 0 if src == "r0" else reg.get(src)
            continue
        if op == "jarl":
            target = re.match(r"^0x([0-9a-f]+),", args)
            if target and int(target.group(1), 16) == sender and buf:
                if want is None or buf.get(1) == want:
                    top = max(buf)
                    row = " ".join(".." if buf.get(i) is None else f"{buf[i]:02x}"
                                   for i in range(top + 1))
                    print(f"{addr} {fn:28s} {row}")
            if target:
                buf = {}
                for r in ("r10", "r11", "r12", "r13", "r14", "r15", "r16", "r17", "r18", "r19"):
                    reg.pop(r, None)
            continue
        # any other instruction writing a register: forget it
        mm = re.search(r",(r\d+)$", args)
        if mm and op not in ("cmp", "tst", "st.w", "st.h"):
            reg.pop(mm.group(1), None)


if __name__ == "__main__":
    main()
