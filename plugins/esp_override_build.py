import struct, zlib

def _subs(data, h):
    q = 24; out = []
    while q < 24 + h:
        s = data[q:q + 4]; l = struct.unpack_from('<H', data, q + 4)[0]
        out.append((s, data[q + 6:q + 6 + l])); q += 6 + l
    return out

def parse_tree(data):
    h = struct.unpack_from('<I', data, 4)[0]
    def walk(pos, end):
        items = []
        while pos + 24 <= end:
            sig = data[pos:pos + 4]; size = struct.unpack_from('<I', data, pos + 4)[0]
            if sig == b'GRUP':
                items.append(('G', data[pos:pos + 24], walk(pos + 24, pos + size)))
                pos += size
            else:
                fid = struct.unpack_from('<I', data, pos + 12)[0]
                items.append(('R', fid, data[pos:pos + 24 + size]))
                pos += 24 + size
        return items
    return data[:24 + h], walk(24 + h, len(data))

def select(items, want, edit):
    out = []; i = 0
    while i < len(items):
        it = items[i]
        if it[0] == 'R':
            nxt = items[i + 1] if i + 1 < len(items) else None
            child = None
            if nxt and nxt[0] == 'G' and struct.unpack_from('<i', nxt[1], 12)[0] in (1, 6) and struct.unpack_from('<I', nxt[1], 8)[0] == it[1]:
                child = select(nxt[2], want, edit)
            if it[1] in want:
                out.append(('R', it[1], edit(it[2]) if edit else it[2]))
                if child: out.append(('G', nxt[1], child))
            elif child:
                out.append(('R', it[1], it[2])); out.append(('G', nxt[1], child))
            i += 2 if child is not None else 1
            continue
        sub = select(it[2], want, edit)
        if sub: out.append(('G', it[1], sub))
        i += 1
    return out

def serialize(items):
    b = bytearray()
    for it in items:
        if it[0] == 'R':
            b += it[2]
        else:
            inner = serialize(it[2])
            hdr = bytearray(it[1]); struct.pack_into('<I', hdr, 4, 24 + len(inner))
            b += hdr + inner
    return bytes(b)

def count(items):
    n = 0
    for it in items:
        n += 1
        if it[0] == 'G': n += count(it[2])
    return n

def build(src_path, out_path, want, master_list, edit=None, esl=True):
    data = open(src_path, 'rb').read()
    head, tree = parse_tree(data)
    sel = select(tree, set(want), edit)
    body = serialize(sel)
    recs = count(sel)
    tes4 = bytearray(head[:24])
    flags = struct.unpack_from('<I', tes4, 8)[0] & ~0x1
    if esl: flags |= 0x200
    struct.pack_into('<I', tes4, 8, flags)
    subs = bytearray()
    subs += b'HEDR' + struct.pack('<H', 12) + struct.pack('<fII', 1.0, recs, 0x800)
    subs += b'CNAM' + struct.pack('<H', len(b'kcissicknasty\0')) + b'kcissicknasty\0'
    for m in master_list:
        v = m.encode('cp1252') + b'\0'
        subs += b'MAST' + struct.pack('<H', len(v)) + v + b'DATA' + struct.pack('<H', 8) + b'\0' * 8
    struct.pack_into('<I', tes4, 4, len(subs))
    open(out_path, 'wb').write(bytes(tes4) + bytes(subs) + body)
    return recs

def masters_of(path):
    data = open(path, 'rb').read(); h = struct.unpack_from('<I', data, 4)[0]
    return [v.rstrip(b'\0').decode('cp1252') for s, v in _subs(data, h) if s == b'MAST']

def set_flags(raw, add=0, clear=0):
    r = bytearray(raw)
    f = struct.unpack_from('<I', r, 8)[0]
    struct.pack_into('<I', r, 8, (f | add) & ~clear)
    return bytes(r)
