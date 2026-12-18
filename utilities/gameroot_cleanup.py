import os, sys, json, csv, hashlib, shutil, datetime, threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
_REPO_ROOT = str(Path(__file__).resolve().parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)
from config.libnasty_paths import get_path

_WORK = str(get_path("workspace_root", "."))
G = str(get_path("fo4_root", "."))
MO = str(get_path("mo2_root", "."))
OW = os.path.join(MO, "overwrite", "Root")
RB = os.path.join(MO, os.environ.get("LIBNASTY_ROOTBUILDER_DIR", r"plugins\data\RootBuilder\1_11_240_0"))
BK = os.path.join(str(get_path("backup_root", ".")), "Game Root Cleanup 2026-12-01")
CLASS = os.path.join(_WORK, "Working Notes", "Suite Review 2026-11-30", "gameroot-classify-2026-12-01.json")
LOG = str(get_path("tools_root", ".") / "_cleanup-log.csv")
TOOLMOD = os.path.join(MO, "mods", "Game Root Tools (Wrye Bash, CK Tools, Papyrus Compiler)")
RESHADE = os.path.join(MO, "mods", "ReShade", "Root")
lock = threading.Lock()


def L(p):
    p = os.path.abspath(p)
    return p if p.startswith("\\\\?\\") else "\\\\?\\" + p


def now():
    return datetime.datetime.now().isoformat(timespec="seconds")


def sha(path):
    h = hashlib.sha256()
    with open(L(path), "rb") as f:
        for b in iter(lambda: f.read(4 << 20), b""):
            h.update(b)
    return h.hexdigest().upper()


def copy_hash(src, dst):
    os.makedirs(L(os.path.dirname(dst)), exist_ok=True)
    h = hashlib.sha256()
    with open(L(src), "rb") as fi, open(L(dst), "wb") as fo:
        for b in iter(lambda: fi.read(4 << 20), b""):
            h.update(b)
            fo.write(b)
    shutil.copystat(L(src), L(dst))
    return h.hexdigest().upper()


def summary(action, path, kept, digest, result):
    with lock, open(LOG, "a", newline="", encoding="utf-8") as f:
        csv.writer(f, quoting=csv.QUOTE_ALL).writerow([now(), action, path, kept, digest, result])


class Manifest:
    def __init__(self, name):
        os.makedirs(BK, exist_ok=True)
        self.path = os.path.join(BK, name)
        self.f = open(self.path, "a", newline="", encoding="utf-8")
        self.w = csv.writer(self.f)
        self.n = 0
        self.bytes = 0
        self.fail = 0

    def row(self, *r):
        with lock:
            self.w.writerow(r)
            if r[-1] == "ok":
                self.n += 1
                self.bytes += r[3] if isinstance(r[3], int) else 0
            else:
                self.fail += 1


def move_verify(pairs, man, workers=6):
    def one(p):
        src, dst = p
        try:
            sz = os.path.getsize(L(src))
            a = copy_hash(src, dst)
            b = sha(dst)
            if a != b or os.path.getsize(L(dst)) != sz:
                man.row(src, dst, a, sz, "hash mismatch")
                return
            os.remove(L(src))
            man.row(src, dst, a, sz, "ok")
        except Exception as e:
            man.row(src, dst, "", 0, f"error {e}")
    with ThreadPoolExecutor(workers) as ex:
        list(ex.map(one, pairs))


def walk_files(top):
    for root, dirs, files in os.walk(L(top)):
        for f in files:
            yield os.path.join(root, f)[4:]


def prune_empty(top):
    for root, dirs, files in os.walk(L(top), topdown=False):
        if not os.listdir(root):
            os.rmdir(root)


def phase_tools():
    root = os.path.join(TOOLMOD, "Root")
    os.makedirs(root, exist_ok=True)
    for d in ("Mopy", "Tools", "Papyrus Compiler"):
        s = os.path.join(OW, d)
        if os.path.isdir(s):
            n = sum(1 for _ in walk_files(s))
            os.rename(L(s), L(os.path.join(root, d)))
            summary("move (same volume)", s, os.path.join(root, d), "", f"{n} files into new Root Builder mod")
    meta = os.path.join(TOOLMOD, "meta.ini")
    if not os.path.exists(meta):
        open(meta, "w", encoding="utf-8").write("[General]\r\nmodid=0\r\nversion=\r\nnewestVersion=\r\ncategory=\r\ninstallationFile=\r\nnotes=Root Builder mod: Wrye Bash (Mopy), Creation Kit Tools and Papyrus Compiler, moved out of overwrite\\Root 2026-12-01\r\n")
    print("tools mod:", TOOLMOD)


def phase_reshade():
    os.makedirs(RESHADE, exist_ok=True)
    man = Manifest("manifest-reshade-to-mod.csv")
    items = []
    for f in ("ReShade.ini", "ReShadePreset.ini"):
        items.append((os.path.join(G, f), os.path.join(RESHADE, f)))
    for f in walk_files(os.path.join(G, "reshade-shaders")):
        items.append((f, os.path.join(RESHADE, os.path.relpath(f, G))))
    move_verify([p for p in items if os.path.exists(L(p[0]))], man)
    prune_empty(os.path.join(G, "reshade-shaders")) if os.path.isdir(L(os.path.join(G, "reshade-shaders"))) else None
    if os.path.isdir(L(os.path.join(G, "reshade-shaders"))) and not os.listdir(L(os.path.join(G, "reshade-shaders"))):
        os.rmdir(L(os.path.join(G, "reshade-shaders")))
    summary("move+verify", os.path.join(G, "ReShade*.ini + reshade-shaders"), RESHADE, "", f"{man.n} ok {man.fail} failed, manifest {man.path}")
    print("reshade", man.n, man.fail)


def phase_deployed():
    cls = json.load(open(CLASS, encoding="utf-8"))
    man = Manifest("manifest-deployed-cleared.csv")
    keep = []
    for rel, sz, src in cls["files"]["deployed_same"]:
        g = os.path.join(G, rel)
        if not os.path.exists(L(g)):
            continue
        s = src
        if src.lower().startswith(OW.lower() + "\\"):
            continue
        if os.path.basename(rel).lower().startswith(("creationkit", "flowchart")) and "\\mods\\creation kit platform extended" not in src.lower():
            continue
        if os.path.exists(L(s)) and sha(g) == sha(s):
            os.remove(L(g))
            man.row(g, s, "", sz, "ok")
        else:
            keep.append((g, os.path.join(BK, "game-root", rel)))
    if keep:
        move_verify(keep, man)
    summary("clear deployed copies", G, "sources in MO2 mods", "", f"{man.n} removed/backed up, {man.fail} failed, manifest {man.path}")
    print("deployed", man.n, man.fail, "backed up", len(keep))


def phase_buildreset():
    b = os.path.join(RB, "BuildData.json")
    if os.path.exists(b):
        d = os.path.join(BK, "rootbuilder", "BuildData.json")
        os.makedirs(os.path.dirname(d), exist_ok=True)
        a = copy_hash(b, d)
        if a == sha(d):
            os.remove(b)
            summary("move+verify", b, d, a, "stale Root Builder build data reset (same as Clear)")
    print("builddata reset")


def phase_big():
    cls = json.load(open(CLASS, encoding="utf-8"))
    man = Manifest("manifest-moved-to-backup.csv")
    pairs = []
    for rel, sz, _ in cls["files"]["stray"] + cls["files"]["deployed_diff"]:
        g = os.path.join(G, rel)
        if os.path.exists(L(g)):
            pairs.append((g, os.path.join(BK, "game-root", rel)))
    for d in ("Fallout34_Work", "Backup", "Logs"):
        for f in walk_files(os.path.join(OW, d)):
            pairs.append((f, os.path.join(BK, "overwrite-root", os.path.relpath(f, OW))))
    for f in ("ckpe.log",):
        p = os.path.join(OW, f)
        if os.path.exists(L(p)):
            pairs.append((p, os.path.join(BK, "overwrite-root", f)))
    print("files to move:", len(pairs), flush=True)
    move_verify(pairs, man)
    for top in [os.path.join(G, x) for x in ("Fallout34_Work", "payload", "devkit", "files", "text", "src", "Backup", "CKPEBins", "Logs", "Mopy", "Papyrus Compiler", "Tools")] + [OW]:
        if os.path.isdir(L(top)):
            prune_empty(top)
    os.makedirs(OW, exist_ok=True)
    summary("move+verify", G + " strays + F34 installer + overwrite\\Root junk", BK, "", f"{man.n} ok ({man.bytes} bytes), {man.fail} failed, manifest {man.path}")
    print("big", man.n, man.bytes, man.fail)


if __name__ == "__main__":
    for ph in sys.argv[1:]:
        globals()["phase_" + ph]()
