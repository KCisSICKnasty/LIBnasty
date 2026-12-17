import sys, zipfile, struct, zlib, collections

def ba2_names(data):
    magic, ver, typ, count, nameoff = struct.unpack_from('<4sI4sIQ', data, 0)
    pos = nameoff
    names = []
    for _ in range(count):
        n = struct.unpack_from('<H', data, pos)[0]
        names.append(data[pos + 2:pos + 2 + n].decode('cp1252').replace('\\', '/').lower())
        pos += 2 + n
    return ver, typ.decode(), names

def esp_records(data):
    out = {}
    def walk(pos, end):
        while pos < end:
            sig = data[pos:pos + 4]
            size = struct.unpack_from('<I', data, pos + 4)[0]
            if sig == b'GRUP':
                walk(pos + 24, pos + size)
                pos += size
            else:
                flags, fid = struct.unpack_from('<II', data, pos + 8)
                body = data[pos + 24:pos + 24 + size]
                if flags & 0x40000:
                    body = zlib.decompress(body[4:])
                edid = ''
                if len(body) >= 6 and body[:4] == b'EDID':
                    l = struct.unpack_from('<H', body, 4)[0]
                    edid = body[6:6 + l].rstrip(b'\0').decode('cp1252', 'replace')
                out[fid] = (sig.decode(), edid, body)
                pos += 24 + size
    hsize = struct.unpack_from('<I', data, 4)[0]
    tes4 = data[24:24 + hsize]
    masters = []
    p = 0
    while p < len(tes4):
        s = tes4[p:p + 4]; l = struct.unpack_from('<H', tes4, p + 4)[0]
        if s == b'MAST':
            masters.append(tes4[p + 6:p + 6 + l].rstrip(b'\0').decode())
        p += 6 + l
    walk(24 + hsize, len(data))
    return masters, out

za, zb = zipfile.ZipFile(sys.argv[1]), zipfile.ZipFile(sys.argv[2])
for nm in ('NPC_Managertest - Main.ba2', 'NPC_Managertest - Textures.ba2'):
    va, ta, na = ba2_names(za.read(nm)); vb, tb, nb = ba2_names(zb.read(nm))
    sa, sb = set(na), set(nb)
    print('==', nm, 'v%d %s %d files -> v%d %s %d files' % (va, ta, len(na), vb, tb, len(nb)))
    add = sorted(sb - sa); rem = sorted(sa - sb)
    print('  added', len(add), 'removed', len(rem))
    dirs = collections.Counter('/'.join(x.split('/')[:-1]) for x in add)
    for d, c in sorted(dirs.items()):
        print('   +', d, c)
    for x in rem:
        print('   -', x)
ma, ra = esp_records(za.read('NPC_Managertest.esp'))
mb, rb = esp_records(zb.read('NPC_Managertest.esp'))
print('== ESP masters old', ma)
print('== ESP masters new', mb)
print('records old', len(ra), 'new', len(rb))
ca = collections.Counter(v[0] for v in ra.values()); cb = collections.Counter(v[0] for v in rb.values())
for s in sorted(set(ca) | set(cb)):
    if ca[s] != cb[s]:
        print('  ', s, ca[s], '->', cb[s])
add = [f for f in rb if f not in ra]
chg = [f for f in rb if f in ra and rb[f][2] != ra[f][2]]
rem = [f for f in ra if f not in rb]
print('new records', len(add), 'changed', len(chg), 'removed', len(rem))
def show(t, ids, src):
    by = collections.defaultdict(list)
    for f in ids:
        by[src[f][0]].append(src[f][1] or '%08X' % f)
    for s, l in sorted(by.items()):
        print('  %s %s %d: %s' % (t, s, len(l), ', '.join(sorted(l)[:40]) + (' ...' if len(l) > 40 else '')))
show('+', add, rb); show('~', chg, rb); show('-', rem, ra)
print('== bssliders old:', za.read('NPC_Managertest.bssliders').decode('cp1252', 'replace'))
print('== bssliders new:', zb.read('NPC_Managertest.bssliders').decode('cp1252', 'replace'))
