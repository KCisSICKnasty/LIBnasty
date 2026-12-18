import os, sys, shutil, hashlib, csv, datetime, urllib.request, json, zipfile
from pathlib import Path
_REPO_ROOT = str(Path(__file__).resolve().parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)
from config.libnasty_paths import get_path

DIR = str(get_path("sources_root", ".") / "Tools" / "fallchildren" / "FO4NativeOverlays_gpl3.0")
OLD = os.path.join(DIR, "FO4NativeOverlays-master.zip")
BK = os.path.join(str(get_path("backup_root", ".")), "Tools", "fallchildren FO4NativeOverlays")
LOG = str(get_path("tools_root", ".") / "_cleanup-log.csv")
UA = {"User-Agent": "kc-toolkit-updater"}


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest().upper()


req = urllib.request.Request("https://api.github.com/repos/fallchildren/FO4NativeOverlays/commits?per_page=5", headers=UA)
commits = json.load(urllib.request.urlopen(req, timeout=60))
for c in commits:
    print(c["sha"][:10], c["commit"]["committer"]["date"], c["commit"]["message"].splitlines()[0][:100])
head = commits[0]["sha"][:10]
date = commits[0]["commit"]["committer"]["date"][:10]
new = os.path.join(DIR, "FO4NativeOverlays-master %s %s.zip" % (date, head))
tmp = new + ".part"
with urllib.request.urlopen(urllib.request.Request("https://codeload.github.com/fallchildren/FO4NativeOverlays/zip/refs/heads/master", headers=UA), timeout=300) as r, open(tmp, "wb") as f:
    shutil.copyfileobj(r, f)
with zipfile.ZipFile(tmp) as z:
    if z.testzip():
        raise SystemExit("bad zip")
    names = z.namelist()
os.replace(tmp, new)
now = datetime.datetime.now().isoformat(timespec="seconds")
rows = [[now, "download", "https://github.com/fallchildren/FO4NativeOverlays (master %s)" % head, new, sha(new), "KC 11-30 'updated'; %d bytes, %d entries" % (os.path.getsize(new), len(names))]]
if os.path.exists(OLD):
    os.makedirs(BK, exist_ok=True)
    dst = os.path.join(BK, "FO4NativeOverlays-master 2026-11-29.zip")
    shutil.copy2(OLD, dst)
    if sha(OLD) != sha(dst):
        raise SystemExit("backup mismatch")
    if sha(OLD) == sha(new):
        print("same content as old zip")
    os.remove(OLD)
    rows.append([now, "move-verified", OLD, dst, sha(dst), "superseded by %s" % os.path.basename(new)])
with open(LOG, "a", newline="", encoding="utf-8") as f:
    csv.writer(f, quoting=csv.QUOTE_ALL).writerows(rows)
old_names = set()
print("new", new, os.path.getsize(new), sha(new)[:16])
