import os, sys, shutil, hashlib, csv, datetime
from pathlib import Path
_REPO_ROOT = str(Path(__file__).resolve().parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)
from config.libnasty_paths import get_path

_SOURCES = get_path("sources_root", ".")
_F_ROOT = _SOURCES.parent if str(_SOURCES) != "." else Path(".")
SRC_DIR = str(_F_ROOT / "Script(Reference)")
SRC_HTML = str(_F_ROOT / "Fallout4_Script_Reference.html")
DST = str(_SOURCES / "Tools" / "Script(Reference) 111773 v26.11.29")
LOG = str(get_path("tools_root", ".") / "_cleanup-log.csv")


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest().upper()


pairs = []
for r, _, fs in os.walk(SRC_DIR):
    for f in fs:
        s = os.path.join(r, f)
        pairs.append((s, os.path.join(DST, os.path.relpath(s, SRC_DIR))))
if os.path.exists(SRC_HTML):
    pairs.append((SRC_HTML, os.path.join(DST, "Fallout4_Script_Reference.html")))
rows = []
total = 0
for s, d in pairs:
    os.makedirs(os.path.dirname(d), exist_ok=True)
    shutil.copy2(s, d)
    a, b = sha(s), sha(d)
    if a != b:
        raise SystemExit("HASH MISMATCH " + s)
    total += os.path.getsize(s)
    rows.append([datetime.datetime.now().isoformat(timespec="seconds"), "copy-verified", s, d, a, "toolkit intake Fallout4.Script(Reference) 111773 (KC 11-29); %d bytes" % os.path.getsize(s)])
with open(LOG, "a", newline="", encoding="utf-8") as f:
    csv.writer(f, quoting=csv.QUOTE_ALL).writerows(rows)
print(len(pairs), "files", total, "bytes copied, hashes match")
