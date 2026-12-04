"""Minimal pure-Python LZO1X decompressor (generic tool; analysis only).

from lzo1x import decompress ; decompress(data, expected_len=None) -> bytes
Follows the classic lzo1x_decompress reference structure.
"""


def decompress(src, expected_len=None, with_consumed=False):
    n = len(src)
    out = bytearray()
    ip = 0
    mode = 0  # 0: top (t<16 -> literal run), 1: after literal run, 2: after match+trailing literals

    def copy_match(dist, ln):
        s = len(out) - dist
        if s < 0:
            raise ValueError("lookbehind overrun")
        if dist >= ln:
            out.extend(out[s:s + ln])
        else:
            for i in range(ln):
                out.append(out[s + i])

    if src[0] > 17:
        t = src[0] - 17
        ip = 1
        out += src[ip:ip + t]
        ip += t
        mode = 1 if t >= 4 else 2
    while True:
        t = src[ip]
        ip += 1
        if t < 16:
            if mode == 0:
                if t == 0:
                    while src[ip] == 0:
                        t += 255
                        ip += 1
                    t += 15 + src[ip]
                    ip += 1
                ln = t + 3
                out += src[ip:ip + ln]
                ip += ln
                mode = 1
                continue
            if mode == 1:
                dist = 2049 + (t >> 2) + (src[ip] << 2)
                ip += 1
                copy_match(dist, 3)
            else:
                dist = 1 + (t >> 2) + (src[ip] << 2)
                ip += 1
                copy_match(dist, 2)
            lit = src[ip - 2] & 3
        else:
            if t >= 64:
                dist = 1 + ((t >> 2) & 7) + (src[ip] << 3)
                ip += 1
                ln = (t >> 5) - 1 + 2
            elif t >= 32:
                ln = t & 31
                if ln == 0:
                    while src[ip] == 0:
                        ln += 255
                        ip += 1
                    ln += 31 + src[ip]
                    ip += 1
                ln += 2
                v = src[ip] | (src[ip + 1] << 8)
                ip += 2
                dist = 1 + (v >> 2)
            else:
                ln = t & 7
                if ln == 0:
                    while src[ip] == 0:
                        ln += 255
                        ip += 1
                    ln += 7 + src[ip]
                    ip += 1
                ln += 2
                v = src[ip] | (src[ip + 1] << 8)
                ip += 2
                dist = ((t & 8) << 11) + (v >> 2)
                if dist == 0:
                    break
                dist += 16384
            copy_match(dist, ln)
            lit = src[ip - 2] & 3
        if lit == 0:
            mode = 0
        else:
            out += src[ip:ip + lit]
            ip += lit
            mode = 2
    if expected_len is not None and len(out) != expected_len:
        raise ValueError("length mismatch %d != %d" % (len(out), expected_len))
    if with_consumed:
        return bytes(out), ip
    return bytes(out)
