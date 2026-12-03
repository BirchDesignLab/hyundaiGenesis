"""Read-only: look up resource ids in an APK's resources.arsc. usage: arsc_lookup.py apk 0x7f0703e8 ... | apk --grep substr"""
import sys, zipfile, struct

def pool(d, off):
    typ, hs, size, n, ns, flags, ss, ssz = struct.unpack_from('<HHIIIIII', d, off)
    utf8 = flags & 0x100
    offs = struct.unpack_from('<%dI' % n, d, off + hs)
    out = []
    for o in offs:
        p = off + ss + o
        if utf8:
            l = d[p]; p += 1
            if l & 0x80: l = ((l & 0x7f) << 8) | d[p]; p += 1
            bl = d[p]; p += 1
            if bl & 0x80: bl = ((bl & 0x7f) << 8) | d[p]; p += 1
            out.append(d[p:p+bl].decode('utf-8', 'replace'))
        else:
            l = struct.unpack_from('<H', d, p)[0]; p += 2
            if l & 0x8000: l = ((l & 0x7fff) << 16) | struct.unpack_from('<H', d, p)[0]; p += 2
            out.append(d[p:p+2*l].decode('utf-16le', 'replace'))
    return out

def main():
    apk = sys.argv[1]
    d = zipfile.ZipFile(apk).read('resources.arsc')
    off = 12
    gp = pool(d, off)
    off += struct.unpack_from('<I', d, off + 4)[0]
    while struct.unpack_from('<I', d, off + 8)[0] != 0x7f and off < len(d):
        off += struct.unpack_from('<I', d, off + 4)[0]
    pkgid = struct.unpack_from('<I', d, off + 8)[0]
    hs = struct.unpack_from('<H', d, off + 2)[0]
    tsoff, ltypes, ksoff, lkeys = struct.unpack_from('<IIII', d, off + 8 + 4 + 256)
    types = pool(d, off + tsoff); keys = pool(d, off + ksoff)
    res = {}
    p = off + hs
    end = off + struct.unpack_from('<I', d, off + 4)[0]
    while p < end:
        t, h, sz = struct.unpack_from('<HHI', d, p)
        if t == 0x201:
            tid, _, _, cnt, estart = struct.unpack_from('<BBHII', d, p + 8)
            eo = struct.unpack_from('<%dI' % cnt, d, p + h)
            for i, o in enumerate(eo):
                if o == 0xffffffff: continue
                q = p + estart + o
                esz, fl, key = struct.unpack_from('<HHI', d, q)
                rid = (pkgid << 24) | (tid << 16) | i
                val = None
                if not fl & 1:
                    _, _, dt, dv = struct.unpack_from('<HBBI', d, q + 8)
                    val = gp[dv] if dt == 3 else (dt, dv)
                res.setdefault(rid, []).append((types[tid-1], keys[key], val))
        p += sz
    if sys.argv[2] == '--grep':
        for rid, l in sorted(res.items()):
            for ty, k, v in l:
                if sys.argv[3].lower() in (k + str(v)).lower(): print(hex(rid), ty, k, repr(v))
    else:
        for a in sys.argv[2:]:
            for ty, k, v in res.get(int(a, 16), []): print(a, ty, k, repr(v))
main()
