import sys, os, struct, zlib
def iter_records(data, want_sigs=None):
    pos = 0
    n = len(data)
    stack = []
    while pos < n:
        sig = data[pos:pos+4]
        size = struct.unpack_from('<I', data, pos+4)[0]
        if sig == b'GRUP':
            pos += 24
            continue
        flags, fid = struct.unpack_from('<II', data, pos+8)
        body = data[pos+24:pos+24+size]
        pos += 24 + size
        if want_sigs and sig not in want_sigs:
            yield sig, fid, flags, None
            continue
        if flags & 0x40000:
            body = zlib.decompress(body[4:])
        yield sig, fid, flags, body
def subs(body):
    p = 0
    big = None
    while p < len(body):
        s = body[p:p+4]
        l = struct.unpack_from('<H', body, p+4)[0]
        p += 6
        if s == b'XXXX':
            big = struct.unpack_from('<I', body, p)[0]
            p += l
            continue
        if big is not None:
            l = big
            big = None
        yield s.decode('latin-1'), body[p:p+l]
        p += l
if __name__ == '__main__':
    path = sys.argv[1]
    args = sys.argv[2:]
    ids = set()
    names = set()
    for a in args:
        if a.startswith('edid:'):
            names.add(a[5:].lower())
        else:
            ids.add(int(a, 16) & 0xFFFFFF)
    data = open(path, 'rb').read()
    for sig, fid, fl, body in iter_records(data):
        if fid & 0xFFFFFF in ids or names:
            if body is None:
                continue
            edid = ''
            for s, v in subs(body):
                if s == 'EDID':
                    edid = v.rstrip(b'\0').decode('latin-1')
                    break
            if (fid & 0xFFFFFF in ids) or edid.lower() in names:
                full = ''
                for s, v in subs(body):
                    if s == 'FULL' and len(v) > 4:
                        full = v.rstrip(b'\0').decode('latin-1', 'replace')
                print('%s %08X %s %s' % (sig.decode(), fid, edid, full))
