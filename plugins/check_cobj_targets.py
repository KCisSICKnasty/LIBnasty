import sys, struct, zlib

def recs(path):
    d = open(path, 'rb').read(); h = struct.unpack_from('<I', d, 4)[0]; ms = []; q = 24
    while q < 24 + h:
        l = struct.unpack_from('<H', d, q + 4)[0]
        if d[q:q + 4] == b'MAST': ms.append(d[q + 6:q + 6 + l].rstrip(b'\0').decode('cp1252'))
        q += 6 + l
    out = {}; pos = 24 + h
    while pos + 24 <= len(d):
        sig = d[pos:pos + 4]; size = struct.unpack_from('<I', d, pos + 4)[0]
        if sig == b'GRUP': pos += 24; continue
        fl, fid = struct.unpack_from('<II', d, pos + 8)
        b = d[pos + 24:pos + 24 + size]
        if fl & 0x40000: b = zlib.decompress(b[4:])
        out[fid] = (sig.decode(), b)
        pos += 24 + size
    return ms, out

pm, pr = recs(sys.argv[1]); fm, fr = recs(sys.argv[2])
fi = pm.index('fyi.esp'); fself = len(fm)
bad = 0; ok = 0
for fid, (sig, b) in pr.items():
    if sig != 'COBJ': continue
    q = 0
    while q + 6 <= len(b):
        s = b[q:q + 4]; l = struct.unpack_from('<H', b, q + 4)[0]
        if s == b'CNAM':
            t = struct.unpack_from('<I', b, q + 6)[0]
            if t >> 24 == fi:
                key = (fself << 24) | (t & 0xFFFFFF)
                if key in fr: ok += 1; print('ok  %08X -> %s %08X' % (fid, fr[key][0], key))
                else: bad += 1; print('BAD %08X -> %08X missing in fyi.esp' % (fid, key))
        q += 6 + l
print('ok', ok, 'bad', bad)
