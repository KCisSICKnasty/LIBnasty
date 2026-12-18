import os, sys, csv, datetime, ctypes, json
from pathlib import Path
_REPO_ROOT = str(Path(__file__).resolve().parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)
from config.libnasty_paths import get_path

ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x4000)
SOURCES = [str(get_path("fo4_root", ".") / "Data"), str(get_path("mo2_root", ".") / "mods")]
CLEANUP_LOG = str(get_path("tools_root", ".") / "_cleanup-log.csv")
TARGETS = sys.argv[1:]
APPLY = os.environ.get("APPLY") == "1"
CHUNK = 4 << 20
MIN = 8 << 20


def same_bytes(a, b, size):
    with open(a, "rb") as fa, open(b, "rb") as fb:
        for off in (0, size // 3, (2 * size) // 3, max(0, size - CHUNK)):
            fa.seek(off); fb.seek(off)
            if fa.read(CHUNK) != fb.read(CHUNK):
                return False
    return True


def file_id(p):
    st = os.stat(p)
    return (st.st_dev, st.st_ino)


index = {}
for src in SOURCES:
    for root, dirs, files in os.walk(src):
        for f in files:
            if f.lower().endswith(".ba2"):
                p = os.path.join(root, f)
                try:
                    sz = os.path.getsize(p)
                except OSError:
                    continue
                if sz >= MIN:
                    index.setdefault((f.lower(), sz), []).append(p)
print("indexed", sum(len(v) for v in index.values()), "source BA2s", flush=True)

def is_link(p):
    try:
        return os.path.islink(p) or bool(os.stat(p, follow_symlinks=False).st_file_attributes & 0x400)
    except OSError:
        return True


rows, freed, n, nomatch = [], 0, 0, 0
for t in TARGETS:
    for root, dirs, files in os.walk(t):
        dirs[:] = [x for x in dirs if not is_link(os.path.join(root, x))]
        for f in files:
            if not f.lower().endswith(".ba2"):
                continue
            d = os.path.join(root, f)
            sz = os.path.getsize(d)
            if sz < MIN:
                continue
            cands = index.get((f.lower(), sz))
            if not cands:
                nomatch += 1
                continue
            did = file_id(d)
            if any(file_id(c) == did for c in cands):
                continue
            src = next((c for c in cands if same_bytes(c, d, sz)), None)
            if not src:
                nomatch += 1
                continue
            n += 1
            freed += sz
            if APPLY:
                tmp = d + ".relink"
                os.link(src, tmp)
                os.replace(tmp, d)
                rows.append([datetime.datetime.now().isoformat(timespec="seconds"), "relink-dupe", d, src, "", "BA2 copy replaced by hardlink to identical file (name + size + sampled bytes); %d bytes freed" % sz])
if APPLY:
    with open(CLEANUP_LOG, "a", newline="", encoding="utf-8") as fh:
        csv.writer(fh, quoting=csv.QUOTE_ALL).writerows(rows)
print("%s %d BA2 copies, %.2f GB; unmatched %d" % ("relinked" if APPLY else "would relink", n, freed / 1e9, nomatch))
