import os, sys, collections
sys.path.insert(0, os.environ.get("LIBNASTY_MERGENASTY_SRC") or os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "MERGEnasty", "src")))
from mergenasty.esp.binary import load_plugin

for path in sys.argv[1:]:
    p = load_plugin(open(path, "rb").read(), path.split("\\")[-1])
    own = len(p.masters)
    c = collections.Counter()
    ex = collections.defaultdict(list)
    for r in p.iter_records():
        kind = "new" if r.form_id >> 24 == own else "ovr:" + p.masters[r.form_id >> 24]
        c[(r.type.decode(), kind)] += 1
        if len(ex[r.type.decode()]) < 6:
            ex[r.type.decode()].append("%08X %s" % (r.form_id, (r.find(b"EDID") or b"").rstrip(b"\0").decode("latin-1")))
    print("==", path)
    print("  masters", p.masters, "ESL" if p.flags & 0x200 else "", "ESM" if p.flags & 1 else "")
    for (t, k), n in sorted(c.items()):
        print("  %-5s %-40s %d" % (t, k, n))
    for t, l in ex.items():
        print("   ", t, "|", "; ".join(l))
