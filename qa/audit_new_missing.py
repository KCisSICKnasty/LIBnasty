import sys, os, re, json, zipfile, glob, collections
from pathlib import Path
_REPO_ROOT = str(Path(__file__).resolve().parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)
from config.libnasty_paths import get_path
sys.path.insert(0, os.environ.get("LIBNASTY_MERGENASTY_SRC") or os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "MERGEnasty", "src")))
sys.path.insert(0, str(get_path("tools_root", ".")))
from mergenasty.esp.binary import load_plugin
import mod_lint as ML

audit_dir, out = sys.argv[1], sys.argv[2]
zips = {os.path.splitext(os.path.basename(z))[0]: z for z in sys.argv[3:]}
res = {}
for f in glob.glob(os.path.join(audit_dir, "* - audit.json")):
    name = os.path.basename(f)[:-len(" - audit.json")]
    j = json.load(open(f, encoding="utf-8"))
    miss = [p for p in j.get("problems", []) if p.get("area") in ("assets", "scripts") and p.get("sev") == "high"]
    if not miss or name not in zips:
        continue
    z = zipfile.ZipFile(zips[name])
    plugs = {}
    for i in z.infolist():
        if i.filename.lower().endswith((".esp", ".esm", ".esl")):
            try:
                plugs[os.path.basename(i.filename.replace("\\", "/")).lower()] = load_plugin(z.read(i), i.filename)
            except Exception:
                pass
    keep, inherited = [], 0
    for p in miss:
        m = re.match(r"(\S.*?\.es[pml]) missing (asset|script) (\S+)(?: \((\w{4}) ([0-9A-F]{8}) ?(.*)\))?", p["msg"])
        if not m or not m.group(5):
            keep.append(p["msg"])
            continue
        pn, kind, path, typ, fid = m.group(1).lower(), m.group(2), m.group(3), m.group(4), int(m.group(5), 16)
        P = plugs.get(os.path.basename(pn))
        if P is None:
            keep.append(p["msg"])
            continue
        mi = fid >> 24
        if mi < len(P.masters):
            mids = ML.master_ids(P.masters[mi])
            mr = (mids or {}).get(fid & 0xFFFFFF)
            if mr is not None:
                blob = b"".join(x.data for x in mr.subrecords).lower()
                key = path.lower().split("\\", 1)[1] if kind == "asset" else path.lower()
                if key.encode("cp1252", "ignore") in blob or key.replace("\\", "/").encode() in blob:
                    inherited += 1
                    continue
        keep.append(p["msg"])
    res[name] = dict(new_missing=keep, inherited_from_master=inherited)
    print("%-45s new %3d  inherited %3d" % (name, len(keep), inherited), flush=True)
json.dump(res, open(out, "w"), indent=1)
