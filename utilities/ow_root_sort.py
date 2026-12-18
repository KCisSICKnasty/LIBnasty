import os, sys, shutil, hashlib, csv, datetime
from pathlib import Path
_REPO_ROOT = str(Path(__file__).resolve().parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)
from config.libnasty_paths import get_path

_MO2 = str(get_path("mo2_root", "."))
O = os.path.join(_MO2, "overwrite", "Root")
TOOLS = os.path.join(_MO2, "mods", "Game Root Tools (Wrye Bash, CK Tools, Papyrus Compiler)", "Root")
BK = os.path.join(str(get_path("backup_root", ".")), "Game Root Cleanup 2026-12-01", "overwrite-root-leftovers")
LOG = str(get_path("tools_root", ".") / "_cleanup-log.csv")
TO_MOD = {"creationkit.exe", "flowchartx32.dll", "creationkitprefs.ini", "imgui.ini"}


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest().upper()


def log(*r):
    with open(LOG, "a", newline="", encoding="utf-8") as f:
        csv.writer(f, quoting=csv.QUOTE_ALL).writerow([datetime.datetime.now().isoformat(timespec="seconds"), *r])


os.makedirs(BK, exist_ok=True)
for n in sorted(os.listdir(O)):
    p = os.path.join(O, n)
    if os.path.isdir(p):
        if not any(True for _ in os.scandir(p)):
            os.rmdir(p)
            log("rmdir empty", p, "", "", "empty folder in overwrite\\Root")
        continue
    h = sha(p)
    if n.lower() in TO_MOD:
        d = os.path.join(TOOLS, n)
        if os.path.exists(d):
            if sha(d) != h:
                raise SystemExit("differs in tools mod: " + d)
            os.remove(p)
            log("delete dup", p, d, h, "identical copy already in Game Root Tools mod")
            continue
        os.rename(p, d)
        log("move (same volume)", p, d, h, "CK root file into Game Root Tools mod")
    else:
        d = os.path.join(BK, n)
        shutil.copy2(p, d)
        if sha(d) != h:
            raise SystemExit("hash mismatch " + d)
        os.remove(p)
        log("move+verify", p, d, h, "overwrite\\Root leftover (log/dump/dup of ReShade mod) to F backup")
left = os.listdir(O)
print("left in overwrite\\Root:", left)
if not left:
    os.rmdir(O)
    print("overwrite\\Root removed")
