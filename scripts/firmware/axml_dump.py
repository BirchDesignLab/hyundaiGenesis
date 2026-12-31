"""Read-only: dump binary AndroidManifest.xml from an apk as indented text. usage: axml_dump.py apk"""
import struct
import sys
import zipfile


def pool(d, off):
    typ, hs, size, n, ns, flags, ss, styles = struct.unpack_from('<HHIIIIII', d, off)
    if (typ != 1 or hs < 28 or hs + (n + ns) * 4 > ss or
            not ss <= (styles or size) <= size <= len(d) - off):
        raise ValueError("invalid XML string pool")
    limit = off + (styles or size)
    utf8 = flags & 0x100
    offs = struct.unpack_from('<%dI' % n, d, off + hs)
    out = []
    for o in offs:
        p = off + ss + o
        if p >= limit:
            raise ValueError("invalid XML string offset")
        if utf8:
            p += 2 if d[p] & 0x80 else 1
            length = d[p]
            p += 1
            if length & 0x80:
                length = ((length & 0x7f) << 8) | d[p]
                p += 1
        else:
            length = struct.unpack_from('<H', d, p)[0]
            p += 2
            if length & 0x8000:
                length = ((length & 0x7fff) << 16) | struct.unpack_from('<H', d, p)[0]
                p += 2
            length *= 2
        if p + length > limit:
            raise ValueError("truncated XML string")
        out.append(d[p:p+length].decode('utf-8' if utf8 else 'utf-16le', 'replace'))
    return out


def value(d, pos, sp):
    idx = struct.unpack_from('<i', d, pos+8)[0]
    dt = d[pos+15]
    dv = struct.unpack_from('<I', d, pos+16)[0]
    if idx >= 0:
        return sp[idx]
    if dt == 3:
        return sp[dv]
    if dt == 5:
        units = ['px', 'dp', 'sp', 'pt', 'in', 'mm']
        scales = [2**-8, 2**-15, 2**-23, 2**-31]
        number = ((dv & 0xffffff00) - ((dv & 0x80000000) << 1)) * scales[(dv >> 4) & 3]
        return '%g%s' % (number, units[dv & 15] if (dv & 15) < 6 else '?')
    if dt == 16:
        return str(dv)
    if dt == 18:
        return 'true' if dv else 'false'
    if dt == 1:
        return '@' + hex(dv)
    return hex(dv)


def nodes(d):
    """Yield (ancestor tags, element name, attributes) without printing."""
    if len(d) < 36 or struct.unpack_from('<HHI', d) != (3, 8, len(d)):
        raise ValueError("invalid binary XML header")
    sp = pool(d, 8)
    p = 8 + struct.unpack_from('<I', d, 12)[0]
    stack = []
    while p < len(d):
        t, h, sz = struct.unpack_from('<HHI', d, p)
        if not 8 <= h <= sz or p + sz > len(d):
            raise ValueError("invalid XML chunk length")
        if t == 0x102:
            _, name, astart, asz, ac = struct.unpack_from('<iiHHH', d, p + 16)
            if name < 0 or astart < 20 or asz < 20 or 16 + astart + ac * asz > sz:
                raise ValueError("invalid XML attributes")
            attrs = {}
            for i in range(ac):
                q = p + 16 + astart + i * asz
                an = struct.unpack_from('<I', d, q + 4)[0]
                attrs[sp[an]] = value(d, q, sp)
            yield tuple(stack), sp[name], attrs
            stack.append(sp[name])
        elif t == 0x103:
            if not stack or stack.pop() != sp[struct.unpack_from('<I', d, p + 20)[0]]:
                raise ValueError("unbalanced XML element")
        p += sz
    if stack or p != len(d):
        raise ValueError("truncated XML")


def manifest(path, member='AndroidManifest.xml'):
    with zipfile.ZipFile(path) as z:
        return list(nodes(z.read(member)))


if __name__ == "__main__":
    for ancestors, tag, attrs in manifest(*sys.argv[1:3]):
        print('  ' * len(ancestors) + '<' + tag + ' ' +
              ' '.join('%s=%s' % kv for kv in attrs.items()) + '>')
