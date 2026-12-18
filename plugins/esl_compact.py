import sys, os, struct, hashlib
from collections import Counter
sys.path.insert(0, os.environ.get("LIBNASTY_MERGENASTY_SRC") or os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "MERGEnasty", "src")))
from mergenasty.esp.binary import load_plugin, save_plugin, Group
from mergenasty.esp import fieldmap, xeditschema

import json
SRC, DST = sys.argv[1:3]
MAPIN = sys.argv[3] if len(sys.argv) > 3 else None

raw = open(SRC, "rb").read()
P = load_plugin(raw, os.path.basename(SRC))
mi = len(P.masters)
recs = list(P.iter_records())
own = sorted({r.form_id & 0xFFFFFF for r in recs if (r.form_id >> 24) == mi})
used = set(own)
outside = [x for x in own if x < 0x800 or x > 0xFFF]
if MAPIN:
    idmap = {int(k, 16): int(v, 16) for k, v in json.load(open(MAPIN)).items()}
    if sorted(idmap) != outside:
        raise SystemExit("map does not match this plugin's outside IDs")
else:
    idmap = {}
    free = iter([x for x in range(0x800, 0x1000) if x not in used])
    for lo in outside:
        try:
            idmap[lo] = next(free)
        except StopIteration:
            raise SystemExit("not enough free ESL slots")
newset = (set(own) - set(idmap)) | set(idmap.values())
if len(newset) != len(own) or max(newset) > 0xFFF or min(newset) < 0x800:
    raise SystemExit("bad compaction result")
nxt = max(newset) + 1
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


for r in recs:
    if (r.form_id >> 24) == mi and (r.form_id & 0xFFFFFF) in idmap:
        r.form_id = (mi << 24) | idmap[r.form_id & 0xFFFFFF]
        stat["renumbered"] += 1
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
                    stat["grup label type %d" % c.group_type] += 1
            walk(c.children)


walk(P.top_groups)
for s in P.header.subrecords:
    if s.code == b"HEDR":
        cur = struct.unpack_from("<I", s.data, 8)[0]
        if (cur & 0xFFFFFF) != nxt:
            s.data = s.data[:8] + struct.pack("<I", nxt) + s.data[12:]
            stat["hedr next id"] += 1
bad = [k for k in stat if k.startswith(("AMBIGUOUS", "UNMAPPED"))]
out = save_plugin(P)
os.makedirs(os.path.dirname(DST) or ".", exist_ok=True)
json.dump({("%03X" % k): ("%03X" % v) for k, v in idmap.items()}, open(DST + ".map.json", "w"), indent=0)
os.makedirs(os.path.dirname(DST) or ".", exist_ok=True)
open(DST, "wb").write(out)
print(os.path.basename(DST), {("%03X" % k): ("%03X" % v) for k, v in idmap.items()}, dict(stat), hashlib.sha256(out).hexdigest()[:16])
if bad:
    raise SystemExit("check layouts: %s" % bad)
