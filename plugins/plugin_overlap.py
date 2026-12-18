import sys, os, glob
sys.path.insert(0, os.environ.get("LIBNASTY_MERGENASTY_SRC") or os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "MERGEnasty", "src")))
from mergenasty.esp.binary import load_plugin

def keyed(path):
    p = load_plugin(open(path, "rb").read(), os.path.basename(path))
    me = os.path.basename(path).lower()
    out = {}
    for r in p.iter_records():
        idx = r.form_id >> 24
        owner = p.masters[idx].lower() if idx < len(p.masters) else me
        edid = r.find(b"EDID")
        out[(owner, r.form_id & 0xFFFFFF)] = (r.type.decode(), edid.rstrip(b"\0").decode("latin1") if edid else "")
    return p, me, out

a_paths = sys.argv[1].split("|")
b_paths = sys.argv[2].split("|")
A, B = {}, {}
for ap in a_paths:
    p, me, k = keyed(ap)
    print("A", me, "masters:", ", ".join(p.masters))
    for kk, v in k.items():
        A[kk] = (me,) + v
for bp in b_paths:
    p, me, k = keyed(bp)
    print("B", me, "masters:", ", ".join(p.masters))
    for kk, v in k.items():
        B[kk] = (me,) + v
both = sorted(set(A) & set(B))
print("shared records:", len(both))
for kk in both[:200]:
    print("  %s:%06X %s %s | A=%s B=%s" % (kk[0], kk[1], A[kk][1], A[kk][2], A[kk][0], B[kk][0]))
