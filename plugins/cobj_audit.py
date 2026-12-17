import sys, struct, zlib, collections

def parse(path):
    data = open(path, 'rb').read()
    recs = {}
    def subs(body):
        p = 0; out = []; big = None
        while p < len(body):
            s = body[p:p + 4]; l = struct.unpack_from('<H', body, p + 4)[0]
            if s == b'XXXX':
                big = struct.unpack_from('<I', body, p + 6)[0]; p += 6 + l; continue
            if big is not None:
                l = big; big = None
            out.append((s.decode('latin1'), body[p + 6:p + 6 + l])); p += 6 + l
        return out
    def walk(pos, end):
        while pos < end:
            sig = data[pos:pos + 4]; size = struct.unpack_from('<I', data, pos + 4)[0]
            if sig == b'GRUP':
                walk(pos + 24, pos + size); pos += size; continue
            flags, fid = struct.unpack_from('<II', data, pos + 8)
            body = data[pos + 24:pos + 24 + size]
            if flags & 0x40000:
                body = zlib.decompress(body[4:])
            recs[fid] = (sig.decode('latin1'), subs(body))
            pos += 24 + size
    hs = struct.unpack_from('<I', data, 4)[0]
    tes4 = subs(data[24:24 + hs])
    masters = [v.rstrip(b'\0').decode() for s, v in tes4 if s == 'MAST']
    walk(24 + hs, len(data))
    return masters, recs

masters, recs = parse(sys.argv[1])
def edid(fid):
    r = recs.get(fid)
    if not r: return '%08X' % fid
    for s, v in r[1]:
        if s == 'EDID': return v.rstrip(b'\0').decode('latin1')
    return '%08X' % fid
def fname(fid):
    r = recs.get(fid)
    if not r: return ''
    for s, v in r[1]:
        if s == 'FULL' and len(v) > 4: return v.rstrip(b'\0').decode('latin1')
    return ''
print('masters', masters)
rows = []
for fid, (sig, sub) in recs.items():
    if sig != 'COBJ': continue
    d = dict()
    ctda = []
    for s, v in sub:
        if s in ('CNAM', 'BNAM') and len(v) >= 4:
            d[s] = struct.unpack_from('<I', v)[0]
        if s == 'CTDA':
            op = v[0]; fn = struct.unpack_from('<H', v, 8)[0]; p1 = struct.unpack_from('<I', v, 12)[0]
            cv = struct.unpack_from('<f', v, 4)[0]
            ctda.append((fn, p1, op >> 5, cv))
    local = (fid >> 24) == len(masters)
    rows.append((local, edid(fid), fid, edid(d.get('BNAM', 0)), edid(d.get('CNAM', 0)), fname(d.get('CNAM', 0)), ctda))
print('COBJ total', len(rows), 'new', sum(r[0] for r in rows), 'overrides', sum(not r[0] for r in rows))
FN = {74: 'GetGlobalValue', 47: 'GetItemCount', 448: 'HasPerk', 58: 'GetStage', 59: 'GetQuestCompleted'}
for local, e, fid, bench, made, nm, ctda in sorted(rows, key=lambda r: (r[3], r[1])):
    c = '; '.join('%s(%s)' % (FN.get(f, 'fn%d' % f), edid(p)) for f, p, op, cv in ctda) or 'NO CONDITIONS'
    print('%s %08X %-45s bench=%-30s makes=%-40s %s | %s' % ('NEW' if local else 'OVR', fid, e, bench, made, nm, c))
