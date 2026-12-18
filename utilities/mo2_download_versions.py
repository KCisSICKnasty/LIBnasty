import os, sys, re, collections, configparser
from pathlib import Path
_REPO_ROOT = str(Path(__file__).resolve().parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)
from config.libnasty_paths import get_path

DL = str(get_path("mo2_root", ".") / "downloads")
groups = collections.defaultdict(list)
nometa = 0
for f in os.listdir(DL):
    p = os.path.join(DL, f)
    if f.endswith(".meta") or not os.path.isfile(p):
        continue
    m = p + ".meta"
    mod, fid, removed = None, None, False
    if os.path.exists(m):
        c = configparser.RawConfigParser(strict=False)
        try:
            c.read(m, encoding="utf-8")
            g = c["General"]
            mod = g.get("modID", "0")
            fid = g.get("fileID", "0")
            removed = g.get("removed", "false").lower() == "true"
        except Exception:
            pass
    else:
        nometa += 1
    if not mod or mod == "0":
        mm = re.search(r"-(\d{3,6})-", f)
        mod = mm.group(1) if mm else None
    groups[mod or ("?" + f)].append((os.path.getmtime(p), os.path.getsize(p), f, removed, fid))

older = 0
older_n = 0
removed_sz = 0
rows = []
for mod, items in groups.items():
    for it in items:
        if it[3]:
            removed_sz += it[1]
    if mod.startswith("?") or len(items) < 2:
        continue
    names = collections.defaultdict(list)
    for it in items:
        base = re.sub(r"[-_ ]?v?\d+([._-]\d+)*.*$", "", it[2].lower())[:25]
        names[base].append(it)
    for base, its in names.items():
        if len(its) < 2:
            continue
        its.sort()
        for it in its[:-1]:
            older += it[1]
            older_n += 1
            rows.append((it[1], mod, it[2]))
rows.sort(reverse=True)
for s, mod, f in rows[:25]:
    print("%7.2f GB  %s  %s" % (s / 1e9, mod, f))
print("older same-name versions: %d files, %.1f GB" % (older_n, older / 1e9))
print("marked removed (hidden) in MO2: %.1f GB" % (removed_sz / 1e9))
print("archives without meta:", nometa)
