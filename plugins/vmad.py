import struct

def _ws(b, p):
    n = struct.unpack_from('<H', b, p)[0]
    return b[p + 2:p + 2 + n].decode('cp1252'), p + 2 + n

def _val(b, p, t, objf):
    if t == 1:
        if objf == 2:
            unused, alias, fid = struct.unpack_from('<HhI', b, p)
        else:
            fid, alias, unused = struct.unpack_from('<IhH', b, p)
        return ('obj', fid, alias), p + 8
    if t == 2:
        s, p = _ws(b, p); return ('str', s), p
    if t == 3: return ('int', struct.unpack_from('<i', b, p)[0]), p + 4
    if t == 4: return ('float', struct.unpack_from('<f', b, p)[0]), p + 4
    if t == 5: return ('bool', b[p]), p + 1
    if t in (11, 12, 13, 14, 15):
        n = struct.unpack_from('<I', b, p)[0]; p += 4; out = []
        for _ in range(n):
            v, p = _val(b, p, t - 10, objf); out.append(v)
        return ('array', t, out), p
    raise ValueError('unsupported property type %d' % t)

def parse(b):
    ver, objf, cnt = struct.unpack_from('<hhH', b, 0); p = 6
    scripts = []
    for _ in range(cnt):
        name, p = _ws(b, p); flags = b[p]; p += 1
        pc = struct.unpack_from('<H', b, p)[0]; p += 2
        props = []
        for _ in range(pc):
            pn, p = _ws(b, p); t = b[p]; st = b[p + 1]; p += 2
            v, p = _val(b, p, t, objf)
            props.append([pn, t, st, v])
        scripts.append([name, flags, props])
    return {'ver': ver, 'objf': objf, 'scripts': scripts, 'tail': b[p:]}

def _wws(s):
    e = s.encode('cp1252'); return struct.pack('<H', len(e)) + e

def _wval(v, objf):
    k = v[0]
    if k == 'obj':
        return struct.pack('<HhI', 0, v[2], v[1]) if objf == 2 else struct.pack('<IhH', v[1], v[2], 0)
    if k == 'str': return _wws(v[1])
    if k == 'int': return struct.pack('<i', v[1])
    if k == 'float': return struct.pack('<f', v[1])
    if k == 'bool': return bytes([v[1]])
    if k == 'array': return struct.pack('<I', len(v[2])) + b''.join(_wval(x, objf) for x in v[2])
    raise ValueError(k)

def build(d):
    out = struct.pack('<hhH', d['ver'], d['objf'], len(d['scripts']))
    for name, flags, props in d['scripts']:
        out += _wws(name) + bytes([flags]) + struct.pack('<H', len(props))
        for pn, t, st, v in props:
            out += _wws(pn) + bytes([t, st]) + _wval(v, d['objf'])
    return out + d['tail']
