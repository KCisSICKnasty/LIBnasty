import os, sys, hashlib, shutil, csv, datetime
from pathlib import Path
_REPO_ROOT = str(Path(__file__).resolve().parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)
from config.libnasty_paths import get_path

G = str(get_path("fo4_root", "."))
M = str(get_path("mo2_root", ".") / "mods" / "Game Root Tools (Wrye Bash, CK Tools, Papyrus Compiler)" / "Root")
B = os.path.join(str(get_path("backup_root", ".")), "Game Root Cleanup 2026-12-01", "ck-restore-2026-12-01", "mod-copies")
LOG = str(get_path("tools_root", ".") / "_cleanup-log.csv")
TOPS = ["Tools", "Papyrus Compiler"]


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest().upper()


def log(action, src, dst, digest, note):
    with open(LOG, "a", newline="", encoding="utf-8") as f:
        csv.writer(f).writerow([datetime.datetime.now().isoformat(timespec="seconds"), action, src, dst, digest, note])


ok = bad = skip = 0
for top in TOPS:
    for root, dirs, files in os.walk(os.path.join(M, top)):
        for n in files:
            src = os.path.join(root, n)
            rel = os.path.relpath(src, M)
            gdst = os.path.join(G, rel)
            bdst = os.path.join(B, rel)
            a = sha(src)
            if os.path.exists(gdst):
                print("exists", rel, sha(gdst) == a)
                skip += 1
                continue
            os.makedirs(os.path.dirname(gdst), exist_ok=True)
            os.makedirs(os.path.dirname(bdst), exist_ok=True)
            shutil.copy2(src, gdst)
            shutil.copy2(src, bdst)
            if sha(gdst) != a or sha(bdst) != a:
                print("HASH MISMATCH", rel)
                bad += 1
                continue
            log("copy", src, gdst, a, "restore Creation Kit tool file to game root (KC 2026-12-01)")
            log("copy", src, bdst, a, "backup before removing from Game Root Tools mod")
            os.remove(src)
            log("delete", src, "", a, "CK tool file returned to game root; removed from Game Root Tools mod")
            ok += 1
for top in TOPS:
    for root, dirs, files in sorted(os.walk(os.path.join(M, top)), key=lambda t: -len(t[0])):
        if not os.listdir(root):
            os.rmdir(root)
print("restored", ok, "mismatch", bad, "skipped", skip)
