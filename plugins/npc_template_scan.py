import sys, os, struct, zipfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from release_audit import parse_plugin, sub_iter

NAMES = ['Traits', 'Stats', 'Factions', 'Spells', 'AIData', 'AIPackages', 'ModelAnim', 'BaseData', 'Inventory', 'Script', 'DefPack', 'AttackData', 'Keywords']


def scan(name, data, out):
    info, recs = parse_plugin(data)
    own = len(info['masters'])
    for sig, fid, fl, body in recs:
        if sig != 'NPC_' or fid >> 24 != own:
            continue
        d = {}
        for s, v in sub_iter(body):
            if s in ('EDID', 'FULL'):
                d[s] = v.rstrip(b'\0').decode('cp1252', 'replace')
            elif s == 'ACBS' and len(v) >= 20:
                d['f14'] = struct.unpack_from('<H', v, 14)[0]
                d['f18'] = struct.unpack_from('<H', v, 18)[0]
            elif s == 'TPTA' and len(v) >= 52:
                d['tpta'] = struct.unpack_from('<13I', v)
            elif s == 'TPLT':
                d['tplt'] = struct.unpack_from('<I', v)[0]
            elif s == 'RNAM':
                d['race'] = struct.unpack_from('<I', v)[0]
        tp = d.get('tpta')
        if not tp or 'f14' not in d:
            continue
        set_slots = {i for i, x in enumerate(tp) if x}
        used = {i for i in range(13) if d['f14'] & (1 << i)}
        unused_slots = sorted(set_slots - used)
        traits_missing = 0 in set_slots and 0 not in used
        if traits_missing or (d['f18'] and unused_slots):
            out.append('%s %08X %-45s %-28s f14=%04X f18=%04X slots-set-not-used=%s%s' % (
                name, fid, d.get('EDID', ''), d.get('FULL', '')[:28], d['f14'], d['f18'],
                [NAMES[i] for i in unused_slots], ' TRAITS-NOT-USED' if traits_missing else ''))


if __name__ == '__main__':
    out = []
    for a in sys.argv[1:]:
        if a.lower().endswith('.zip'):
            z = zipfile.ZipFile(a)
            for i in z.infolist():
                if i.filename.lower().endswith(('.esp', '.esm', '.esl')):
                    scan(i.filename, z.read(i), out)
        else:
            scan(os.path.basename(a), open(a, 'rb').read(), out)
    print('\n'.join(out))
    print('flagged', len(out))
