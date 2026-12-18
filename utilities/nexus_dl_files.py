import sys, os, json, hashlib, urllib.request, urllib.parse
from pathlib import Path
_REPO_ROOT = str(Path(__file__).resolve().parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)
from config.libnasty_paths import get_path
T = str(get_path("script_library", ".") / "Agent Work Scripts" / "Project Working Assets Tools")
sys.path.insert(0, T)
from nexus_dl import key, api

out = sys.argv[1]
os.makedirs(out, exist_ok=True)
k = key()
rows = []
for spec in sys.argv[2:]:
    parts = spec.split(":")
    game = parts[0] if len(parts) == 3 else "fallout4"
    mod, fid = int(parts[-2]), int(parts[-1])
    try:
        files = {f["file_id"]: f for f in api("games/%s/mods/%d/files.json" % (game, mod), k)["files"]}
        f = files[fid]
        dst = os.path.join(out, f["file_name"])
        links = api("games/%s/mods/%d/files/%d/download_link.json" % (game, mod, fid), k)
        url = urllib.parse.quote(links[0]["URI"], safe=":/?&=%")
        assert url.startswith("https://") and "nexus" in url.split("/")[2], "unexpected host"
        h = hashlib.md5()
        s = hashlib.sha256()
        req = urllib.request.Request(url, headers={"User-Agent": "mod-download-client/1.0"})
        with urllib.request.urlopen(req, timeout=900) as r, open(dst, "wb") as o:
            while True:
                b = r.read(1 << 20)
                if not b:
                    break
                h.update(b)
                s.update(b)
                o.write(b)
        row = {"mod": mod, "file_id": fid, "name": f.get("name"), "version": f.get("version"), "file": dst,
               "bytes": os.path.getsize(dst), "expected_bytes": f.get("size_in_bytes"),
               "md5_match": (h.hexdigest() == f["md5"].lower()) if f.get("md5") else None, "local_md5": h.hexdigest(), "sha256": s.hexdigest()}
        rows.append(row)
        print(mod, fid, os.path.basename(dst), row["bytes"], "MD5 unavailable" if row["md5_match"] is None else ("md5ok" if row["md5_match"] else "MD5 MISMATCH"))
    except Exception as e:
        print(mod, fid, "FAILED", type(e).__name__)
path = os.path.join(out, "download-receipt.json")
old = json.load(open(path)) if os.path.exists(path) else []
json.dump(old + rows, open(path, "w"), indent=2)
