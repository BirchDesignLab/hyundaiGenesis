"""Scan what git would publish for things that must stay in private/.

Run before every commit:  python -I scripts/scan_public.py
Exit code 1 if anything is found.

Checks every tracked or staged file (plus untracked files that are not ignored) for:
  - literal secrets listed one per line in private/scan-patterns.txt (identifiers from the car,
    passwords, key fragments). The list lives in private/ so this script carries none of them.
  - PEM blocks, mincrypt key dumps, long base64 / hex runs (keys, signatures, hashes of vendor files)
  - binary files and vendor file types (.apk .odex .so .img .bin .zip .enc .sign .expkg .s19 .dex .jar)
  - Dalvik / smali fragments (decompiled vendor code)
"""
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BAD_EXT = {".apk", ".odex", ".so", ".img", ".bin", ".zip", ".enc", ".sign", ".expkg", ".s19", ".dex", ".jar",
           ".pem", ".pk8", ".ko", ".cpio", ".ver"}
RULES = [
    ("PEM block", re.compile(r"-----BEGIN [A-Z ]+-----")),
    ("mincrypt key", re.compile(r"\{\s*64\s*,\s*0x[0-9a-f]{6,8}\s*,\s*\{")),
    ("long base64 run", re.compile(r"[A-Za-z0-9+/]{60,}={0,2}")),
    ("long hex run", re.compile(r"\b[0-9a-fA-F]{40,}\b")),
    ("smali / dalvik code", re.compile(r"\b(invoke-(virtual|static|direct|interface|super)|const-string|"
                                       r"iget-object|sput-object|move-result-object)\b")),
    ("vendor class path", re.compile(r"L(com/hkmc|com/mnsoft|com/windriver|com/infobank)/[\w/$]+;")),
]
# the disassembler's own opcode table is the public Dalvik instruction set, not vendor code
EXEMPT = {"scripts/firmware/dexdump.py": ("smali / dalvik code",)}
CODE_CONTEXT = re.compile(r"passw|passcode|pin|access code|unlock code|engineering code")


def git(*a):
    return subprocess.run(["git", "-C", ROOT] + list(a), capture_output=True, text=True, check=True).stdout


def main():
    files = set(git("ls-files").splitlines())
    files |= set(git("diff", "--cached", "--name-only", "--diff-filter=ACMR").splitlines())
    files |= set(git("ls-files", "--others", "--exclude-standard").splitlines())
    literals = []
    pat = os.path.join(ROOT, "private", "scan-patterns.txt")
    if os.path.exists(pat):
        literals = [l.strip() for l in open(pat, encoding="utf-8") if l.strip() and not l.startswith("#")]
    else:
        print("note: private/scan-patterns.txt missing; literal-secret check skipped")
    hits = 0
    for f in sorted(files):
        p = os.path.join(ROOT, f)
        if not os.path.isfile(p):
            continue
        if f.replace("\\", "/").startswith("private/"):
            print("HIT %s: file under private/ is not ignored" % f); hits += 1
            continue
        if os.path.splitext(f)[1].lower() in BAD_EXT:
            print("HIT %s: vendor/binary file type" % f); hits += 1
            continue
        raw = open(p, "rb").read()
        if b"\0" in raw[:8192]:
            print("HIT %s: binary file" % f); hits += 1
            continue
        text = raw.decode("utf-8", "replace")
        fn = f.replace("\\", "/")
        self_scan = fn == "scripts/scan_public.py"
        for n, line in enumerate(text.splitlines(), 1):
            low = line.lower()
            for lit in literals:
                if lit.isdigit() and len(lit) <= 4:
                    # short codes collide with years; count them only next to access-code wording
                    if not (re.search(r"(?<!\d)%s(?!\d)" % lit, line) and CODE_CONTEXT.search(low)):
                        continue
                elif lit.lower() not in low:
                    continue
                print("HIT %s:%d: private literal (%d chars)" % (f, n, len(lit))); hits += 1
            if self_scan:
                continue
            for name, rx in RULES:
                if name in EXEMPT.get(fn, ()):
                    continue
                if rx.search(line):
                    print("HIT %s:%d: %s" % (f, n, name)); hits += 1
    print("scanned %d files, %d literal patterns, %d hits" % (len(files), len(literals), hits))
    return 1 if hits else 0


if __name__ == "__main__":
    sys.exit(main())
