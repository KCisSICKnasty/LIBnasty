import sys, struct, re
pat = re.compile(sys.argv[2], re.I)
for path in sys.argv[3:] if len(sys.argv) > 3 else []:
    pass
import glob
for path in glob.glob(sys.argv[1]):
    with open(path, "rb") as f:
        magic, ver, typ, count, nameoff = struct.unpack("<4sI4sIQ", f.read(24))
        f.seek(nameoff)
        t = f.read()
    p = 0
    for _ in range(count):
        n = struct.unpack_from("<H", t, p)[0]
        name = t[p + 2:p + 2 + n].decode("latin-1")
        p += 2 + n
        if pat.search(name):
            print(path.split("\\")[-1], name)
