import sys, struct

src, dst, fid_hex = sys.argv[1:4]
codes = [c.encode() for c in sys.argv[4:]]
target = int(fid_hex, 16)
d = bytearray(open(src, "rb").read())


def walk(start, end, parents):
    p = start
    while p < end:
        typ = bytes(d[p:p + 4])
        size = struct.unpack_from("<I", d, p + 4)[0]
        if typ == b"GRUP":
            r = walk(p + 24, p + size, parents + [p])
            if r:
                return r
            p += size
        else:
            if struct.unpack_from("<I", d, p + 12)[0] == target:
                return p, parents
            p += 24 + size
    return None


rec, parents = walk(24 + struct.unpack_from("<I", d, 4)[0], len(d), [])
assert not struct.unpack_from("<I", d, rec + 8)[0] & 0x40000, "compressed"
size = struct.unpack_from("<I", d, rec + 4)[0]
body = bytes(d[rec + 24:rec + 24 + size])
out = b""
removed = []
q = 0
while q < len(body):
    c = body[q:q + 4]
    n = struct.unpack_from("<H", body, q + 4)[0]
    assert c != b"XXXX"
    if c in codes:
        removed.append(c.decode())
    else:
        out += body[q:q + 6 + n]
    q += 6 + n
assert q == len(body)
assert sorted(removed) == sorted(c.decode() for c in codes), removed
delta = len(body) - len(out)
d[rec + 24:rec + 24 + size] = out
struct.pack_into("<I", d, rec + 4, len(out))
for g in parents:
    struct.pack_into("<I", d, g + 4, struct.unpack_from("<I", d, g + 4)[0] - delta)
open(dst, "wb").write(d)
print("removed", removed, "from %08X" % target, "bytes", delta, "parents", len(parents))
