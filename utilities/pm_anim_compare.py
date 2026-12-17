import sys, struct, zlib, re, collections, hashlib

path = sys.argv[1]
data = open(path, "rb").read()
magic, ver, typ, count, nameoff = struct.unpack_from("<4sI4sIQ", data, 0)
pos = 24 + (8 if ver == 2 else 12 if ver == 3 else 0)
recs = []
for i in range(count):
    nh, ext, dh, flags, off, psize, usize, align = struct.unpack_from("<I4sIIQIII", data, pos)
    pos += 36
    recs.append((off, psize, usize))
p = nameoff
names = []
for i in range(count):
    n = struct.unpack_from("<H", data, p)[0]
    names.append(data[p + 2:p + 2 + n].decode().lower().replace("/", "\\"))
    p += 2 + n
groups = collections.defaultdict(list)
for name, (off, ps, us) in zip(names, recs):
    if "pipmander" not in name or not name.endswith(".hkx"):
        continue
    raw = zlib.decompress(data[off:off + ps]) if ps else data[off:off + us]
    kind = re.sub(r"(aofcpm|pad)_[a-z0-9]+_", r"\1_*_", name.split("\\")[-1])
    norm = re.sub(rb"(aofcpm|pad)_[a-z0-9]+_(up|down|hold)", b"X", raw)
    groups[kind].append((hashlib.sha1(norm).hexdigest()[:10], len(raw), name.split("\\")[-1]))
for k, v in sorted(groups.items()):
    hs = collections.Counter(h for h, _, _ in v)
    print("%-22s %2d files, %d distinct after removing the name: %s" % (k, len(v), len(hs), dict(hs.most_common(4))))
    if len(hs) > 1:
        for h, l, n in v:
            print("     ", h, l, n)
