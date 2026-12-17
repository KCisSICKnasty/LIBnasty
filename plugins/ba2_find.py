import sys, struct, re, glob, os
rx = re.compile(sys.argv[1], re.I)
for path in sys.argv[2:]:
    for p in glob.glob(path):
        with open(p, 'rb') as f:
            magic, ver, typ, count, nameoff = struct.unpack('<4sI4sIQ', f.read(24))
            f.seek(nameoff)
            for i in range(count):
                l = struct.unpack('<H', f.read(2))[0]
                n = f.read(l).decode('cp1252', 'replace')
                if rx.search(n): print(os.path.basename(p), '|', n)
