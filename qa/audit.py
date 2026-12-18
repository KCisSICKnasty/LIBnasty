import os, sys, zipfile, time, re
from pathlib import Path
_REPO_ROOT = str(Path(__file__).resolve().parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)
from config.libnasty_paths import get_path
_WORK = str(get_path("workspace_root", "."))
_TOOLS = str(get_path("tools_root", "."))
_BACKUP = str(get_path("backup_root", "."))
_F_ROOT = os.path.dirname(_BACKUP) if _BACKUP != "." else "."
sys.path.insert(0, _TOOLS)
import inventory as inv
OUT = os.path.join(inv.OUT, "AUDIT.md")
SKIP = inv.NO_D | inv.ACT | {inv.low(os.path.join(_WORK, "_to_delete")), inv.low(os.path.join(_F_ROOT, "_to_delete"))}
zero, badzip, orphan = [], [], []
cut = time.time() - 86400
def walk(p):
    try: it = list(os.scandir(p))
    except OSError: return
    names = [e.name.lower() for e in it]
    if os.path.basename(p).lower() in ("build", "_build") or re.search(r"build[\\/][^\\/]+$", p.lower()):
        pass
    parent = os.path.basename(os.path.dirname(p)).lower()
    if parent in ("build", "_build") and not any(n.endswith((".md", ".txt", ".json", ".csv")) for n in names) and p.lower().startswith("d:"):
        orphan.append(p)
    for e in it:
        if inv.is_link(e): continue
        if e.is_dir(follow_symlinks=False):
            if inv.low(e.path) not in SKIP: walk(e.path)
            continue
        try: st = e.stat(follow_symlinks=False)
        except OSError: continue
        if st.st_size == 0 and not e.name.startswith(".") and e.name.lower() not in ("__init__.py",):
            zero.append(e.path)
        elif e.name.lower().endswith(".zip") and st.st_mtime < cut:
            try:
                with zipfile.ZipFile(e.path) as z: z.namelist()
            except Exception as ex:
                badzip.append(f"{e.path} ({type(ex).__name__})")
for r in inv.ROOTS: walk(r)
root_stray = [f.name for f in os.scandir(_WORK) if f.is_file() and not f.name.lower().endswith((".md", ".csv", ".gitignore", ".clinerules")) and not f.name.lower().endswith(" tn.png")]
dupes = [["deep end", "the deep end", "thedeepend"], ["Kepler", "ask-kepler"], ["2 the teeth", os.path.join(_BACKUP, "2 the TEETH")]]
L = ["# Audit " + time.strftime("%Y-%m-%d %H:%M"), "", "Regenerate: py -I qa/audit.py. Archive check reads ZIP central directories only (no CRC pass).", "",
     f"## Zero-byte files ({len(zero)})", ""] + ["- " + z for z in zero[:400]] + (["- ... more"] if len(zero) > 400 else []) + ["",
     f"## Unreadable ZIPs ({len(badzip)})", ""] + ["- " + b for b in badzip] + ["",
     f"## Build folders with no notes/receipts at top level ({len(orphan)})", ""] + ["- " + o for o in orphan] + ["",
     "## Possible duplicate project folders", ""] + ["- " + " / ".join(d) for d in dupes] + ["",
     "## Files at workspace root outside folder policy", ""] + ["- " + s for s in root_stray] + [""]
open(OUT, "w", encoding="utf-8", newline="").write("\r\n".join(L))
print("zero", len(zero), "badzip", len(badzip), "orphan", len(orphan), "root", len(root_stray))
