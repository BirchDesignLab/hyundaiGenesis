"""Minimal Dalvik disassembler for .dex, .odex (dey 036) and classes.dex inside .apk/.jar.

Pure Python, offline, run with `python -I`. Written because no Java tooling is on this machine.
Odex "quick" opcodes carry vtable indexes / field offsets, not names; those are printed raw.

  python -I scripts/firmware/dexdump.py <file.dex|.odex|.apk|.jar> <out.txt>
"""
import struct
import sys
import zipfile

INLINE = ["emptyInlineMethod", "String.charAt", "String.compareTo", "String.equals", "String.fastIndexOf",
          "String.isEmpty", "String.length", "Math.abs(I)", "Math.abs(J)", "Math.abs(F)", "Math.abs(D)",
          "Math.min", "Math.max", "Math.sqrt", "Math.cos", "Math.sin"]


def build_ops():
    o = {}

    def put(start, names, fmt):
        for i, n in enumerate(names.split()):
            o[start + i] = (n, fmt)
    put(0x00, "nop", "10x")
    put(0x01, "move", "12x"); put(0x02, "move/from16", "22x"); put(0x03, "move/16", "32x")
    put(0x04, "move-wide", "12x"); put(0x05, "move-wide/from16", "22x"); put(0x06, "move-wide/16", "32x")
    put(0x07, "move-object", "12x"); put(0x08, "move-object/from16", "22x"); put(0x09, "move-object/16", "32x")
    put(0x0a, "move-result move-result-wide move-result-object move-exception", "11x")
    put(0x0e, "return-void", "10x")
    put(0x0f, "return return-wide return-object", "11x")
    put(0x12, "const/4", "11n"); put(0x13, "const/16", "21s"); put(0x14, "const", "31i")
    put(0x15, "const/high16", "21h"); put(0x16, "const-wide/16", "21s"); put(0x17, "const-wide/32", "31i")
    put(0x18, "const-wide", "51l"); put(0x19, "const-wide/high16", "21h")
    put(0x1a, "const-string", "21c:s"); put(0x1b, "const-string/jumbo", "31c:s"); put(0x1c, "const-class", "21c:t")
    put(0x1d, "monitor-enter monitor-exit", "11x")
    put(0x1f, "check-cast", "21c:t"); put(0x20, "instance-of", "22c:t"); put(0x21, "array-length", "12x")
    put(0x22, "new-instance", "21c:t"); put(0x23, "new-array", "22c:t")
    put(0x24, "filled-new-array", "35c:t"); put(0x25, "filled-new-array/range", "3rc:t")
    put(0x26, "fill-array-data", "31t"); put(0x27, "throw", "11x")
    put(0x28, "goto", "10t"); put(0x29, "goto/16", "20t"); put(0x2a, "goto/32", "30t")
    put(0x2b, "packed-switch sparse-switch", "31t")
    put(0x2d, "cmpl-float cmpg-float cmpl-double cmpg-double cmp-long", "23x")
    put(0x32, "if-eq if-ne if-lt if-ge if-gt if-le", "22t")
    put(0x38, "if-eqz if-nez if-ltz if-gez if-gtz if-lez", "21t")
    put(0x44, "aget aget-wide aget-object aget-boolean aget-byte aget-char aget-short "
              "aput aput-wide aput-object aput-boolean aput-byte aput-char aput-short", "23x")
    put(0x52, "iget iget-wide iget-object iget-boolean iget-byte iget-char iget-short "
              "iput iput-wide iput-object iput-boolean iput-byte iput-char iput-short", "22c:f")
    put(0x60, "sget sget-wide sget-object sget-boolean sget-byte sget-char sget-short "
              "sput sput-wide sput-object sput-boolean sput-byte sput-char sput-short", "21c:f")
    put(0x6e, "invoke-virtual invoke-super invoke-direct invoke-static invoke-interface", "35c:m")
    put(0x74, "invoke-virtual/range invoke-super/range invoke-direct/range invoke-static/range "
              "invoke-interface/range", "3rc:m")
    put(0x7b, "neg-int not-int neg-long not-long neg-float neg-double int-to-long int-to-float int-to-double "
              "long-to-int long-to-float long-to-double float-to-int float-to-long float-to-double double-to-int "
              "double-to-long double-to-float int-to-byte int-to-char int-to-short", "12x")
    binops = ("add-int sub-int mul-int div-int rem-int and-int or-int xor-int shl-int shr-int ushr-int "
              "add-long sub-long mul-long div-long rem-long and-long or-long xor-long shl-long shr-long ushr-long "
              "add-float sub-float mul-float div-float rem-float add-double sub-double mul-double div-double rem-double")
    put(0x90, binops, "23x")
    put(0xb0, " ".join(n + "/2addr" for n in binops.split()), "12x")
    put(0xd0, "add-int/lit16 rsub-int mul-int/lit16 div-int/lit16 rem-int/lit16 and-int/lit16 or-int/lit16 "
              "xor-int/lit16", "22s")
    put(0xd8, "add-int/lit8 rsub-int/lit8 mul-int/lit8 div-int/lit8 rem-int/lit8 and-int/lit8 or-int/lit8 "
              "xor-int/lit8 shl-int/lit8 shr-int/lit8 ushr-int/lit8", "22b")
    put(0xe3, "iget-volatile iput-volatile", "22c:f"); put(0xe5, "sget-volatile sput-volatile", "21c:f")
    put(0xe7, "iget-object-volatile iget-wide-volatile iput-wide-volatile", "22c:f")
    put(0xea, "sget-wide-volatile sput-wide-volatile", "21c:f")
    put(0xec, "breakpoint", "10x"); put(0xed, "throw-verification-error", "20t")
    put(0xee, "+execute-inline", "35c:i"); put(0xef, "+execute-inline/range", "3rc:i")
    put(0xf0, "+invoke-direct-empty", "35c:m"); put(0xf1, "+return-void-barrier", "10x")
    put(0xf2, "+iget-quick +iget-wide-quick +iget-object-quick +iput-quick +iput-wide-quick +iput-object-quick",
        "22c:o")
    put(0xf8, "+invoke-virtual-quick", "35c:v"); put(0xf9, "+invoke-virtual-quick/range", "3rc:v")
    put(0xfa, "+invoke-super-quick", "35c:v"); put(0xfb, "+invoke-super-quick/range", "3rc:v")
    put(0xfc, "iput-object-volatile", "22c:f"); put(0xfd, "sget-object-volatile sput-object-volatile", "21c:f")
    return o


OPS = build_ops()
SIZE = {"10x": 1, "12x": 1, "11n": 1, "11x": 1, "10t": 1, "20t": 2, "22x": 2, "21t": 2, "21s": 2, "21h": 2,
        "21c": 2, "23x": 2, "22b": 2, "22t": 2, "22s": 2, "22c": 2, "32x": 3, "30t": 3, "31t": 3, "31i": 3,
        "31c": 3, "35c": 3, "3rc": 3, "51l": 5}


def uleb(d, p):
    r = s = 0
    while True:
        b = d[p]; p += 1
        r |= (b & 0x7F) << s
        s += 7
        if not b & 0x80:
            return r, p


def s8(x): return x - 256 if x > 127 else x
def s16(x): return x - 65536 if x > 32767 else x
def s32(x): return x - (1 << 32) if x >= 1 << 31 else x


class Dex:
    def __init__(self, d):
        if d[:4] == b"dey\n":
            off, ln = struct.unpack_from("<II", d, 8)
            d = d[off:off + ln]
        assert d[:4] == b"dex\n", "not a dex"
        self.d = d
        h = struct.unpack_from("<20I", d, 32)
        (_, _, _, _, _, _, ns, so, nt, to, np_, po, nf, fo, nm, mo, nc, co, _, _) = h
        self.strings = []
        for i in range(ns):
            p = struct.unpack_from("<I", d, so + 4 * i)[0]
            _, p = uleb(d, p)
            e = d.index(b"\0", p)
            self.strings.append(d[p:e].decode("utf-8", "replace"))
        self.types = [self.strings[struct.unpack_from("<I", d, to + 4 * i)[0]] for i in range(nt)]
        self.protos = []
        for i in range(np_):
            _, ret, par = struct.unpack_from("<III", d, po + 12 * i)
            args = []
            if par:
                n = struct.unpack_from("<I", d, par)[0]
                args = [self.types[x] for x in struct.unpack_from("<%dH" % n, d, par + 4)]
            self.protos.append("(%s)%s" % ("".join(args), self.types[ret]))
        self.fields = []
        for i in range(nf):
            c, t, n = struct.unpack_from("<HHI", d, fo + 8 * i)
            self.fields.append("%s->%s:%s" % (self.types[c], self.strings[n], self.types[t]))
        self.methods = []
        for i in range(nm):
            c, p, n = struct.unpack_from("<HHI", d, mo + 8 * i)
            self.methods.append("%s->%s%s" % (self.types[c], self.strings[n], self.protos[p]))
        self.nc, self.co = nc, co

    def ref(self, kind, idx):
        try:
            if kind == "s": return repr(self.strings[idx])
            if kind == "t": return self.types[idx]
            if kind == "f": return self.fields[idx]
            if kind == "m": return self.methods[idx]
            if kind == "i": return "inline#%d %s" % (idx, INLINE[idx] if idx < len(INLINE) else "?")
            if kind == "o": return "field@offset %d" % idx
            if kind == "v": return "vtable#%d" % idx
        except IndexError:
            pass
        return "?%s#%d" % (kind, idx)

    def code(self, off, out):
        d = self.d
        regs, ins, outs, tries, dbg, n = struct.unpack_from("<HHHHII", d, off)
        base = off + 16
        w = struct.unpack_from("<%dH" % n, d, base)
        out.append("      registers=%d ins=%d" % (regs, ins))
        pc = 0
        while pc < n:
            u = w[pc]
            op = u & 0xFF
            if op == 0 and u in (0x0100, 0x0200, 0x0300):  # switch / array payloads
                if u == 0x0100:
                    size = w[pc + 1]
                    first = s32(w[pc + 2] | w[pc + 3] << 16)
                    tg = [s32(w[pc + 4 + 2 * i] | w[pc + 5 + 2 * i] << 16) for i in range(size)]
                    out.append("      %04x: packed-switch-data first=%d targets(rel)=%s" % (pc, first, tg))
                    pc += 4 + 2 * size
                elif u == 0x0200:
                    size = w[pc + 1]
                    v = [s32(w[pc + 2 + 2 * i] | w[pc + 3 + 2 * i] << 16) for i in range(2 * size)]
                    out.append("      %04x: sparse-switch-data keys=%s targets(rel)=%s" % (pc, v[:size], v[size:]))
                    pc += 2 + 4 * size
                else:
                    width = w[pc + 1]
                    size = w[pc + 2] | w[pc + 3] << 16
                    raw = d[base + 2 * (pc + 4): base + 2 * (pc + 4) + width * size]
                    vals = [int.from_bytes(raw[i * width:(i + 1) * width], "little", signed=True)
                            for i in range(min(size, 256))]
                    out.append("      %04x: array-data width=%d n=%d %s" % (pc, width, size, vals))
                    pc += 4 + (width * size + 1) // 2
                continue
            name, fmt = OPS.get(op, ("op_%02x" % op, "10x"))
            f, _, kind = fmt.partition(":")
            size = SIZE[f]
            if pc + size > n:
                out.append("      %04x: %s <truncated>" % (pc, name)); break
            a = u >> 8
            t = ""
            if f == "10x": t = ""
            elif f == "12x": t = "v%d, v%d" % (a & 15, a >> 4)
            elif f == "11n": t = "v%d, %d" % (a & 15, (a >> 4) - 16 if a >> 4 > 7 else a >> 4)
            elif f == "11x": t = "v%d" % a
            elif f == "10t": t = "%04x" % (pc + s8(a))
            elif f == "20t": t = "%04x" % (pc + s16(w[pc + 1])) if op != 0xed else "kind=%d ref=%d" % (a, w[pc + 1])
            elif f == "22x": t = "v%d, v%d" % (a, w[pc + 1])
            elif f == "21t": t = "v%d, %04x" % (a, pc + s16(w[pc + 1]))
            elif f == "21s": t = "v%d, %d" % (a, s16(w[pc + 1]))
            elif f == "21h":
                v = w[pc + 1] << (16 if op == 0x15 else 48)
                t = "v%d, 0x%x" % (a, v)
            elif f == "21c": t = "v%d, %s" % (a, self.ref(kind, w[pc + 1]))
            elif f == "23x": t = "v%d, v%d, v%d" % (a, w[pc + 1] & 255, w[pc + 1] >> 8)
            elif f == "22b": t = "v%d, v%d, %d" % (a, w[pc + 1] & 255, s8(w[pc + 1] >> 8))
            elif f == "22t": t = "v%d, v%d, %04x" % (a & 15, a >> 4, pc + s16(w[pc + 1]))
            elif f == "22s": t = "v%d, v%d, %d" % (a & 15, a >> 4, s16(w[pc + 1]))
            elif f == "22c": t = "v%d, v%d, %s" % (a & 15, a >> 4, self.ref(kind, w[pc + 1]))
            elif f == "32x": t = "v%d, v%d" % (w[pc + 1], w[pc + 2])
            elif f == "30t": t = "%04x" % (pc + s32(w[pc + 1] | w[pc + 2] << 16))
            elif f == "31t": t = "v%d, %04x" % (a, pc + s32(w[pc + 1] | w[pc + 2] << 16))
            elif f == "31i":
                v = s32(w[pc + 1] | w[pc + 2] << 16)
                t = "v%d, %d (0x%x)" % (a, v, v & 0xFFFFFFFF)
            elif f == "31c": t = "v%d, %s" % (a, self.ref(kind, w[pc + 1] | w[pc + 2] << 16))
            elif f == "35c":
                cnt = a >> 4
                g = [w[pc + 2] & 15, (w[pc + 2] >> 4) & 15, (w[pc + 2] >> 8) & 15, w[pc + 2] >> 12, a & 15][:cnt]
                t = "{%s}, %s" % (", ".join("v%d" % x for x in g), self.ref(kind, w[pc + 1]))
            elif f == "3rc":
                t = "{v%d..v%d}, %s" % (w[pc + 2], w[pc + 2] + a - 1, self.ref(kind, w[pc + 1]))
            elif f == "51l":
                v = w[pc + 1] | w[pc + 2] << 16 | w[pc + 3] << 32 | w[pc + 4] << 48
                t = "v%d, 0x%x" % (a, v)
            out.append("      %04x: %s %s" % (pc, name, t))
            pc += size

    def dump(self):
        d = self.d
        out = []
        for i in range(self.nc):
            (cls, flags, sup, ifs, src, ann, data, static) = struct.unpack_from("<8I", d, self.co + 32 * i)
            out.append("")
            out.append("CLASS %s extends %s" % (self.types[cls], self.types[sup] if sup != 0xFFFFFFFF else "-"))
            if ifs:
                n = struct.unpack_from("<I", d, ifs)[0]
                out.append("  implements " + " ".join(self.types[x] for x in struct.unpack_from("<%dH" % n, d, ifs + 4)))
            if not data:
                continue
            p = data
            sf, p = uleb(d, p); inf, p = uleb(d, p); dm, p = uleb(d, p); vm, p = uleb(d, p)
            for cnt, label in ((sf, "sfield"), (inf, "ifield")):
                idx = 0
                for _ in range(cnt):
                    x, p = uleb(d, p); fl, p = uleb(d, p)
                    idx += x
                    out.append("  %s %s (flags 0x%x)" % (label, self.fields[idx], fl))
            for cnt, label in ((dm, "direct"), (vm, "virtual")):
                idx = 0
                for _ in range(cnt):
                    x, p = uleb(d, p); fl, p = uleb(d, p); co, p = uleb(d, p)
                    idx += x
                    out.append("  METHOD %s %s (flags 0x%x)" % (label, self.methods[idx], fl))
                    if co:
                        try:
                            self.code(co, out)
                        except Exception as e:  # keep going on a bad method
                            out.append("      <disassembly failed: %s>" % e)
        return out


def load(path):
    raw = open(path, "rb").read()
    if raw[:2] == b"PK":
        z = zipfile.ZipFile(path)
        if "classes.dex" not in z.namelist():
            return None
        raw = z.read("classes.dex")
    return raw


def main():
    raw = load(sys.argv[1])
    if raw is None:
        print("no classes.dex in", sys.argv[1]); return 1
    dex = Dex(raw)
    lines = ["# %s  strings=%d types=%d methods=%d classes=%d" % (
        sys.argv[1], len(dex.strings), len(dex.types), len(dex.methods), dex.nc)]
    lines += dex.dump()
    lines.append("")
    lines.append("STRINGS")
    lines += ["  " + repr(s) for s in dex.strings]
    open(sys.argv[2], "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print("%s: %d classes, %d lines" % (sys.argv[1], dex.nc, len(lines)))


if __name__ == "__main__":
    sys.exit(main())
