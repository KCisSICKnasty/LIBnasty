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
FILES = ["CreationKit.exe", "flowchartx32.dll", "CreationKitPrefs.ini", "imgui.ini"]


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest().upper()


def log(action, src, dst, digest, note):
    with open(LOG, "a", newline="", encoding="utf-8") as f:
        csv.writer(f).writerow([datetime.datetime.now().isoformat(timespec="seconds"), action, src, dst, digest, note])


os.makedirs(B, exist_ok=True)
for n in FILES:
    src = os.path.join(M, n)
    gdst = os.path.join(G, n)
    bdst = os.path.join(B, n)
    if not os.path.isfile(src):
        print("missing in mod", n)
        continue
    a = sha(src)
    if os.path.exists(gdst):
        print("game root already has", n, sha(gdst) == a)
        continue
    shutil.copy2(src, gdst)
    shutil.copy2(src, bdst)
    if sha(gdst) != a or sha(bdst) != a:
        print("HASH MISMATCH", n)
        continue
    log("copy", src, gdst, a, "restore Creation Kit file to game root (KC 2026-12-01)")
    log("copy", src, bdst, a, "backup before removing from Game Root Tools mod")
    os.remove(src)
    log("delete", src, "", a, "CK file returned to game root; removed from Game Root Tools mod")
    print("restored", n, a[:16], os.path.getsize(gdst))
