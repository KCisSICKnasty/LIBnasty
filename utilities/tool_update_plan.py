import sys, os, json
sys.path.insert(0, r"F:\Claude\Script Library\Agent Work Scripts\Project Working Assets Tools")
from nexus_dl import key, api
ids = [int(x) for x in sys.argv[1:]]
k = key()
have = {}
for root in (r"F:\Claude\Sources\Tools", r"D:\SICKnasty Suite\downloads"):
    for dp, dn, fn in os.walk(root):
        for f in fn:
            have.setdefault(f.lower(), []).append(os.path.join(dp, f))
plan = []
for m in ids:
    try:
        info = api("games/fallout4/mods/%d.json" % m, k)
        files = api("games/fallout4/mods/%d/files.json" % m, k)["files"]
    except Exception as e:
        print(m, "API FAILED", e)
        continue
    cur = [f for f in files if f["category_name"] in ("MAIN", "UPDATE", "OPTIONAL", "MISCELLANEOUS")]
    print("##", m, info.get("name"), "v", info.get("version"), "by", info.get("author"))
    for f in cur:
        got = have.get(f["file_name"].lower())
        st = "HAVE" if got else "NEW"
        print("  ", st, f["file_id"], f["category_name"], f["name"], f["version"], f["size_in_bytes"], (got or [""])[0][:90])
        if not got:
            plan.append({"mod": m, "file_id": f["file_id"], "cat": f["category_name"], "name": f["name"], "version": f["version"], "bytes": f["size_in_bytes"], "file_name": f["file_name"]})
json.dump(plan, open(r"D:\Claude\tools\tool_update_plan.json", "w"), indent=1)
print("NEW files", len(plan), "bytes", sum((p["bytes"] or 0) for p in plan))
