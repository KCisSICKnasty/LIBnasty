import os, re, sys, json, zipfile, shutil, hashlib, csv, datetime, urllib.request, urllib.error
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from config.libnasty_paths import get_path

_SCRIPT_LIB = get_path("script_library", ".")
_OUTPUTS = get_path("outputs_root", ".")
_SOURCES = Path(os.environ.get("LIBNASTY_SOURCES_ROOT", str(_SCRIPT_LIB.parent / "Sources")))

APPLY = os.environ.get("APPLY") == "1"
REPORT = os.environ.get("LIBNASTY_GITHUB_REPORT", str(_OUTPUTS / "Working Notes" / "github-update-check-2026-11-30.json"))
SOURCES = str(_SOURCES)
BACKUP = os.environ.get("LIBNASTY_GITHUB_BACKUP", str(_SCRIPT_LIB.parent / "backup" / "GitHub snapshots superseded 2026-11-30"))
CATALOG = str(_SCRIPT_LIB / "catalog.json")
README = str(_SCRIPT_LIB / "README.md")
LOG = str(_OUTPUTS / "_cleanup-log.csv")
PLAN = os.environ.get("LIBNASTY_GITHUB_PLAN", str(_OUTPUTS / "Working Notes" / "github-intake-plan-2026-11-30.json"))
SKIP = {"kcissicknasty/sicknasty-fo4"}
UA = {"User-Agent": "kc-toolkit-updater", "Accept": "application/vnd.github+json"}
SEARCH_ROOTS = [SOURCES, os.path.join(SOURCES, "Tools"), os.path.join(SOURCES, "Imported Donor Mods", "downloads"),
                os.path.join(SOURCES, "Source Code & Scripts")]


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


def find_local(repo, paths):
    owner, name = repo.split("/")
    hits = []
    for p in paths:
        base = re.split(r" @| with | re-fetched| \(", p)[0].strip().rstrip("\\.")
        tail = norm(os.path.basename(base)) + norm(os.path.basename(os.path.dirname(base)))
        if norm(name)[:8] not in tail:
            continue
        if os.path.exists(base):
            hits.append(base if os.path.isdir(base) else os.path.dirname(base))
    key = norm(name)
    for root in SEARCH_ROOTS:
        if not os.path.isdir(root):
            continue
        for e in os.listdir(root):
            if norm(e).startswith(key) or (len(key) >= 6 and key in norm(e)):
                hits.append(os.path.join(root, e))
        od = os.path.join(root, owner)
        if os.path.isdir(od):
            for e in os.listdir(od):
                if key in norm(e):
                    hits.append(os.path.join(od, e))
    out = []
    for h in hits:
        h = os.path.normpath(h)
        if h not in out and os.path.normpath(SOURCES) != h:
            out.append(h)
    top = {os.path.normpath(SOURCES), os.path.normpath(os.path.join(SOURCES, "Tools"))}
    out.sort(key=lambda x: (0 if os.path.dirname(x) in top and os.path.isdir(x) else 1, len(x)))
    return out


def zip_commits(folder):
    found = {}
    items = [folder] if os.path.isfile(folder) else []
    if os.path.isdir(folder):
        for r, d, fs in os.walk(folder):
            for f in fs:
                if f.lower().endswith(".zip"):
                    items.append(os.path.join(r, f))
            if r.count(os.sep) - folder.count(os.sep) > 2:
                d[:] = []
    for z in items:
        try:
            c = zipfile.ZipFile(z).comment.decode("ascii", "ignore").strip()
            if re.fullmatch(r"[0-9a-f]{40}", c):
                found[z] = c
        except Exception:
            pass
    return found


RELEASE_TRACKED = {"fireundubh/pyro", "jindrapetrik/jpexs-decompiler", "orvid/jsonserialization", "enclaveshrew/habcr"}
_LINKS_PATH = Path(os.environ.get("LIBNASTY_LINKS_MD", str(_OUTPUTS / "Working Notes" / "Resource Catalog" / "LINKS.md")))
LINKS_TEXT = _LINKS_PATH.read_text(encoding="utf-8").lower() if _LINKS_PATH.is_file() else ""


def newest_mtime(paths):
    t = 0
    for p in paths:
        if os.path.isfile(p):
            t = max(t, os.path.getmtime(p))
        for r, d, fs in os.walk(p):
            for f in fs:
                try:
                    t = max(t, os.path.getmtime(os.path.join(r, f)))
                except OSError:
                    pass
    return t


rows = json.load(open(REPORT, encoding="utf-8"))
plan = []
for r in rows:
    repo, head = r["repo"], r["head"]
    if repo.lower() in SKIP or not head:
        continue
    local = find_local(repo, r["paths"])
    zc = {}
    for l in local:
        zc.update(zip_commits(l))
    known = set(r["recorded"]) | set(zc.values())
    current = any(head.startswith(k) or k.startswith(head[:len(k)]) for k in known) or head[:8] in LINKS_TEXT
    note = ""
    if repo.lower() in RELEASE_TRACKED:
        action = "release-tracked (skip)"
    elif not local:
        action = "add"
    elif current:
        action = "up to date"
    elif known - {k for k in known if False}:
        action = "update"
    else:
        c = api("repos/%s/commits?per_page=1" % repo)
        if isinstance(c, list) and c:
            cd = datetime.datetime.fromisoformat(c[0]["commit"]["committer"]["date"].replace("Z", "+00:00")).timestamp()
            lm = newest_mtime(local)
            note = "commit %s vs local %s" % (datetime.datetime.fromtimestamp(cd).date(), datetime.datetime.fromtimestamp(lm).date())
            action = "update" if cd > lm + 3600 else "up to date"
        else:
            action = "update"
            note = "api %s" % c
    plan.append({"repo": repo, "head": head, "local": local, "zip_commits": zc, "action": action, "note": note})
    if action != "up to date":
        print("%-24s %-40s %s %s" % (action, repo, local[0] if local else "", note))

if not APPLY:
    json.dump(plan, open(PLAN, "w", encoding="utf-8"), indent=1)
    print("plan written", PLAN)
    sys.exit()

cat = json.load(open(CATALOG, encoding="utf-8"))
ids = {e.get("id"): e for e in cat["entries"]}
logrows, readme_lines, done = [], [], []
now = datetime.datetime.now().isoformat(timespec="seconds")
for p in plan:
    if p["action"] not in ("add", "update"):
        continue
    repo, head = p["repo"], p["head"]
    owner, name = repo.split("/")
    meta = api("repos/" + repo)
    lic = ((meta.get("license") or {}).get("spdx_id") or "NOASSERTION") if "_error" not in meta else "unknown"
    size_mb = (meta.get("size") or 0) / 1024
    if size_mb > 400:
        print("SKIP too big", repo, "%.0f MB" % size_mb)
        done.append({"repo": repo, "result": "skipped, %.0f MB" % size_mb})
        continue
    if p["local"]:
        dest = p["local"][0]
        if os.path.isfile(dest):
            dest = os.path.dirname(dest)
    else:
        dest = os.path.join(SOURCES, "%s_%s" % (name, lic.lower().replace("-", "").replace(".", "") if lic != "NOASSERTION" else "nolicense"))
    os.makedirs(dest, exist_ok=True)
    out = os.path.join(dest, "%s-%s.zip" % (name, head[:10]))
    tmp = out + ".part"
    url = "https://codeload.github.com/%s/zip/%s" % (repo, head)
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA["User-Agent"]}), timeout=600) as resp, open(tmp, "wb") as f:
        shutil.copyfileobj(resp, f)
    zf = zipfile.ZipFile(tmp)
    if zf.testzip():
        raise SystemExit("bad zip " + repo)
    n = len(zf.namelist())
    zf.close()
    os.replace(tmp, out)
    h = sha(out)
    logrows.append([now, "download", "https://github.com/%s @ %s" % (repo, head), out, h, "GitHub snapshot (KC 11-30 update check); license %s; %d entries" % (lic, n)])
    for z, c in p["zip_commits"].items():
        if c != head and os.path.dirname(z) == dest:
            b = os.path.join(BACKUP, owner, name, os.path.basename(z))
            os.makedirs(os.path.dirname(b), exist_ok=True)
            shutil.copy2(z, b)
            if sha(z) != sha(b):
                raise SystemExit("backup mismatch " + z)
            os.remove(z)
            logrows.append([now, "move-verified", z, b, sha(b), "superseded GitHub snapshot %s" % c[:10]])
    eid = "github-" + norm(owner) + "-" + norm(name)
    entry = ids.get(eid) or {"id": eid}
    entry.update({
        "status": "approved-reference" if lic not in ("NOASSERTION", "unknown") else "inspiration-only",
        "name": "%s (%s)" % (name, owner),
        "category": "GitHub source snapshot",
        "author": owner,
        "license": lic,
        "permission_basis": "GitHub repository license %s via API (KC sent/kept link); snapshot pinned to commit." % lic if lic not in ("NOASSERTION", "unknown") else "No license file on GitHub: inspiration only, no file reuse (no-grant rule).",
        "upstream_repository": "https://github.com/" + repo,
        "upstream_commit": head,
        "local_path": out,
        "archive_sha256": h,
        "files_count": n,
        "updated": now[:10],
        "description": "%s by %s, GitHub snapshot @%s (%s)" % (name, owner, head[:10], lic),
        "use_for": "reference/reuse per its license; ask KC before adding as a requirement",
    })
    if eid not in ids:
        cat["entries"].append(entry)
        ids[eid] = entry
        readme_lines.append("- `%s` (%s, %s) GitHub snapshot @%s. Catalog `%s`, %s." % (out, repo, lic, head[:10], eid, entry["status"]))
    done.append({"repo": repo, "result": p["action"], "zip": out, "license": lic, "entries": n})
    print("OK", p["action"], repo, lic, out)

json.dump(cat, open(CATALOG, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
if readme_lines:
    with open(README, "a", encoding="utf-8") as f:
        f.write("\n## GitHub snapshots added 2026-11-30\n" + "\n".join(readme_lines) + "\n")
with open(LOG, "a", newline="", encoding="utf-8") as f:
    csv.writer(f, quoting=csv.QUOTE_ALL).writerows(logrows)
json.dump(done, open(PLAN.replace("plan", "result"), "w", encoding="utf-8"), indent=1)
print("done", len(done))
