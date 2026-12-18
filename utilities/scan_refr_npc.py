import os, sys, struct
from pathlib import Path
_REPO_ROOT = str(Path(__file__).resolve().parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)
from config.libnasty_paths import get_path
sys.path.insert(0, os.environ.get("LIBNASTY_MERGENASTY_SRC") or os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "MERGEnasty", "src")))
from mergenasty.esp.binary import load_plugin

ROOT = str(get_path("mo2_root", ".") / "mods")
hits = {}
scanned = 0
for d in os.listdir(ROOT):
    dp = os.path.join(ROOT, d)
    if not os.path.isdir(dp):
        continue
    for n in os.listdir(dp):
        if not n.lower().endswith((".esp", ".esm", ".esl")) or n != n.lower():
            continue
        p = os.path.join(dp, n)
        try:
            pl = load_plugin(open(p, "rb").read(), n)
        except Exception as e:
            print("SKIP", p, e)
            continue
        scanned += 1
        own = len(pl.masters)
        npcs = set()
        refrs = []
        for r in pl.iter_records():
            if r.type == b"NPC_" and (r.form_id >> 24) == own:
                npcs.add(r.form_id)
            elif r.type == b"REFR":
                nm = r.find(b"NAME")
                if nm and len(nm) == 4:
                    refrs.append((r.form_id, struct.unpack("<I", nm)[0], (r.find(b"EDID") or b"").rstrip(bytes(1)).decode("latin-1")))
        bad = [x for x in refrs if x[1] in npcs]
        if bad:
            hits[p] = bad
print("scanned", scanned)
for p, b in hits.items():
    print(p)
    for fid, base, ed in b:
        print("   REFR %08X base %08X %s" % (fid, base, ed))
