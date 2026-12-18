import os, sys, json, hashlib, shutil
from pathlib import Path
_REPO_ROOT = str(Path(__file__).resolve().parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)
from config.libnasty_paths import get_path
LIB = str(get_path("script_library", ".") / "Agent Work Scripts")
MAN = os.path.join(LIB, "manifest.json")
man = json.loads(open(MAN, "rb").read().decode("utf-8-sig"))
bad = {}
for e in man:
    p = e.get("library_relative_path", "").replace("/", "\\")
    if p and os.path.isfile(p) and not os.path.splitext(p)[1]:
        bad.setdefault(p, []).append(e)
fixed = missing = 0
for p, entries in bad.items():
    tmp = p + ".misnamed"
    os.rename(p, tmp)
    os.makedirs(p, exist_ok=True)
    h_tmp = hashlib.sha256(open(tmp, "rb").read()).hexdigest()
    for e in entries:
        dst = os.path.join(p, e["source_relative_path"])
        src = e["source_path"].replace("/", "\\")
        if h_tmp == e["sha256"] and not os.path.exists(dst):
            shutil.copy2(tmp, dst); fixed += 1; continue
        if os.path.isfile(src) and hashlib.sha256(open(src, "rb").read()).hexdigest() == e["sha256"]:
            shutil.copy2(src, dst); fixed += 1
        else:
            e["status"] = "missing-copy (source changed or gone)"; missing += 1
    os.remove(tmp)
    print("fixed dir", p, len(entries))
open(MAN, "wb").write(json.dumps(man, indent=1, ensure_ascii=False).replace("\n", "\r\n").encode("utf-8"))
print("restored", fixed, "missing", missing)
