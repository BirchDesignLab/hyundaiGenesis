"""Read-only: dump binary AndroidManifest.xml from an apk as indented text. usage: axml_dump.py apk"""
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
            if l & 0x80: p += 1
            bl = d[p]; p += 1
            if bl & 0x80: bl = ((bl & 0x7f) << 8) | d[p]; p += 1
            out.append(d[p:p+bl].decode('utf-8', 'replace'))
        else:
            l = struct.unpack_from('<H', d, p)[0]; p += 2
            out.append(d[p:p+2*l].decode('utf-16le', 'replace'))
    return out
d = zipfile.ZipFile(sys.argv[1]).read(sys.argv[2] if len(sys.argv) > 2 else 'AndroidManifest.xml')
sp = pool(d, 8)
p = 8 + struct.unpack_from('<I', d, 12)[0]
ind = 0
while p < len(d):
    t, h, sz = struct.unpack_from('<HHI', d, p)
    if t == 0x102:
        ns, name, astart, asz, ac = struct.unpack_from('<iiHHH', d, p + 16)
        a = []
        for i in range(ac):
            q = p + 16 + astart + i * 20
            _, an, raw, _, dt, dv = struct.unpack_from('<iiiHBBxx'[:0] or '<iiiHxBi', d, q) if False else (None,)*6
            ans, an, raw = struct.unpack_from('<iii', d, q)
            dt = d[q + 15]; dv = struct.unpack_from('<I', d, q + 16)[0]
            if raw >= 0: v = sp[raw]
            elif dt == 5: v = '%g%s' % ((((dv & 0xffffff00) - ((dv & 0x80000000) << 1)) * [0.00390625, 3.051758e-5, 1.192093e-7, 4.656613e-10][(dv >> 4) & 3]), ['px','dp','sp','pt','in','mm'][dv & 15] if (dv & 15) < 6 else '?')
            elif dt == 16: v = str(dv)
            elif dt == 18: v = 'true' if dv else 'false'
            elif dt == 1: v = '@' + hex(dv)
            else: v = hex(dv)
            a.append('%s=%s' % (sp[an], v))
        print('  ' * ind + '<' + sp[name] + ' ' + ' '.join(a) + '>')
        ind += 1
    elif t == 0x103:
        ind -= 1
    p += sz
