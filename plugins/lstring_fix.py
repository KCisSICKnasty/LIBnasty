import sys, os, struct, zlib, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from esp_edit import subs, rewrite
SDIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'cache', 'strings', 'STRINGS')
LOCAL = {'FULL', 'DESC', 'SHRT', 'NNAM', 'ITXT', 'RNAM', 'ATTX', 'NAM1', 'ONAM', 'CNAM', 'TNAM', 'DNAM', 'BPTN', 'MNAM', 'FNAM', 'EPF2', 'EPFD', 'NAM3'}
SAFE = {'FULL', 'DESC', 'SHRT', 'ITXT', 'ATTX'}
CTX = {('QUST', 'NNAM'), ('QUST', 'CNAM'), ('AMMO', 'ONAM'), ('BOOK', 'CNAM'), ('INFO', 'RNAM'), ('INFO', 'NAM1'), ('ACTI', 'RNAM'), ('FLOR', 'RNAM'), ('TERM', 'RNAM'), ('PERK', 'EPF2'), ('LCTN', 'FULL'), ('MESG', 'DESC')}
tables = {}
def load(master):
    if master in tables:
        return tables[master]
    base = os.path.splitext(master)[0]
    t = {}
    for ext, kind in (('STRINGS', 0), ('DLSTRINGS', 1), ('ILSTRINGS', 1)):
        p = None
        for d in (SDIR, os.path.dirname(SDIR)):
            for f in os.listdir(d) if os.path.isdir(d) else []:
                if f.lower() == ('%s_en.%s' % (base, ext)).lower():
                    p = os.path.join(d, f)
        if not p:
            continue
        b = open(p, 'rb').read()
        n, size = struct.unpack_from('<II', b, 0)
        start = 8 + n * 8
        for k in range(n):
            sid, off = struct.unpack_from('<II', b, 8 + k * 8)
            q = start + off
            if kind:
                l = struct.unpack_from('<I', b, q)[0]
                s = b[q + 4:q + 4 + l]
            else:
                e = b.index(b'\0', q)
                s = b[q:e + 1]
            t.setdefault(sid, s.rstrip(b'\0'))
    tables[master] = t
    return t
def is_id(v):
    if len(v) != 4:
        return False
    if v[3] != 0:
        return True
    return any(not (0x20 <= c <= 0x7e) for c in v[:3]) and struct.unpack('<I', v)[0] != 0
def masters_of(data):
    hsize = struct.unpack_from('<I', data, 4)[0]
    ms = []
    for s, v in subs(data[24:24 + hsize]):
        if s == 'MAST':
            ms.append(v.rstrip(b'\0').decode('latin-1'))
    return ms
def scan(data):
    flags = struct.unpack_from('<I', data, 8)[0]
    if flags & 0x80:
        return None, []
    ms = masters_of(data)
    hits = []
    hsize = struct.unpack_from('<I', data, 4)[0]
    pos = 24 + hsize
    while pos + 24 <= len(data):
        sig = data[pos:pos + 4].decode('latin-1')
        size = struct.unpack_from('<I', data, pos + 4)[0]
        if sig == 'GRUP':
            pos += 24
            continue
        fl, fid = struct.unpack_from('<II', data, pos + 8)
        raw = data[pos + 24:pos + 24 + size]
        pos += 24 + size
        body = zlib.decompress(raw[4:]) if fl & 0x40000 else raw
        edid = ''
        for s, v in subs(body):
            if s == 'EDID':
                edid = v.rstrip(b'\0').decode('latin-1')
            if (s in SAFE or (sig, s) in CTX) and is_id(v):
                sid = struct.unpack('<I', v)[0]
                mi = fid >> 24
                order = []
                if mi < len(ms):
                    order.append(ms[mi])
                order += [m for m in ms if m not in order]
                text = None; src = None
                for m in order:
                    t = load(m)
                    if sid in t:
                        text = t[sid]; src = m
                        break
                hits.append({'fid': fid, 'sig': sig, 'edid': edid, 'sub': s, 'id': sid, 'text': text.decode('cp1252', 'replace') if text is not None else None, 'from': src})
    return ms, hits
def fix(path, out):
    data = open(path, 'rb').read()
    ms, hits = scan(data)
    if not hits:
        return hits
    by = {}
    for h in hits:
        if h['text'] is not None:
            by.setdefault(h['fid'], []).append(h)
    def mk(hs):
        def f(lst):
            for h in hs:
                for item in lst:
                    if item[0] == h['sub'] and len(item[1]) == 4 and struct.unpack('<I', item[1])[0] == h['id']:
                        item[1] = h['text'].encode('cp1252') + b'\0'
                        break
            return lst
        return f
    nd = rewrite(data, {fid: mk(hs) for fid, hs in by.items()})
    open(out, 'wb').write(nd)
    return hits
if __name__ == '__main__':
    mode = sys.argv[1]
    if mode in ('scan', 'scandir'):
        paths = sys.argv[2:]
        if mode == 'scandir':
            paths = [os.path.join(r, f) for d in sys.argv[2:] for r, _, fs in os.walk(d) for f in fs if f.lower().endswith(('.esp', '.esl', '.esm'))]
        for p in paths:
            ms, hits = scan(open(p, 'rb').read())
            print('%s: %s' % (p, 'localized' if ms is None else '%d hits' % len(hits)))
            for h in hits[:40]:
                print('   %08X %s %s %s id=%X -> %r (%s)' % (h['fid'], h['sig'], h['edid'], h['sub'], h['id'], h['text'], h['from']))
    else:
        hits = fix(sys.argv[2], sys.argv[3])
        print(len(hits), 'fixed' , sum(1 for h in hits if h['text'] is None), 'unresolved')
