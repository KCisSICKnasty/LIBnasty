import sys, struct, zlib, hashlib


def read(path):
    out = {}
    with open(path, "rb") as f:
        data = f.read()
    magic, ver, typ, count, nameoff = struct.unpack_from("<4sI4sIQ", data, 0)
    pos = 24 + (8 if ver == 2 else 12 if ver == 3 else 0)
    recs = []
    if typ == b"GNRL":
        for i in range(count):
            nh, ext, dh, flags, off, psize, usize, align = struct.unpack_from("<I4sIIQIII", data, pos)
            pos += 36
            recs.append([(off, psize, usize)])
    else:
        for i in range(count):
            nh, ext, dh, unk, nchunks, chdr, h, w, mips, fmt, flags, tile = struct.unpack_from("<I4sIBBHHHBBBB", data, pos)
            hdr = data[pos:pos + 24]
            pos += 24
            ch = []
            for c in range(nchunks):
                off, psize, usize, smip, emip, sent = struct.unpack_from("<QIIHHI", data, pos)
                pos += 24
                ch.append((off, psize, usize))
            recs.append([hdr[12:]] + ch)
    p = nameoff
    names = []
    for i in range(count):
        n = struct.unpack_from("<H", data, p)[0]
        names.append(data[p + 2:p + 2 + n].decode("utf-8", "replace").lower().replace("/", "\\"))
        p += 2 + n
    for name, rec in zip(names, recs):
        h = hashlib.sha1()
        size = 0
        for c in rec:
            if isinstance(c, bytes):
                h.update(c)
                continue
            off, psize, usize = c
            raw = data[off:off + (psize or usize)]
            if psize:
                raw = zlib.decompress(raw)
            h.update(raw)
            size += len(raw)
        out[name] = (h.hexdigest(), size)
    return ver, typ, out


va, ta, A = read(sys.argv[1])
vb, tb, B = read(sys.argv[2])
print("old v%d %s %d files | new v%d %s %d files" % (va, ta.decode(), len(A), vb, tb.decode(), len(B)))
for n in sorted(set(A) | set(B)):
    if n not in B:
        print("REMOVED  ", n)
    elif n not in A:
        print("ADDED    %9d %s" % (B[n][1], n))
    elif A[n][0] != B[n][0]:
        print("CHANGED  %9d -> %9d %s" % (A[n][1], B[n][1], n))
