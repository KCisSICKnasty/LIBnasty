import os, sys, shutil, hashlib, csv, datetime, json
from pathlib import Path
_REPO_ROOT = str(Path(__file__).resolve().parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)
from config.libnasty_paths import get_path
S = os.environ.get("LIBNASTY_F34_ZIPS_DIR", "")
OUT = str(get_path("outputs_root"))
BK = os.environ.get("LIBNASTY_BACKUP_ROOT") or str(Path(OUT).parent / "backup")
LOG = os.environ.get("LIBNASTY_CLEANUP_LOG") or str(get_path("tools_root") / "_cleanup-log.csv")


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 22), b""):
            h.update(b)
    return h.hexdigest().upper()


def log(action, src, dst, h, note):
    with open(LOG, "a", newline="", encoding="utf-8") as f:
        csv.writer(f).writerow([datetime.datetime.now().isoformat(timespec="seconds"), action, src, dst, h, note])


jobs = [
    ("Dreadsharks of the Commonwealth Redux 2.0.0", "Dreadsharks of the Commonwealth Redux.zip", "Dreadsharks of the Commonwealth Redux", ["SHA256.txt", "changelog.txt", "validation.json"]),
    ("Radhorses 1.0.0", "Radhorses.zip", "Radhorses", ["SHA256.txt", "changelog.txt", "verification.json"]),
]
res = {}
for folder, zname, bkname, extras in jobs:
    od = os.path.join(OUT, folder)
    old = os.path.join(od, zname)
    oh = sha(old)
    bdir = os.path.join(BK, bkname, "superseded 2026-11-30 fallout 34 patch (%s)" % oh[:8])
    os.makedirs(bdir, exist_ok=True)
    for f in [zname] + extras:
        p = os.path.join(od, f)
        if os.path.exists(p):
            shutil.copy2(p, os.path.join(bdir, f))
            assert sha(os.path.join(bdir, f)) == sha(p)
            log("copy+verify", p, os.path.join(bdir, f), sha(p), "backup before fallout 34 patch")
    new = os.path.join(S, zname)
    nh = sha(new)
    shutil.copy2(new, old + ".tmp")
    assert sha(old + ".tmp") == nh
    os.replace(old + ".tmp", old)
    assert sha(old) == nh
    open(os.path.join(od, "SHA256.txt"), "w", newline="\r\n").write("%s *%s\n" % (nh.lower(), zname))
    log("replace-verify", new, old, nh, "fallout 34 patch in FOMOD; superseded %s" % oh[:8])
    res[folder] = dict(old=oh, new=nh, bytes=os.path.getsize(old), backup=bdir)
print(json.dumps(res, indent=1))
