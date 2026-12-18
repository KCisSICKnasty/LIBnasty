import sys, os, shutil, hashlib, csv, datetime, json
from pathlib import Path
_REPO_ROOT = str(Path(__file__).resolve().parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)
from config.libnasty_paths import get_path

_WORK = str(get_path("workspace_root", "."))
_BACKUP_ROOT = str(get_path("backup_root", "."))
LOG = str(get_path("tools_root", ".") / "_cleanup-log.csv")
HANDOFF = os.path.join(_WORK, "HANDOFF.md")


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest().upper()


def log(action, src, dst, digest, note):
    with open(LOG, "a", newline="", encoding="utf-8") as f:
        csv.writer(f).writerow([datetime.datetime.now().isoformat(timespec="seconds"), action, src, dst, digest, note])


s = json.load(open(sys.argv[1], encoding="utf-8"))
outd, name, newz = s["outdir"], s["zipname"], s["newzip"]
oldz = os.path.join(outd, name)
oh = sha(oldz)
bkd = os.path.join(_BACKUP_ROOT, s["backup_mod"], "superseded 2026-12-01 %s (%s)" % (s["reason"], oh[:8]))
os.makedirs(bkd, exist_ok=True)
for n in [name] + [x for x in ("SHA256.txt", "changelog.txt") if os.path.exists(os.path.join(outd, x))]:
    a, b = os.path.join(outd, n), os.path.join(bkd, n)
    shutil.copy2(a, b)
    assert sha(a) == sha(b)
    log("copy", a, b, sha(b), "backup before %s (no version bump)" % s["reason"])
nh = sha(newz)
tmp = oldz + ".new"
shutil.copy2(newz, tmp)
assert sha(tmp) == nh
os.replace(tmp, oldz)
assert sha(oldz) == nh
log("replace", newz, oldz, nh, "KC 2026-12-01: %s; old %s backed up" % (s["reason"], oh[:8]))
sp = os.path.join(outd, "SHA256.txt")
raw = open(sp, "rb").read().decode("utf-8") if os.path.exists(sp) else ""
nl = "\r\n" if "\r\n" in raw else "\n"
lines = [l for l in raw.splitlines() if l.strip()]
hit = False
for i, l in enumerate(lines):
    if l.upper().startswith(oh) or l.rstrip().endswith(name) or (" " + name) in l:
        lines[i] = "%s  %s" % (nh, name)
        hit = True
if not hit:
    lines.append("%s  %s" % (nh, name))
open(sp, "wb").write((nl.join(lines) + nl).encode("utf-8"))
cl = os.path.join(outd, "changelog.txt")
if os.path.exists(cl):
    raw = open(cl, "rb").read().decode("utf-8")
    nl = "\r\n" if "\r\n" in raw else "\n"
    add = nl + nl.join(s["changelog"]) + nl
    if not raw.endswith(nl):
        add = nl + add
    open(cl, "wb").write((raw + add).encode("utf-8"))
with open(HANDOFF, "ab") as f:
    f.write(("\r\n- " + s["handoff"] % {"new": nh[:8], "old": oh[:8], "bk": bkd} + "\r\n").encode("utf-8"))
print(s["backup_mod"], "old", oh[:8], "new", nh[:8], "backup", bkd)
