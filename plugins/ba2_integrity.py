import os, sys, struct, glob

bad = 0
for p in sorted(glob.glob(os.path.join(sys.argv[1], "*.ba2"))):
    size = os.path.getsize(p)
    with open(p, "rb") as f:
        h = f.read(24)
        magic, ver, kind, count, nt = struct.unpack("<4sI4sIQ", h)
        if ver in (2, 3):
            f.read(8 if ver == 2 else 12)
        end = 0
        ok = magic == b"BTDX" and nt <= size
        if kind == b"GNRL":
            for _ in range(count):
                e = f.read(36)
                off, packed, full = struct.unpack_from("<QII", e, 16)
                end = max(end, off + (packed or full))
        else:
            for _ in range(count):
                e = f.read(24)
                nchunks = e[13]
                for _c in range(nchunks):
                    c = f.read(24)
                    off, packed, full = struct.unpack_from("<QII", c, 0)
                    end = max(end, off + (packed or full))
        ok = ok and end <= size
        if nt:
            f.seek(nt)
            names = 0
            while names < count:
                b = f.read(2)
                if len(b) < 2:
                    ok = False
                    break
                n = struct.unpack("<H", b)[0]
                if len(f.read(n)) < n:
                    ok = False
                    break
                names += 1
    bad += not ok
    print("OK " if ok else "BAD", os.path.basename(p), kind.decode(), count, "files")
print("BAD_TOTAL", bad)
