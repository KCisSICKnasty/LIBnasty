import sys, struct, zlib, json, collections

path = sys.argv[1]
want = set(sys.argv[2].split(",")) if len(sys.argv) > 2 else {"FACT", "WRLD", "LVLN"}
out = collections.defaultdict(list)
counts = collections.Counter()
with open(path, "rb") as f:
    hdr = f.read(24)
    size = struct.unpack_from("<I", hdr, 4)[0]
    tes4 = f.read(size)
    masters = []
    p = 0
    while p < len(tes4):
        c, l = struct.unpack_from("<4sH", tes4, p)
        if c == b"MAST":
            masters.append(tes4[p + 6:p + 6 + l].rstrip(b"\0").decode())
        p += 6 + l
    print("masters", masters, "flags", hex(struct.unpack_from("<I", hdr, 8)[0]))
    while True:
        g = f.read(24)
        if len(g) < 24:
            break
        gsize = struct.unpack_from("<I", g, 4)[0]
        label = g[8:12].decode("latin-1")
        start = f.tell()
        if label not in want:
            f.seek(start + gsize - 24)
            counts[label + " (bytes)"] = gsize
            continue
        body = f.read(gsize - 24)
        q = 0
        while q < len(body):
            typ = body[q:q + 4]
            if typ == b"GRUP":
                q += 24
                continue
            dsize, flags, fid = struct.unpack_from("<III", body, q + 4)
            data = body[q + 24:q + 24 + dsize]
            q += 24 + dsize
            if flags & 0x40000:
                data = zlib.decompress(data[4:])
            subs = {}
            r = 0
            while r < len(data):
                c, l = struct.unpack_from("<4sH", data, r)
                subs.setdefault(c.decode("latin-1"), data[r + 6:r + 6 + l])
                r += 6 + l
            ed = subs.get("EDID", b"").rstrip(b"\0").decode("latin-1")
            full = subs.get("FULL", b"")
            counts[typ.decode()] += 1
            out[typ.decode()].append([hex(fid), ed])
print(dict(counts))
json.dump(out, open(sys.argv[3] if len(sys.argv) > 3 else "scan.json", "w"), indent=0)
