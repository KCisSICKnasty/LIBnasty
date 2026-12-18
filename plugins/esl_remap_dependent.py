import sys, os, struct, json, hashlib
from collections import Counter
sys.path.insert(0, os.environ.get("LIBNASTY_MERGENASTY_SRC") or os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "MERGEnasty", "src")))
from mergenasty.esp.binary import load_plugin, save_plugin, Group
from mergenasty.esp import fieldmap, xeditschema

SRC, MNAME, MAPJSON, DST = sys.argv[1:5]
idmap = {int(k, 16): int(v, 16) for k, v in json.load(open(MAPJSON)).items()}
P = load_plugin(open(SRC, "rb").read(), os.path.basename(SRC))
mi = [str(m).lower() for m in P.masters].index(MNAME.lower())
stat = Counter()


def remap(v):
    if (v >> 24) == mi and (v & 0xFFFFFF) in idmap:
        stat["ref"] += 1
        return (mi << 24) | idmap[v & 0xFFFFFF]
    return v


def fix_sub(rtype, s):
    try:
        res = fieldmap.fix_record(rtype, s.code, s.data, remap)
    except Exception:
        res = None
    if res is not None and res[1]:
        return res[0], "fieldmap"
    offs = xeditschema.formid_offsets(rtype, s.code, s.data)
    if offs is not None:
        d = s.data
        for o in offs[0]:
            d = fieldmap._remap_u32_at(d, o, remap)
        if offs[1]:
            amb = [o for o in offs[1] if (struct.unpack_from("<I", s.data, o)[0] >> 24) == mi and (struct.unpack_from("<I", s.data, o)[0] & 0xFFFFFF) in idmap]
            if amb:
                stat["AMBIGUOUS %s.%s" % (rtype.decode(), s.code.decode())] += 1
        return d, "schema"
    if res is not None:
        return res[0], "fieldmap-partial"
    hits = [o for o in range(0, len(s.data) - 3) if (struct.unpack_from("<I", s.data, o)[0] >> 24) == mi and (struct.unpack_from("<I", s.data, o)[0] & 0xFFFFFF) in idmap]
    if hits:
        stat["UNMAPPED-LAYOUT %s.%s" % (rtype.decode(), s.code.decode())] += 1
    return s.data, "none"


for r in P.iter_records():
    if (r.form_id >> 24) == mi and (r.form_id & 0xFFFFFF) in idmap:
        r.form_id = (mi << 24) | idmap[r.form_id & 0xFFFFFF]
        stat["override"] += 1
    for s in r.subrecords:
        nd, how = fix_sub(r.type, s)
        if nd != s.data:
            s.data = nd
            stat["%s %s.%s" % (how, r.type.decode(), s.code.decode())] += 1


def walk(children):
    for c in children:
        if isinstance(c, Group):
            if c.group_type in (1, 6, 7, 8, 9, 10):
                v = struct.unpack("<I", c.label)[0]
                nv = remap(v)
                if nv != v:
                    c.label = struct.pack("<I", nv)
                    stat["grup label %d" % c.group_type] += 1
            walk(c.children)


walk(P.top_groups)
out = save_plugin(P)
open(DST, "wb").write(out)
print(os.path.basename(DST), dict(stat), hashlib.sha256(out).hexdigest()[:16])
bad = [k for k in stat if k.startswith(("AMBIGUOUS", "UNMAPPED"))]
if bad:
    raise SystemExit("check layouts: %s" % bad)
