import os, sys, struct, collections
sys.path.insert(0, os.environ.get("LIBNASTY_MERGENASTY_SRC") or os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "MERGEnasty", "src")))
from mergenasty.esp.binary import load_plugin

path = sys.argv[1]
targets = [t.lower() for t in sys.argv[2:]]
P = load_plugin(open(path, "rb").read(), "x")
print(path, "masters", len(P.masters))
idx = {i: m for i, m in enumerate(P.masters) if m.lower() in targets}
print("target indexes", {i: m for i, m in idx.items()})
own = collections.Counter()
refs = collections.Counter()
samples = collections.defaultdict(list)
for r in P.iter_records():
    mi = r.form_id >> 24
    if mi in idx:
        own[idx[mi]] += 1
        if len(samples[idx[mi]]) < 8:
            samples[idx[mi]].append("OVERRIDE %s %08X %s" % (r.type.decode(), r.form_id, (r.find(b"EDID") or b"").rstrip(b"\0").decode("latin1")))
    for s in r.subrecords:
        d = s.data
        for o in range(0, len(d) - 3, 4):
            v = struct.unpack_from("<I", d, o)[0]
            if (v >> 24) in idx and (v & 0xFFFFFF) and (v & 0xFFFFFF) < 0x1000000:
                refs[idx[v >> 24]] += 1
                if len(samples[idx[v >> 24]]) < 16:
                    samples[idx[v >> 24]].append("REF in %s %08X %s.%s -> %08X" % (r.type.decode(), r.form_id, (r.find(b"EDID") or b"").rstrip(b"\0").decode("latin1"), s.code.decode(), v))
for m in idx.values():
    print(m, "overridden/owned records:", own[m], "aligned refs (approx):", refs[m])
    for x in samples[m]:
        print("   ", x)
