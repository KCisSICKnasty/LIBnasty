import sys, os, struct, zlib, json

TARGETS = [a.lower() for a in sys.argv[2:]]
roots = sys.argv[1].split(";")


def entries(path):
    with open(path, "rb") as f:
        h = f.read(24)
        if h[:4] != b"BTDX":
            return None
        ver, typ, count, nameoff = struct.unpack_from("<I4sIQ", h, 4)
        if typ != b"GNRL":
            return None
        extra = {2: 8, 3: 12}.get(ver, 0)
        f.seek(24 + extra)
        recs = [struct.unpack("<I4sIIQIII", f.read(36)) for _ in range(count)]
        f.seek(nameoff)
        raw = f.read()
    names = []
    p = 0
    for _ in range(count):
        n = struct.unpack_from("<H", raw, p)[0]
        names.append(raw[p + 2:p + 2 + n].decode("cp1252", "replace").replace("/", "\\").lower())
        p += 2 + n
    return recs, names


def read_file(path, rec):
    nh, ext, dh, flags, off, packed, unpacked, sent = rec
    with open(path, "rb") as f:
        f.seek(off)
        d = f.read(packed or unpacked)
    return zlib.decompress(d) if packed else d


hits = []
for root in roots:
    for dp, dn, fn in os.walk(root):
        for n in fn:
            if not n.lower().endswith(".ba2") or "texture" in n.lower():
                continue
            p = os.path.join(dp, n)
            try:
                e = entries(p)
            except Exception:
                continue
            if not e:
                continue
            recs, names = e
            for i, nm in enumerate(names):
                base = os.path.basename(nm)
                if base in TARGETS:
                    data = read_file(p, recs[i])
                    hits.append(dict(ba2=p, name=nm, bytes=len(data), strings=sorted({s.decode("latin1") for s in __import__("re").findall(rb"[A-Za-z_][A-Za-z0-9_]{3,60}", data)})))
for h in hits:
    print(h["bytes"], h["ba2"], h["name"])
json.dump(hits, open(os.path.join(os.environ.get("TEMP", "."), "ba2_script_hunt.json"), "w"), indent=1)
