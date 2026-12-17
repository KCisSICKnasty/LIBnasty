import sys, os, struct, zlib, json

def subs(body):
    p = 0; big = None
    while p + 6 <= len(body):
        s = body[p:p + 4]; l = struct.unpack_from('<H', body, p + 4)[0]
        if s == b'XXXX':
            big = struct.unpack_from('<I', body, p + 6)[0]; p += 6 + l; continue
        if big is not None:
            l = big; big = None
        yield s.decode('latin1'), body[p + 6:p + 6 + l]
        p += 6 + l

class Plugin:
    def __init__(self, path, want_cells=None, base_index=True):
        self.path = path
        self.name = os.path.basename(path)
        data = open(path, 'rb').read()
        hsize = struct.unpack_from('<I', data, 4)[0]
        self.flags = struct.unpack_from('<I', data, 8)[0]
        self.masters = [v.rstrip(b'\0').decode('cp1252') for s, v in subs(data[24:24 + hsize]) if s == 'MAST']
        self.bases = {}
        self.cells = {}
        self.refs = []
        self.edids = {}
        self._walk(data, 24 + hsize, len(data), None, want_cells, base_index)

    def g(self, fid):
        i = fid >> 24
        if i < len(self.masters):
            return (self.masters[i].lower(), fid & 0xFFFFFF)
        return (self.name.lower(), fid & 0xFFFFFF)

    def _walk(self, data, pos, end, cell, want_cells, base_index):
        while pos + 24 <= end:
            sig = data[pos:pos + 4]; size = struct.unpack_from('<I', data, pos + 4)[0]
            if sig == b'GRUP':
                label, gtype = struct.unpack_from('<Ii', data, pos + 8)
                c = cell
                if gtype in (6, 8, 9, 10):
                    c = self.g(label)
                if gtype in (8, 9, 10) and want_cells is not None and c not in want_cells:
                    pos += size; continue
                self._walk(data, pos + 24, pos + size, c, want_cells, base_index)
                pos += size; continue
            s = sig.decode('latin1')
            flags, fid = struct.unpack_from('<II', data, pos + 8)
            gid = self.g(fid)
            body = data[pos + 24:pos + 24 + size]
            pos += 24 + size
            if s in ('REFR', 'ACHR', 'PGRE', 'PHZD', 'PMIS', 'PARW', 'PBAR', 'PBEA', 'PCON', 'PFLA'):
                if flags & 0x40000:
                    body = zlib.decompress(body[4:])
                r = {'sig': s, 'fid': gid, 'cell': cell, 'flags': flags, 'base': None, 'pos': None, 'rot': None, 'edid': '', 'xesp': None, 'scale': 1.0}
                for k, v in subs(body):
                    if k == 'NAME' and len(v) >= 4:
                        r['base'] = self.g(struct.unpack_from('<I', v)[0])
                    elif k == 'DATA' and len(v) >= 24:
                        r['pos'] = struct.unpack_from('<3f', v); r['rot'] = struct.unpack_from('<3f', v, 12)
                    elif k == 'EDID':
                        r['edid'] = v.rstrip(b'\0').decode('latin1')
                    elif k == 'XESP' and len(v) >= 8:
                        r['xesp'] = (self.g(struct.unpack_from('<I', v)[0]), struct.unpack_from('<I', v, 4)[0])
                    elif k == 'XSCL':
                        r['scale'] = struct.unpack_from('<f', v)[0]
                self.refs.append(r)
            elif s == 'CELL':
                if flags & 0x40000:
                    body = zlib.decompress(body[4:])
                ed = ''
                for k, v in subs(body):
                    if k == 'EDID':
                        ed = v.rstrip(b'\0').decode('latin1'); break
                self.cells[gid] = ed
            elif base_index:
                if s in ('DOOR', 'STAT', 'MSTT', 'FURN', 'ACTI', 'CONT', 'SCOL', 'LIGH', 'MISC', 'TERM', 'IDLM', 'FLOR', 'NPC_', 'TXST', 'ARMO', 'WEAP', 'ALCH', 'BOOK', 'KEYM', 'NOTE', 'AMMO', 'SOUN', 'STAG', 'BNDS', 'PKIN', 'LVLN', 'LVLI', 'HAZD', 'ADDN', 'TREE', 'GRAS'):
                    ed = ''
                    if flags & 0x40000:
                        try: body = zlib.decompress(body[4:])
                        except Exception: body = b''
                    for k, v in subs(body):
                        if k == 'EDID':
                            ed = v.rstrip(b'\0').decode('latin1'); break
                    self.bases[gid] = (s, ed)

def fmt(g):
    return '%s:%06X' % g if g else '-'
