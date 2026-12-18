import sys, os, struct, copy, json, hashlib
_MERGENASTY_SRC = os.environ.get("LIBNASTY_MERGENASTY_SRC") or os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "MERGEnasty", "src"))
sys.path.insert(0, _MERGENASTY_SRC)
from mergenasty.esp.binary import load_plugin, save_plugin, Group, Subrecord, Record

TEMPLATE = os.environ.get("LIBNASTY_F34_TEMPLATE", "")


def ws(s):
    b = s.encode('cp1252')
    return struct.pack('<H', len(b)) + b


def obj(fid):
    return struct.pack('<hhI', 0, -1, fid)


def tail_of(v):
    o = 6
    n = struct.unpack_from('<H', v, 4)[0]
    for _ in range(n):
        l = struct.unpack_from('<H', v, o)[0]
        o += 2 + l + 1
        pc = struct.unpack_from('<H', v, o)[0]
        o += 2
        for _ in range(pc):
            l = struct.unpack_from('<H', v, o)[0]
            o += 2 + l
            t = v[o]
            o += 2
            o = skip(v, o, t)
    return v[o:]


def skip(v, o, t):
    if t == 1:
        return o + 8
    if t == 2:
        return o + 2 + struct.unpack_from('<H', v, o)[0]
    if t in (3, 4):
        return o + 4
    if t == 5:
        return o + 1
    n = struct.unpack_from('<I', v, o)[0]
    o += 4
    for _ in range(n):
        o = skip(v, o, t - 10)
    return o


def build(out_path, masters, quest_edid, script, obj_props):
    T = load_plugin(open(TEMPLATE, 'rb').read(), 'template')
    tq = [r for r in T.iter_records() if r.type == b'QUST'][1]
    own = len(masters)
    fid = (own << 24) | 0x800
    props = b''.join(ws(n) + bytes([1, 1]) + obj(v) for n, v in obj_props)
    vmad = struct.pack('<hhH', 6, 2, 1) + ws(script) + bytes([0]) + struct.pack('<H', len(obj_props)) + props + tail_of(tq.find(b'VMAD'))
    subs = []
    for s in tq.subrecords:
        if s.code == b'EDID':
            subs.append(Subrecord(b'EDID', quest_edid.encode('cp1252') + b'\0'))
        elif s.code == b'VMAD':
            subs.append(Subrecord(b'VMAD', vmad))
        else:
            subs.append(Subrecord(s.code, s.data))
    Q = copy.deepcopy(tq)
    Q.form_id = fid
    Q.subrecords = subs
    P = copy.deepcopy(T)
    P.masters = list(masters)
    P.top_groups = [Group(label=b'QUST', group_type=0, timestamp=0, vc_info=0, unknown=0, children=[Q])]
    hs = []
    for m in masters:
        pass
    for s in P.header.subrecords:
        if s.code in (b'MAST', b'DATA', b'SNAM'):
            continue
        if s.code == b'HEDR':
            hs.append(Subrecord(b'HEDR', struct.pack('<fII', 1.0, 1, 0x801)))
            continue
        hs.append(s)
        if s.code == b'CNAM':
            for m in masters:
                hs.append(Subrecord(b'MAST', m.encode('cp1252') + b'\0'))
                hs.append(Subrecord(b'DATA', b'\0' * 8))
    P.header.subrecords = hs
    P.header.flags = 0x200
    data = save_plugin(P)
    open(out_path, 'wb').write(data)
    sge = struct.unpack_from('<H', Q.find(b'DNAM'), 0)[0] & 1
    return dict(path=out_path, sha256=hashlib.sha256(data).hexdigest(), quest='%08X' % fid, start_game_enabled=bool(sge), seq=struct.pack('<I', fid).hex())


if __name__ == '__main__':
    cfg = json.loads(sys.argv[1])
    print(json.dumps(build(cfg['out'], cfg['masters'], cfg['edid'], cfg['script'], [(n, int(v, 16)) for n, v in cfg['props']])))
