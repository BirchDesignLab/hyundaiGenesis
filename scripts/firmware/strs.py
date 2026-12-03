"""Read-only: print printable ASCII strings (>= N chars) from a file, with offsets. usage: strs.py file [minlen]"""
import sys, re
d = open(sys.argv[1], 'rb').read()
n = int(sys.argv[2]) if len(sys.argv) > 2 else 5
for m in re.finditer(rb'[\x20-\x7e]{%d,}' % n, d):
    print('%x %s' % (m.start(), m.group().decode()))
