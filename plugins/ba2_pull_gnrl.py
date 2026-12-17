import sys, struct, zlib, os

path, out_dir = sys.argv[1], sys.argv[2]
wants = {w.lower().replace("/", "\\") for w in sys.argv[3:]}
with open(path, "rb") as f:
    head = f.read(24)
    magic, ver, typ, count, nameoff = struct.unpack("<4sI4sIQ", head)
    assert typ == b"GNRL", typ
    pos = 24 + (8 if ver == 2 else 12 if ver == 3 else 0)
    f.seek(pos)
    recs = [struct.unpack("<I4sIIQIII", f.read(36)) for _ in range(count)]
    f.seek(nameoff)
    names = f.read()
    p = 0
    found = 0
    for i in range(count):
        n = struct.unpack_from("<H", names, p)[0]
        name = names[p + 2:p + 2 + n].decode("latin-1").lower().replace("/", "\\")
        p += 2 + n
        if name not in wants:
            continue
        _, _, _, _, off, psize, usize, _ = recs[i]
        f.seek(off)
        raw = f.read(psize or usize)
        data = zlib.decompress(raw) if psize else raw
        assert len(data) == usize
        dst = os.path.join(out_dir, name)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        open(dst, "wb").write(data)
        print("wrote", dst, usize)
        found += 1
print(found, "of", len(wants))
