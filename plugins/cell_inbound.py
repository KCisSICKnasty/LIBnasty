import os, sys, struct, collections
from pathlib import Path
_REPO_ROOT = str(Path(__file__).resolve().parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)
from config.libnasty_paths import get_path
_TOOLS_DIR = str(get_path('tools_root', '.'))
sys.path.insert(0, _TOOLS_DIR)
import importlib.util
spec = importlib.util.spec_from_file_location('fr', os.path.join(_TOOLS_DIR, 'form_refs.py'))

def load(path):
    import zlib
    data = open(path, 'rb').read()
    hsize = struct.unpack_from('<I', data, 4)[0]
    recs = []
    def walk(pos, end, stack):
        while pos + 24 <= end:
            sig = data[pos:pos + 4]; size = struct.unpack_from('<I', data, pos + 4)[0]
            if sig == b'GRUP':
                label = struct.unpack_from('<I', data, pos + 8)[0]; gt = struct.unpack_from('<i', data, pos + 12)[0]
                walk(pos + 24, pos + size, stack + [(gt, label)]); pos += size
            else:
                flags = struct.unpack_from('<I', data, pos + 8)[0]; fid = struct.unpack_from('<I', data, pos + 12)[0]
                body = data[pos + 24:pos + 24 + size]
                if flags & 0x40000:
                    try: body = zlib.decompress(body[4:])
                    except Exception: pass
                recs.append((sig.decode(), fid, stack, body)); pos += 24 + size
    walk(24 + hsize, len(data), [])
    return recs

def edid(body):
    if body[:4] == b'EDID':
        l = struct.unpack_from('<H', body, 4)[0]
        return body[6:6 + l].rstrip(b'\0').decode('cp1252', 'replace')
    return ''

path = sys.argv[1]; cell = int(sys.argv[2], 16)
recs = load(path)
byid = {f: (s, b) for s, f, st, b in recs}
kids = [(s, f, b) for s, f, st, b in recs if any(gt in (8, 9, 10) and lab == cell for gt, lab in st)]
kidset = {f for _, f, _ in kids}
bases = collections.Counter()
for s, f, b in kids:
    p = 0
    while p + 6 <= len(b):
        sg = b[p:p + 4]; l = struct.unpack_from('<H', b, p + 4)[0]
        if sg == b'NAME':
            bid = struct.unpack_from('<I', b, p + 6)[0]
            e = edid(byid[bid][1]) if bid in byid else ''
            bases['%08X %s %s' % (bid, byid[bid][0] if bid in byid else 'master', e)] += 1
        p += 6 + l
print('refs', len(kids))
for k, v in bases.most_common(60): print('  ', v, k)
inbound = collections.defaultdict(list)
for s, f, st, b in recs:
    if f in kidset: continue
    for k in kidset:
        if struct.pack('<I', k) in b:
            inbound[k].append('%s %08X %s' % (s, f, edid(b)))
print('inbound refs to cell contents:', sum(len(v) for v in inbound.values()))
for k, v in list(inbound.items())[:30]: print('  %08X <-' % k, v[:5])
