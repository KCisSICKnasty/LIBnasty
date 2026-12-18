import os, sys, hashlib, csv, datetime
from pathlib import Path
_REPO_ROOT = str(Path(__file__).resolve().parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)
from config.libnasty_paths import get_path

_WORK = str(get_path("workspace_root", "."))
DATA = os.environ.get("LIBNASTY_XEDIT_DATA_DIR") or os.path.join(_WORK, "_xedit_data", "Data")
GAME = str(get_path("fo4_root", ".") / "Data")
MODS = str(get_path("mo2_root", ".") / "mods")
CLEANUP_LOG = str(get_path("tools_root", ".") / "_cleanup-log.csv")
KEEP = set()


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 22), b""):
            h.update(b)
    return h.hexdigest()


index = {}
for f in os.listdir(GAME):
    index.setdefault(f.lower(), []).append(os.path.join(GAME, f))
for m in os.listdir(MODS):
    d = os.path.join(MODS, m)
    if os.path.isdir(d):
        try:
            for f in os.listdir(d):
                if f.lower().endswith((".esp", ".esm", ".esl")):
                    index.setdefault(f.lower(), []).append(os.path.join(d, f))
        except OSError:
            pass
rows, freed = [], 0
now = datetime.datetime.now().isoformat(timespec="seconds")
for f in os.listdir(DATA):
    p = os.path.join(DATA, f)
    if not os.path.isfile(p) or not f.lower().endswith((".esp", ".esm", ".esl")):
        continue
    if os.stat(p).st_nlink > 1:
        continue
    cands = [c for c in index.get(f.lower(), []) if os.path.getsize(c) == os.path.getsize(p)]
    if not cands:
        continue
    h = sha(p)
    m = next((c for c in cands if sha(c) == h), None)
    if m:
        os.remove(p)
        freed += os.path.getsize(m)
        rows.append([now, "delete-duplicate", p, m, h.upper(), "xEdit scratch copy identical to game/MO2 original"])
with open(CLEANUP_LOG, "a", newline="", encoding="utf-8") as fh:
    csv.writer(fh, quoting=csv.QUOTE_ALL).writerows(rows)
print("removed %d scratch copies, %.2f GB" % (len(rows), freed / 1e9))
