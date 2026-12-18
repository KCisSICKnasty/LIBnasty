import os, sys, shutil, hashlib, csv, datetime
from pathlib import Path
_REPO_ROOT = str(Path(__file__).resolve().parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)
from config.libnasty_paths import get_path

I = str(get_path("mo2_root", "."))
OLD = "Game Root Tools (Wrye Bash, CK Tools, Papyrus Compiler)"
NEW = "Wrye Bash"
ML = os.path.join(I, "profiles", "Default", "modlist.txt")
BK = os.path.join(str(get_path("backup_root", ".")), "Game Root Cleanup 2026-12-01", "profile")
LOG = str(get_path("tools_root", ".") / "_cleanup-log.csv")


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest().upper()


def log(action, src, dst, digest, note):
    with open(LOG, "a", newline="", encoding="utf-8") as f:
        csv.writer(f).writerow([datetime.datetime.now().isoformat(timespec="seconds"), action, src, dst, digest, note])


os.makedirs(BK, exist_ok=True)
bk = os.path.join(BK, "modlist.txt.before-wrye-bash-rename-" + datetime.datetime.now().strftime("%Y%m%d-%H%M%S"))
shutil.copy2(ML, bk)
assert sha(bk) == sha(ML)
log("copy", ML, bk, sha(bk), "modlist backup before Wrye Bash rename/move")

raw = open(ML, "rb").read().decode("utf-8")
lines = raw.split("\r\n")
old_line = "+" + OLD
assert lines.count(old_line) == 1 and lines.count("+Tools_separator") == 1
assert not any(l[1:] == NEW for l in lines if l)
lines.remove(old_line)
lines.insert(lines.index("+Tools_separator"), "+" + NEW)
open(ML, "wb").write("\r\n".join(lines).encode("utf-8"))

src = os.path.join(I, "mods", OLD)
dst = os.path.join(I, "mods", NEW)
assert not os.path.exists(dst)
os.rename(src, dst)
log("rename", src, dst, "", "KC 2026-12-01: rename to Wrye Bash, under Tools separator")
i = lines.index("+" + NEW)
print("\n".join(lines[i - 2:i + 2]))
print(os.listdir(os.path.join(dst, "Root")))
