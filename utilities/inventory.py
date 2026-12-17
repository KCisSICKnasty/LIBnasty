import os, sys, csv, time, datetime, stat, json
sys.path.insert(0, r"D:\Claude\tools")
from describe import USE
import re

OUT = r"D:\Claude\Working Notes\Inventory"
ROOTS = [r"D:\Claude", r"F:\Claude"]
DEPTH = {r"D:\Claude": 3, r"F:\Claude": 2}
ITEM_LEVEL = [r"F:\Claude\Sources", r"F:\Claude\Resource Library", r"F:\Claude\Script Library"]
NO_DESCEND = [r"D:\Claude\previs81\game", r"D:\Claude\.git", r"D:\Claude\_lightbox\Data"]
ACTIVE = [r"D:\Claude\previs81", r"D:\Claude\wpcli\build\release-2.0.2", r"D:\Claude\wpcli\build\half-precision-2026-11-21",
          r"D:\Claude\wpcli\build\prp-ctd-2026-11-20", r"D:\Claude\radhorses\build\chariot-2026-11-20",
          r"D:\Claude\Claude outputs", r"F:\Claude\backup\Local Test Environments", r"D:\Claude\wpcli\build\corefix-2026-11-21", r"D:\Claude\necessity\build\mmf-2026-11-21", r"D:\Claude\Claude outputs\Necessity 2.0.5", r"D:\Claude\_tmp_nec", r"F:\Claude\Sources\Model and Material Fixes 111478 1.0_cc-by-nc-sa", r"F:\Claude\Sources\Imported Donor Mods\Loading Screen Ripper Fix 111629 1.00"]

def low(p): return os.path.normcase(os.path.normpath(p))
NO_D = {low(p) for p in NO_DESCEND}
ACT = {low(p) for p in ACTIVE}

def is_link(e):
    try:
        st = e.stat(follow_symlinks=False)
        return e.is_symlink() or bool(getattr(st, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)
    except OSError:
        return True

stats = {}
def walk(path):
    size = files = 0; newest = 0.0
    if low(path) in NO_D:
        stats[path] = (0, 0, 0.0, "not descended")
        return 0, 0, 0.0
    try:
        it = list(os.scandir(path))
    except OSError:
        stats[path] = (0, 0, 0.0, "unreadable"); return 0, 0, 0.0
    for e in it:
        if is_link(e):
            continue
        if e.is_dir(follow_symlinks=False):
            s, f, n = walk(e.path); size += s; files += f; newest = max(newest, n)
        else:
            try:
                st = e.stat(follow_symlinks=False)
            except OSError:
                continue
            size += st.st_size; files += 1; newest = max(newest, st.st_mtime)
    stats[path] = (size, files, newest, "")
    return size, files, newest

KW = [
    ("_to_delete", "archive", "Holding area for junk awaiting KC's final delete"),
    ("superseded", "backup", "Superseded builds or releases"),
    ("backup", "backup", "Backups and old versions"),
    ("claude outputs", "output", "Delivered or candidate release ZIPs"),
    ("working notes", "notes", "Notes, checklists, handoffs, catalogs"),
    ("permissions", "notes", "Permission screenshots and grant records"),
    ("secrets", "notes", "Private keys (never share)"),
    ("_build", "build", "Generated build output"), ("build", "build", "Build workspace and staged output"),
    ("_stage", "build", "Staging area for packaging"), ("stage", "build", "Staging area for packaging"),
    ("_out", "build", "Generated output"), ("_verify", "build", "Verification artifacts"),
    ("fomod", "build", "FOMOD installer tree"), ("sources", "source asset", "Reusable permitted assets/tools/scripts"),
    ("library", "source asset", "Indexed script/resource library"), ("tools", "tool", "Tools and helper scripts"),
    ("xedit", "tool", "xEdit or xEdit scratch data"), ("download", "archive", "Downloaded archives"),
    ("intake", "archive", "Incoming files awaiting sorting"), ("_tmp", "build", "Temporary files"),
    ("ref", "source asset", "Reference material"), ("assets", "source asset", "Assets"),
    ("scripts", "source asset", "Scripts"), ("docs", "notes", "Documentation"),
]

def classify(path, root):
    rel = os.path.relpath(path, root)
    parts = [] if rel == "." else rel.split(os.sep)
    name = parts[-1].lower() if parts else os.path.basename(root).lower()
    lp = low(path)
    if lp in ACT:
        return "active (do not touch)", "Active work folder, excluded from cleanup"
    for k, t, p in KW:
        if k == name or (len(k) > 4 and k in name):
            return t, p
    if root.startswith("D") and len(parts) == 1:
        return "project", "Project folder for " + parts[0]
    if root.startswith("F") and len(parts) >= 2 and parts[0].lower() == "backup":
        return "backup", "Backup material for " + parts[1]
    if root.startswith("F") and len(parts) >= 2 and parts[0].lower() == "sources":
        return "source asset", "Reusable source item in " + parts[1]
    if root.startswith("F") and len(parts) == 1:
        return "tool", "Storage-drive tool or resource folder"
    return "project", "Part of " + (parts[0] if parts else root)

def owner(path, root):
    rel = os.path.relpath(path, root)
    parts = [] if rel == "." else rel.split(os.sep)
    if not parts:
        return "(root)"
    if root.startswith("F") and parts[0].lower() in ("backup", "sources") and len(parts) > 1:
        return parts[1]
    return parts[0]

LOGGED = set()
NOTES = {}
def load_libs():
    try:
        for e in json.load(open(r"F:\Claude\Script Library\Agent Work Scripts\manifest.json", encoding="utf-8-sig")):
            LOGGED.add(low(os.path.dirname(e.get("source_path", "").replace("/", "\\"))))
    except Exception: pass
    try:
        NOTES.update(json.load(open(r"F:\Claude\Resource Library\resource-notes.json", encoding="utf-8")))
    except Exception: pass

def what_use(path, t, p, own):
    rel = os.path.relpath(path, "F:\\Claude") if path.lower().startswith("f:") else ""
    if rel in NOTES:
        return NOTES[rel]["description"], NOTES[rel]["use_for"]
    name = os.path.basename(path).lower()
    uses = [u for pat, u in USE if re.search(pat, name)]
    what = p + " (" + own + ")"
    if t == "backup": use = "restore or compare an older " + own + " version"
    elif t == "source asset": use = (uses[0] if uses else "reuse in Suite mods within its permissions") + " (unverified)"
    elif t == "tool": use = (uses[0] if uses else "modding tool, see fallout-4-modding references/tools.md") + " (unverified)"
    elif t == "build": use = "rebuild or verify " + own + " output; archive to F backup once superseded"
    elif t == "output": use = "deliver to KC / upload"
    elif t.startswith("active"): use = "in active use, do not touch"
    else: use = (uses[0] + " (unverified)") if uses else "working files for " + own
    return what, use

def lib_flag(path):
    lp = low(path)
    if lp.startswith(low(r"F:\Claude\Sources")) or lp.startswith(low(r"F:\Claude\Script Library")) or lp.startswith(low(r"F:\Claude\Resource Library")):
        return "in library"
    return "scripts logged" if any(x == lp or x.startswith(lp + os.sep) for x in LOGGED) else ""

def rows():
    load_libs()
    out = []
    for root in ROOTS:
        walk(root)
        for path, (s, f, n, note) in stats.items():
            if not low(path).startswith(low(root)):
                continue
            rel = os.path.relpath(path, root)
            depth = 0 if rel == "." else rel.count(os.sep) + 1
            limit = DEPTH[root]
            for il in ITEM_LEVEL:
                if low(path).startswith(low(il) + os.sep) or low(path) == low(il):
                    limit = il.count(os.sep) - root.count(os.sep) + 2
            under_active = any(low(path).startswith(a + os.sep) for a in ACT)
            if depth > limit or under_active:
                continue
            t, p = classify(path, root)
            own = owner(path, root); w_, u_ = what_use(path, t, p, own)
            out.append({"drive": root[0], "path": path, "type": t, "owner": own, "purpose": p, "what_it_is": w_, "could_be_used_for": u_, "library": lib_flag(path),
                        "size_bytes": s, "size_gb": round(s / 1024**3, 3), "files": f,
                        "newest_mtime": datetime.datetime.fromtimestamp(n).strftime("%Y-%m-%d %H:%M") if n else "",
                        "note": note})
    return sorted(out, key=lambda r: r["path"].lower())

def main():
    os.makedirs(OUT, exist_ok=True)
    rs = rows()
    with open(os.path.join(OUT, "INVENTORY.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rs[0].keys()), lineterminator="\r\n")
        w.writeheader(); w.writerows(rs)
    lines = ["# D:\\Claude and F:\\Claude inventory", "",
             "Generated " + time.strftime("%Y-%m-%d %H:%M") + " by D:\\Claude\\tools\\inventory.py. Re-run: py D:\\Claude\\tools\\inventory.py", "",
             "Depth: D to 3 levels, F to 2 levels, Sources/Resource Library/Script Library to item level. Active folders listed with sizes only.", ""]
    for drive in ("D", "F"):
        lines += ["## " + drive + ":\\Claude", ""]
        cats = sorted({r["type"] for r in rs if r["drive"] == drive})
        for c in cats:
            sel = [r for r in rs if r["drive"] == drive and r["type"] == c]
            lines += ["### " + c + " (" + str(len(sel)) + " folders)", "",
                      "| Path | Owner | What it is | Could be used for | Library | GB | Files | Newest |", "|---|---|---|---|---|---|---|---|"]
            for r in sel:
                lines.append("| %s | %s | %s | %s | %s | %.3f | %d | %s |" % (r["path"].replace("|", "/"), r["owner"].replace("|", "/"),
                             r["what_it_is"].replace("|", "/") + (" (" + r["note"] + ")" if r["note"] else ""), r["could_be_used_for"].replace("|", "/"), r["library"], r["size_gb"], r["files"], r["newest_mtime"]))
            lines.append("")
    with open(os.path.join(OUT, "INVENTORY.md"), "w", newline="", encoding="utf-8") as fh:
        fh.write("\r\n".join(lines) + "\r\n")
    print(len(rs), "rows")

if __name__ == "__main__":
    main()
