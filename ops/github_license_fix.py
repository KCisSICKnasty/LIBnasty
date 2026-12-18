import json, sys, zipfile, re
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from config.libnasty_paths import get_path

CATALOG = str(Path(sys.argv[1]) if len(sys.argv) > 1 else get_path("script_library", ".") / "catalog.json")
cat = json.load(open(CATALOG, encoding="utf-8"))
SIG = [("GNU GENERAL PUBLIC LICENSE", "Version 3", "GPL-3.0"), ("GNU GENERAL PUBLIC LICENSE", "Version 2", "GPL-2.0"),
       ("GNU LESSER GENERAL PUBLIC LICENSE", "", "LGPL"), ("MIT License", "", "MIT"), ("Apache License", "", "Apache-2.0"),
       ("Mozilla Public License", "", "MPL-2.0"), ("unlicense", "", "Unlicense"), ("Creative Commons", "", "CC")]
changed = 0
for e in cat["entries"]:
    if not e.get("id", "").startswith("github-") or e.get("license") not in ("NOASSERTION", "unknown"):
        continue
    z = zipfile.ZipFile(e["local_path"])
    lic_files = [n for n in z.namelist() if re.search(r"(^|/)(license|licence|copying)[^/]*$", n, re.I) and n.count("/") <= 2]
    found = None
    for n in lic_files:
        t = z.read(n)[:4000].decode("utf-8", "ignore")
        for a, b, name in SIG:
            if a.lower() in t.lower() and b.lower() in t.lower():
                found = (name, n)
                break
        if found:
            break
    readme = [n for n in z.namelist() if re.search(r"(^|/)readme[^/]*$", n, re.I) and n.count("/") <= 1]
    rtxt = z.read(readme[0])[:20000].decode("utf-8", "ignore") if readme else ""
    hint = re.findall(r"(?i)licen[sc]e[^\n]{0,120}", rtxt)[:2]
    print(e["upstream_repository"], "->", found, "| readme:", hint)
    if found:
        e["license"] = found[0]
        e["status"] = "approved-reference"
        e["permission_basis"] = "License file %s in snapshot (%s); GitHub API did not detect it." % (found[1], found[0])
        e["description"] = re.sub(r"\(NOASSERTION\)$", "(%s)" % found[0], e["description"])
        changed += 1
json.dump(cat, open(CATALOG, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
print("changed", changed)
