"""Inspect and unpack the Gen4 update's system package. Offline, read-only on the source.

Run with `python -I`. Paths are arguments; nothing here is specific to one car.
The zip password is never in this file: pass --password-file (a file under private/).

  python -I scripts/firmware/unpack_update.py list   <update/system dir>
  python -I scripts/firmware/unpack_update.py check  <update/system dir> --password-file <file>
  python -I scripts/firmware/unpack_update.py unpack <update/system dir> <out dir> [--password-file <file>]
"""
import argparse
import hashlib
import os
import sys
import zipfile
import zlib

ARCHIVES = ["otacerts.zip", "update.zip", "update_encrypted.zip", "update_system.bin"]


def crc32_file(path):
    c = 0
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            c = zlib.crc32(b, c)
    return c & 0xFFFFFFFF


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def cmd_list(a):
    for n in ARCHIVES:
        p = os.path.join(a.src, n)
        if not os.path.exists(p):
            continue
        print("==", n, os.path.getsize(p), "sha256", sha256_file(p))
        if not zipfile.is_zipfile(p):
            print("   not a zip")
            continue
        z = zipfile.ZipFile(p)
        print("   comment:", len(z.comment), "bytes", z.comment[:20])
        for i in z.infolist():
            print("   %10d %10d enc=%d meth=%d crc=%08x %s" % (
                i.file_size, i.compress_size, i.flag_bits & 1, i.compress_type, i.CRC, i.filename))


def cmd_check(a):
    """Does the password open the encrypted archives? Decrypts only the small members."""
    pw = open(a.password_file, "rb").read().strip()
    for n in ["update_encrypted.zip", "update_system.bin"]:
        p = os.path.join(a.src, n)
        if not os.path.exists(p):
            continue
        z = zipfile.ZipFile(p)
        for i in z.infolist():
            if i.file_size > 4 << 20:
                # too slow to decrypt in pure Python; compare stored CRC with the plain sibling
                plain = os.path.join(a.src, i.filename)
                same = os.path.exists(plain) and crc32_file(plain) == i.CRC and os.path.getsize(plain) == i.file_size
                print("%s:%s  not decrypted; CRC+size equal to plain sibling: %s" % (n, i.filename, same))
                continue
            try:
                data = z.read(i, pwd=pw)
                ok = (zlib.crc32(data) & 0xFFFFFFFF) == i.CRC
                plain = os.path.join(a.src, i.filename)
                same = os.path.exists(plain) and open(plain, "rb").read() == data
                print("%s:%s  password OK, crc ok=%s, identical to plain sibling=%s" % (n, i.filename, ok, same))
            except Exception as e:  # wrong password shows up as RuntimeError / BadZipFile
                print("%s:%s  FAILED: %s" % (n, i.filename, e))


def safe_extract(z, out, pwd=None):
    out = os.path.abspath(out)
    for i in z.infolist():
        dest = os.path.abspath(os.path.join(out, i.filename))
        if not dest.startswith(out + os.sep):
            print("   skipped (path escapes):", i.filename)
            continue
        if i.is_dir():
            os.makedirs(dest, exist_ok=True)
            continue
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        with z.open(i, pwd=pwd) as src, open(dest, "wb") as dst:
            for b in iter(lambda: src.read(1 << 20), b""):
                dst.write(b)
        print("   %10d %s" % (i.file_size, i.filename))


def cmd_unpack(a):
    os.makedirs(a.out, exist_ok=True)
    for n in ["update.zip", "otacerts.zip"]:
        p = os.path.join(a.src, n)
        print("==", n)
        safe_extract(zipfile.ZipFile(p), os.path.join(a.out, n + ".d"))
    if a.password_file:
        pw = open(a.password_file, "rb").read().strip()
        p = os.path.join(a.src, "update_system.bin")
        if os.path.exists(p):
            z = zipfile.ZipFile(p)
            for i in z.infolist():
                if i.file_size <= 4 << 20:
                    d = os.path.join(a.out, "update_system.bin.d")
                    os.makedirs(d, exist_ok=True)
                    try:
                        open(os.path.join(d, os.path.basename(i.filename)), "wb").write(z.read(i, pwd=pw))
                        print("   update_system.bin:", i.filename, "ok")
                    except Exception as e:
                        print("   update_system.bin:", i.filename, "FAILED", e)


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("list"); s.add_argument("src"); s.set_defaults(f=cmd_list)
    s = sub.add_parser("check"); s.add_argument("src"); s.add_argument("--password-file", required=True); s.set_defaults(f=cmd_check)
    s = sub.add_parser("unpack"); s.add_argument("src"); s.add_argument("out"); s.add_argument("--password-file"); s.set_defaults(f=cmd_unpack)
    a = ap.parse_args()
    a.f(a)


if __name__ == "__main__":
    sys.exit(main())
