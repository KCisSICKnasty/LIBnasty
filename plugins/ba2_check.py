import sys, struct, os

def check(path):
    d = open(path, 'rb').read()
    magic, ver, typ, count, nameoff = struct.unpack_from('<4sI4sIQ', d, 0)
    out = {'file': path, 'version': ver, 'type': typ.decode(), 'count': count, 'issues': []}
    names = []
    p = nameoff
    for i in range(count):
        if p + 2 > len(d):
            out['issues'].append('name table truncated'); break
        l = struct.unpack_from('<H', d, p)[0]
        names.append(d[p + 2:p + 2 + l].decode('cp1252', 'replace')); p += 2 + l
    pos = 24
    if typ == b'GNRL':
        for i in range(count):
            h, ext, dh, flags, off, psize, usize, align = struct.unpack_from('<I4sIIQIII', d, pos); pos += 36
            n = names[i] if i < len(names) else '?'
            if off + (psize or usize) > len(d):
                out['issues'].append('data out of range: ' + n)
            if usize == 0:
                out['issues'].append('zero size: ' + n)
            if n.lower().endswith('.dds'):
                out['issues'].append('dds in GNRL: ' + n)
    elif typ == b'DX10':
        for i in range(count):
            h, ext, dh, unk8, nchunks, chdr, height, width, mips, fmt, flags, tile = struct.unpack_from('<I4sIBBHHHBBBB', d, pos); pos += 24
            n = names[i] if i < len(names) else '?'
            if nchunks == 0:
                out['issues'].append('chunks count 0: ' + n)
            for c in range(nchunks):
                off, psize, usize, smip, emip, sent = struct.unpack_from('<QIIHHI', d, pos); pos += 24
                if off + (psize or usize) > len(d):
                    out['issues'].append('chunk out of range: ' + n)
    else:
        out['issues'].append('unknown type')
    return out

if __name__ == '__main__':
    for a in sys.argv[1:]:
        fs = [a] if os.path.isfile(a) else [os.path.join(r, f) for r, _, x in os.walk(a) for f in x if f.lower().endswith('.ba2')]
        for f in fs:
            o = check(f)
            print(f"{o['file']}: v{o['version']} {o['type']} {o['count']} entries, {len(o['issues'])} issues")
            for s in o['issues'][:40]:
                print('   ', s)
