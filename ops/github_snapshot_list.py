import os, re, sys, json, zipfile, shutil, hashlib, csv, datetime, subprocess, urllib.request, urllib.error
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from config.libnasty_paths import get_path

REPOS = sys.argv[2:]
DEST_ROOT = sys.argv[1]
SCRIPT_LIB = get_path("script_library", ".")
CATALOG = str(SCRIPT_LIB / "catalog.json")
README = str(SCRIPT_LIB / "README.md")
LOG = str(get_path("outputs_root", ".") / "_cleanup-log.csv")
UA = {"User-Agent": "kc-toolkit-updater", "Accept": "application/vnd.github+json"}
MAX_MB = 400
SIG = [("GNU GENERAL PUBLIC LICENSE", "Version 3", "GPL-3.0"), ("GNU GENERAL PUBLIC LICENSE", "Version 2", "GPL-2.0"),
       ("GNU LESSER GENERAL PUBLIC LICENSE", "", "LGPL"), ("MIT License", "", "MIT"), ("Permission is hereby granted, free of charge", "", "MIT"),
       ("Apache License", "", "Apache-2.0"), ("Mozilla Public License", "", "MPL-2.0"), ("unlicense", "", "Unlicense"),
       ("BSD 3-Clause", "", "BSD-3-Clause"), ("Creative Commons", "", "CC")]


def norm(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest().upper()


def api(path):
    try:
        return json.load(urllib.request.urlopen(urllib.request.Request("https://api.github.com/" + path, headers=UA), timeout=60))
    except urllib.error.HTTPError as e:
        return {"_error": e.code}


cat = json.load(open(CATALOG, encoding="utf-8"))
ids = {e.get("id"): e for e in cat["entries"]}
now = datetime.datetime.now().isoformat(timespec="seconds")
logrows, readme_lines, results = [], [], []
for repo in REPOS:
    owner, name = repo.split("/")
    r = subprocess.run(["git", "ls-remote", "https://github.com/" + repo, "HEAD"], capture_output=True, text=True, timeout=60,
                       env=dict(os.environ, GIT_TERMINAL_PROMPT="0"))
    head = r.stdout.split()[0] if r.stdout.strip() else None
    if not head:
        print("UNREACHABLE", repo, r.stderr.strip()[-200:])
        results.append({"repo": repo, "result": "unreachable"})
        continue
    meta = api("repos/" + repo)
    lic = ((meta.get("license") or {}).get("spdx_id") or "NOASSERTION") if "_error" not in meta else "unknown"
    size_mb = (meta.get("size") or 0) / 1024
    archived = meta.get("archived")
    desc = (meta.get("description") or "").strip()
    if size_mb > MAX_MB:
        print("SKIP %s %.0f MB (too big for a snapshot)" % (repo, size_mb))
        results.append({"repo": repo, "result": "skipped %.0f MB" % size_mb, "head": head, "license": lic})
        continue
    dest = os.path.join(DEST_ROOT, "%s_%s" % (name, norm(lic) if lic not in ("NOASSERTION", "unknown") else "nolicense"))
    os.makedirs(dest, exist_ok=True)
    out = os.path.join(dest, "%s-%s.zip" % (name, head[:10]))
    if not os.path.exists(out):
        tmp = out + ".part"
        with urllib.request.urlopen(urllib.request.Request("https://codeload.github.com/%s/zip/%s" % (repo, head), headers={"User-Agent": UA["User-Agent"]}), timeout=900) as resp, open(tmp, "wb") as f:
            shutil.copyfileobj(resp, f)
        if zipfile.ZipFile(tmp).testzip():
            raise SystemExit("bad zip " + repo)
        os.replace(tmp, out)
    z = zipfile.ZipFile(out)
    n = len(z.namelist())
    found = None
    if lic in ("NOASSERTION", "unknown", "NOASSERTION"):
        for e in z.namelist():
            if re.search(r"(^|/)(license|licence|copying)[^/]*$", e, re.I) and e.count("/") <= 2:
                t = z.read(e)[:4000].decode("utf-8", "ignore").lower()
                for a, b, nm in SIG:
                    if a.lower() in t and b.lower() in t:
                        found = nm
                        break
            if found:
                break
        if found:
            lic = found
    h = sha(out)
    logrows.append([now, "download", "https://github.com/%s @ %s" % (repo, head), out, h, "GitHub snapshot (KC 11-30 link); license %s; %d entries" % (lic, n)])
    ok = lic not in ("NOASSERTION", "unknown")
    eid = "github-" + norm(owner) + "-" + norm(name)
    entry = ids.get(eid) or {"id": eid}
    entry.update({
        "status": "approved-reference" if ok else "inspiration-only",
        "name": "%s (%s)" % (name, owner),
        "category": "GitHub source snapshot",
        "author": owner,
        "license": lic,
        "permission_basis": ("License %s (GitHub API or license file in snapshot); KC sent link 2026-11-30." % lic) if ok else "No license on GitHub: inspiration only, no file reuse (no-grant rule).",
        "upstream_repository": "https://github.com/" + repo,
        "upstream_commit": head,
        "upstream_description": desc,
        "archived_upstream": bool(archived),
        "local_path": out,
        "archive_sha256": h,
        "files_count": n,
        "updated": now[:10],
        "description": "%s by %s, GitHub snapshot @%s (%s)%s" % (name, owner, head[:10], lic, (" - " + desc) if desc else ""),
        "use_for": "reference/reuse per its license; ask KC before adding as a requirement",
    })
    if eid not in ids:
        cat["entries"].append(entry)
        ids[eid] = entry
    readme_lines.append("- `%s` (%s, %s) @%s%s. Catalog `%s`, %s." % (out, repo, lic, head[:10], (" - " + desc) if desc else "", eid, entry["status"]))
    results.append({"repo": repo, "result": "ok", "head": head, "license": lic, "zip": out, "mb": round(os.path.getsize(out) / 1e6, 1), "archived": archived})
    print("OK %-45s %-12s %6.1f MB %s" % (repo, lic, os.path.getsize(out) / 1e6, "(archived)" if archived else ""))

json.dump(cat, open(CATALOG, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
if readme_lines:
    with open(README, "a", encoding="utf-8") as f:
        f.write("\n## %s snapshots %s\n" % (os.path.basename(DEST_ROOT), now[:10]) + "\n".join(readme_lines) + "\n")
with open(LOG, "a", newline="", encoding="utf-8") as f:
    csv.writer(f, quoting=csv.QUOTE_ALL).writerows(logrows)
json.dump(results, open(os.path.join(DEST_ROOT, "snapshot-results-%s.json" % now[:10]), "w", encoding="utf-8"), indent=1)
