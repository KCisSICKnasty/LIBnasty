import sys, struct, zlib
def delete(data, fids):
    hsize = struct.unpack_from('<I', data, 4)[0]
    head = bytearray(data[:24 + hsize])
    gone = set()
    def walk(pos, end):
        out = b''
        while pos + 24 <= end:
            sig = data[pos:pos + 4]; size = struct.unpack_from('<I', data, pos + 4)[0]
            if sig == b'GRUP':
                inner = walk(pos + 24, pos + size)
                pos += size
                if not inner:
                    continue
                hdr = bytearray(data[pos - size:pos - size + 24]); struct.pack_into('<I', hdr, 4, 24 + len(inner))
                out += bytes(hdr) + inner
                continue
            fid = struct.unpack_from('<I', data, pos + 12)[0]
            if fid in fids:
                gone.add(fid)
            else:
                out += data[pos:pos + 24 + size]
            pos += 24 + size
        return out
    body = walk(24 + hsize, len(data))
    p = 24
    while p < 24 + hsize:
        s = bytes(head[p:p + 4]); l = struct.unpack_from('<H', head, p + 4)[0]
        if s == b'HEDR':
            n = struct.unpack_from('<I', head, p + 6 + 4)[0]
            struct.pack_into('<I', head, p + 6 + 4, n - len(gone))
        p += 6 + l
    return bytes(head) + body, gone
def refs(data, fids):
    hits = []
    hsize = struct.unpack_from('<I', data, 4)[0]
    pos = 24 + hsize
    pats = {f: struct.pack('<I', f) for f in fids}
    while pos + 24 <= len(data):
        sig = data[pos:pos + 4]; size = struct.unpack_from('<I', data, pos + 4)[0]
        if sig == b'GRUP':
            pos += 24; continue
        fl, fid = struct.unpack_from('<II', data, pos + 8)
        raw = data[pos + 24:pos + 24 + size]
        body = zlib.decompress(raw[4:]) if fl & 0x40000 else raw
        for f, pt in pats.items():
            if fid != f and pt in body:
                hits.append(('%s %08X -> %08X' % (sig.decode(), fid, f)))
        pos += 24 + size
    return hits
if __name__ == '__main__':
    src, dst = sys.argv[1], sys.argv[2]
    fids = {int(x, 16) for x in sys.argv[3:]}
    data = open(src, 'rb').read()
    print('refs:', refs(data, fids))
    nd, gone = delete(data, fids)
    open(dst, 'wb').write(nd)
    print('deleted', ['%08X' % g for g in gone])
