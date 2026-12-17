import sys, struct, zlib, os

path, want, out = sys.argv[1], sys.argv[2].lower().replace("/", "\\"), sys.argv[3]
data = open(path, "rb").read()
magic, ver, typ, count, nameoff = struct.unpack_from("<4sI4sIQ", data, 0)
pos = 24 + (8 if ver == 2 else 12 if ver == 3 else 0)
recs = []
for i in range(count):
    nh, ext, dh, unk, nchunks, chdr, h, w, mips, fmt, flags, tile = struct.unpack_from("<I4sIBBHHHBBBB", data, pos)
    pos += 24
    ch = []
    for c in range(nchunks):
        off, psize, usize, smip, emip, sent = struct.unpack_from("<QIIHHI", data, pos)
        pos += 24
        ch.append((off, psize, usize))
    recs.append((h, w, mips, fmt, ch))
p = nameoff
for i in range(count):
    n = struct.unpack_from("<H", data, p)[0]
    name = data[p + 2:p + 2 + n].decode().lower().replace("/", "\\")
    p += 2 + n
    if name != want:
        continue
    h, w, mips, fmt, ch = recs[i]
    body = b"".join(zlib.decompress(data[o:o + ps]) if ps else data[o:o + us] for o, ps, us in ch)
    dxgi = {71: 71, 72: 72, 77: 77, 98: 98, 99: 99, 80: 80, 83: 83, 28: 28, 87: 87}.get(fmt, fmt)
    hdr = struct.pack("<4sIIIIIII", b"DDS ", 124, 0x1 | 0x2 | 0x4 | 0x1000 | 0x20000, h, w, 0, 0, mips)
    hdr += b"\0" * 44
    hdr += struct.pack("<II4sIIIII", 32, 0x4, b"DX10", 0, 0, 0, 0, 0)
    hdr += struct.pack("<IIIII", 0x1000 | 0x400000, 0, 0, 0, 0)
    hdr += struct.pack("<IIIII", dxgi, 3, 0, 1, 0)
    open(out, "wb").write(hdr + body)
    print("wrote", out, w, h, "fmt", fmt)
