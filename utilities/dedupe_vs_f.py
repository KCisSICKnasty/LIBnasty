import os, sys, hashlib, csv, datetime, glob, shutil
from pathlib import Path
_REPO_ROOT = str(Path(__file__).resolve().parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)
from config.libnasty_paths import get_path

_BACKUP = str(get_path("backup_root", "."))
LOG = str(get_path("tools_root", ".") / "_cleanup-log.csv")
SEARCH = [os.path.join(_BACKUP, "FCOMiC"), str(get_path("outputs_root", ".")), _BACKUP]


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 22), b""):
            h.update(b)
    return h.hexdigest().upper()


size_index = {}
for root in SEARCH:
    for r, d, fs in os.walk(root):
        for f in fs:
            if f.lower().endswith(".zip"):
                p = os.path.join(r, f)
                try:
                    size_index.setdefault(os.path.getsize(p), []).append(p)
                except OSError:
                    pass
rows, freed = [], 0
now = datetime.datetime.now().isoformat(timespec="seconds")
for p in sys.argv[1:]:
    if not os.path.isfile(p):
        continue
    s = os.path.getsize(p)
    h = sha(p)
    match = next((c for c in size_index.get(s, []) if os.path.normcase(c) != os.path.normcase(p) and sha(c) == h), None)
    if match:
        os.remove(p)
        freed += s
        rows.append([now, "delete-duplicate", p, match, h, "identical copy already on F (sha256 + size); %d bytes freed" % s])
        print("deleted dup", os.path.basename(p), "->", match)
    else:
        print("NO F COPY, kept", p)
with open(LOG, "a", newline="", encoding="utf-8") as f:
    csv.writer(f, quoting=csv.QUOTE_ALL).writerows(rows)
print("freed %.2f GB" % (freed / 1e9))
