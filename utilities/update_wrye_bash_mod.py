import os, sys, shutil, hashlib, csv, datetime, filecmp
from pathlib import Path
_REPO_ROOT = str(Path(__file__).resolve().parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)
from config.libnasty_paths import get_path

MOD = str(get_path("mo2_root", ".") / "mods" / "Wrye Bash" / "Root" / "Mopy")
NEW = str(get_path("sources_root", ".") / "Tools" / "Wrye Bash v315" / "Mopy")
BK = os.path.join(str(get_path("backup_root", ".")), "Wrye Bash", "superseded 2026-12-01 pre-release v315 build 2026-06-24", "Mopy")
LOG = str(get_path("tools_root", ".") / "_cleanup-log.csv")


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest().upper()


def tree(top):
    out = {}
    for r, d, fs in os.walk(top):
        for n in fs:
            p = os.path.join(r, n)
            out[os.path.relpath(p, top)] = p
    return out


def log(action, src, dst, digest, note):
    with open(LOG, "a", newline="", encoding="utf-8") as f:
        csv.writer(f).writerow([datetime.datetime.now().isoformat(timespec="seconds"), action, src, dst, digest, note])


old = tree(MOD)
assert not os.path.exists(BK)
shutil.copytree(MOD, BK)
bk = tree(BK)
assert set(bk) == set(old)
for rel in old:
    assert sha(old[rel]) == sha(bk[rel]), rel
log("copy", MOD, BK, f"{len(old)} files", "backup of pre-release Wrye Bash Mopy before v315 update")

shutil.rmtree(MOD)
shutil.copytree(NEW, MOD)
new = tree(NEW)
got = tree(MOD)
assert set(new) == set(got)
for rel in new:
    assert sha(new[rel]) == sha(got[rel]), rel
log("copy", NEW, MOD, f"{len(new)} files", "KC 2026-12-01: Wrye Bash mod updated to v315 release")
print("old files", len(old), "new files", len(got), "exe", sha(os.path.join(MOD, "Wrye Bash.exe"))[:16])
