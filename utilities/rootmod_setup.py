import os, sys, shutil, hashlib, csv, datetime
from pathlib import Path
_REPO_ROOT = str(Path(__file__).resolve().parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)
from config.libnasty_paths import get_path

MO = str(get_path("mo2_root", "."))
LOG = str(get_path("tools_root", ".") / "_cleanup-log.csv")
BK = os.path.join(str(get_path("backup_root", ".")), "Game Root Cleanup 2026-12-01")


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(4 << 20), b""):
            h.update(b)
    return h.hexdigest().upper()


def log(*r):
    with open(LOG, "a", newline="", encoding="utf-8") as f:
        csv.writer(f, quoting=csv.QUOTE_ALL).writerow([datetime.datetime.now().isoformat(timespec="seconds"), *r])


def copytree_verify(src, dst):
    n = 0
    for root, dirs, files in os.walk(src):
        for fn in files:
            s = os.path.join(root, fn)
            d = os.path.join(dst, os.path.relpath(s, src))
            os.makedirs(os.path.dirname(d), exist_ok=True)
            shutil.copy2(s, d)
            if sha(s) != sha(d):
                raise SystemExit("hash mismatch " + d)
            n += 1
    return n


def remove_tree(p):
    shutil.rmtree(p)


def reshade():
    r = os.path.join(MO, "mods", "ReShade")
    out = os.path.join(BK, "reshade-mod-top-level")
    os.makedirs(out, exist_ok=True)
    s = os.path.join(r, "dxgi.dll")
    if os.path.exists(s):
        h = sha(s)
        shutil.copy2(s, os.path.join(out, "dxgi.dll"))
        assert sha(os.path.join(out, "dxgi.dll")) == h
        os.remove(s)
        log("move+verify", s, os.path.join(out, "dxgi.dll"), h, "ReShade mod top-level dxgi.dll (went to Data via VFS; Root\\dxgi.dll is the real one)")
    s = os.path.join(r, "shaders")
    if os.path.isdir(s):
        n = copytree_verify(s, os.path.join(out, "shaders"))
        remove_tree(s)
        log("move+verify", s, os.path.join(out, "shaders"), "", f"{n} files: ReShade source + slim shaders duplicated in Root\\reshade-shaders (went to Data via VFS)")
    print("reshade top level now:", os.listdir(r))


def f34installer():
    src = os.environ.get("LIBNASTY_F34_INSTALLER_SRC") or str(get_path("sources_root", ".") / "Fallout34_Installer_v0.9.148")
    mod = os.path.join(MO, "mods", "Fallout 34 Installer")
    root = os.path.join(mod, "Root")
    if os.path.exists(mod):
        raise SystemExit("exists: " + mod)
    n = copytree_verify(src, root)
    open(os.path.join(mod, "meta.ini"), "w", encoding="utf-8", newline="\r\n").write(
        "[General]\nmodid=0\nversion=0.9.148\nnewestVersion=\ncategory=\ninstallationFile=\nurl=https://github.com/cobaltmods/Fallout34_Installer\nhasCustomURL=true\nnotes=Root Builder mod: Fallout 34 installer 0.9.148 (Cobalt Mods). Deploys to the Fallout 4 folder.\n")
    log("copy+verify", src, root, "", f"{n} files: Fallout 34 installer 0.9.148 as Root Builder mod (KC 12-01, F4SE-style Root method)")
    print("f34 installer files:", n)


for a in sys.argv[1:]:
    globals()[a]()
