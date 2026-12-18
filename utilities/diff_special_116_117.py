import os, sys, hashlib
from pathlib import Path
_REPO_ROOT = str(Path(__file__).resolve().parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)
from config.libnasty_paths import get_path
sys.path.insert(0, os.environ.get("LIBNASTY_MERGENASTY_SRC") or os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "MERGEnasty", "src")))
from mergenasty.esp.binary import load_plugin
from collections import Counter

A = str(get_path("backup_root", ".") / "SPECIAL Perk Rebalance" / "superseded 2026-12-02 1.17" / "S.P.E.C.I.A.L. 105682 1.16" / "S.P.E.C.I.A.L.esl")
B = str(get_path("sources_root", ".") / "Imported Donor Mods" / "S.P.E.C.I.A.L. 105682 1.17" / "S.P.E.C.I.A.L.esl")

def recs(path):
    p = load_plugin(open(path, "rb").read(), "S.P.E.C.I.A.L.esl")
    out = {}
    for r in p.iter_records():
        i = r.form_id >> 24
        owner = p.masters[i] if i < len(p.masters) else "SELF"
        e = r.find(b"EDID")
        body = b"".join(s.code + s.data for s in r.subrecords)
        out[(owner, r.form_id & 0xFFFFFF)] = (r.type.decode(), e.rstrip(b"\0").decode("latin1") if e else "", hashlib.md5(body).hexdigest())
    return p, out

pa, a = recs(A)
pb, b = recs(B)
print("masters 1.16", pa.masters)
print("masters 1.17", pb.masters)
print("records", len(a), "->", len(b))
add = sorted(set(b) - set(a)); rem = sorted(set(a) - set(b))
chg = sorted(k for k in set(a) & set(b) if a[k][2] != b[k][2])
print("added", len(add), Counter(b[k][0] for k in add))
for k in add: print("  +", b[k][0], k[0], "%06X" % k[1], b[k][1])
print("removed", len(rem))
for k in rem: print("  -", a[k][0], k[0], "%06X" % k[1], a[k][1])
print("changed", len(chg), Counter(b[k][0] for k in chg))
for k in chg: print("  ~", b[k][0], k[0], "%06X" % k[1], b[k][1])
