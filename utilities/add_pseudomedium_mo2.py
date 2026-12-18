import os, sys, shutil, hashlib, csv, datetime
from pathlib import Path
_REPO_ROOT = str(Path(__file__).resolve().parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)
from config.libnasty_paths import get_path

INI = str(get_path("mo2_root", ".") / "ModOrganizer.ini")
BK = str(get_path("backup_root", ".") / "MO2 config")
LOG = str(get_path("tools_root", ".") / "_cleanup-log.csv")
OLD = b"-FO4 -PseudoESL -IKnowWhatImDoing"
NEW = b"-FO4 -PseudoESL -PseudoMedium -IKnowWhatImDoing"
KEYS = (b"6\\arguments=", b"28\\arguments=")


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest().upper()


def log(action, src, dst, digest, note):
    with open(LOG, "a", newline="", encoding="utf-8") as f:
        csv.writer(f).writerow([datetime.datetime.now().isoformat(timespec="seconds"), action, src, dst, digest, note])


os.makedirs(BK, exist_ok=True)
bk = os.path.join(BK, "ModOrganizer.ini.before-pseudomedium-" + datetime.datetime.now().strftime("%Y%m%d-%H%M%S"))
shutil.copy2(INI, bk)
assert sha(bk) == sha(INI)
log("copy", INI, bk, sha(bk), "MO2 ini backup before adding -PseudoMedium to xEdit launchers")

raw = open(INI, "rb").read()
nl = b"\r\n" if b"\r\n" in raw else b"\n"
lines = raw.split(nl)
hits = 0
for i, l in enumerate(lines):
    for k in KEYS:
        if l.startswith(k):
            assert l == k + OLD, l
            lines[i] = k + NEW
            hits += 1
assert hits == 2, hits
out = nl.join(lines)
open(INI, "wb").write(out)
assert open(INI, "rb").read() == out
log("edit", INI, "", sha(INI), "KC 2026-12-01: add -PseudoMedium to xFOEdit (6) and FO4Edit (28) launchers for xEdit 4.1.5s")
for l in lines:
    if any(l.startswith(k) for k in KEYS):
        print(l.decode())
