"""Read-only search of firmware blobs for text patterns.

Usage: python -I grep_blobs.py <regex> <file-or-dir> [...]

For each file: if it is a zip (APK, expkg, etc.) every member is decompressed
in memory and searched; otherwise the raw bytes are searched. Both ASCII/UTF-8
and UTF-16LE encodings are tried. Prints file[!member] @offset: context.
Never writes anything, never executes anything from the inputs.
"""
import io
import os
import re
import sys
import zipfile


def scan(label, data, rx, rx16):
    for m in rx.finditer(data):
        s = max(0, m.start() - 60)
        e = min(len(data), m.end() + 80)
        ctx = re.sub(rb"[^\x20-\x7e]", b".", data[s:e]).decode()
        print(f"{label} @0x{m.start():x}: {ctx}")
    for m in rx16.finditer(data):
        s = max(0, m.start() - 120)
        e = min(len(data), m.end() + 160)
        try:
            ctx = data[s - (s % 2):e].decode("utf-16le", "replace")
        except Exception:
            ctx = "?"
        ctx = re.sub(r"[^\x20-\x7e]", ".", ctx)
        print(f"{label} @0x{m.start():x} [u16]: {ctx}")


def main():
    pat = sys.argv[1]
    rx = re.compile(pat.encode(), re.I)
    # UTF-16LE version: interleave each literal char with \x00 (simple patterns only)
    p16 = b"".join(re.escape(bytes([c])) + b"\\x00" for c in pat.encode()) if re.fullmatch(r"[\w .:/-]+", pat) else b"(?!x)x"
    rx16 = re.compile(p16, re.I)
    paths = []
    for a in sys.argv[2:]:
        if os.path.isdir(a):
            for root, _, files in os.walk(a):
                paths += [os.path.join(root, f) for f in files]
        else:
            paths.append(a)
    for p in paths:
        try:
            with open(p, "rb") as fh:
                data = fh.read()
        except OSError:
            continue
        if data[:4] == b"PK\x03\x04":
            try:
                z = zipfile.ZipFile(io.BytesIO(data))
                for info in z.infolist():
                    try:
                        scan(f"{p}!{info.filename}", z.read(info), rx, rx16)
                    except Exception as ex:  # encrypted member etc.
                        print(f"{p}!{info.filename}: unreadable ({ex.__class__.__name__}: {ex})")
                continue
            except zipfile.BadZipFile:
                pass
        scan(p, data, rx, rx16)


if __name__ == "__main__":
    main()
