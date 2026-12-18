import subprocess, os, json, urllib.request, sys
from pathlib import Path
_REPO_ROOT = str(Path(__file__).resolve().parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)
from config.libnasty_paths import get_path
REPOS = sys.argv[1:]
DST = str(get_path("sources_root", ".") / "GitHub")
os.makedirs(DST, exist_ok=True)
out = []
for full in REPOS:
    owner, name = full.split("/")
    lic = "nolicense"
    try:
        req = urllib.request.Request("https://api.github.com/repos/" + full, headers={"User-Agent": "toolkit-intake"})
        d = json.load(urllib.request.urlopen(req, timeout=30))
        if d.get("license") and d["license"].get("spdx_id") not in (None, "NOASSERTION"):
            lic = d["license"]["spdx_id"].lower().replace("-", "").replace(".", "")
    except Exception as e:
        lic = "license-unknown"
    target = os.path.join(DST, f"{owner}_{name}_{lic}")
    if os.path.isdir(target):
        r = subprocess.run(["git", "-C", target, "pull", "--ff-only", "-q"], capture_output=True, text=True)
    else:
        r = subprocess.run(["git", "clone", "--depth", "1", "-q", f"https://github.com/{full}.git", target], capture_output=True, text=True)
    head = subprocess.run(["git", "-C", target, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip() if os.path.isdir(target) else ""
    out.append((full, lic, head[:10], "ok" if r.returncode == 0 else ("FAIL " + r.stderr.strip()[:150]), target))
    print(*out[-1], flush=True)
