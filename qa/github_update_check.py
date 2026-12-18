import re, os, sys, subprocess, json, datetime, glob
from pathlib import Path
_REPO_ROOT = str(Path(__file__).resolve().parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)
from config.libnasty_paths import get_path

_WORK = str(get_path("workspace_root", "."))
_SOURCES = str(get_path("sources_root", "."))
LINKS = os.path.join(_WORK, "Working Notes", "Resource Catalog", "LINKS.md")
OUT = os.path.join(_WORK, "Working Notes", "github-update-check-%s.json" % datetime.date.today().isoformat())
EXTRA = ["evgeniy-kryazhev/F4Forge", "DCCStudios/F4-OpenAnimationReplacer", "80x08/GrabYeet-F4",
         "80x08/DynamicRagdollSystem-F4", "CobaltMods/Fallout34_Installer", "EnclaveShrew/HaBCR",
         "fallchildren/FO4NativeOverlays", "kcissicknasty/sicknasty-fo4"]
HEX = re.compile(r"\b[0-9a-f]{7,40}\b")

repos = {}
for line in open(LINKS, encoding="utf-8"):
    for m in re.finditer(r"github\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)", line):
        name = (m.group(1) + "/" + re.sub(r"\.git$", "", m.group(2))).rstrip(".")
        if _SOURCES not in line and "Local:" not in line:
            continue
        rec = repos.setdefault(name.lower(), {"name": name, "known": set(), "paths": set()})
        for h in HEX.findall(line[m.end():]):
            if not h.isdigit():
                rec["known"].add(h)
        for p in re.findall(re.escape(_SOURCES) + r"\\[^;)\r\n]+", line):
            rec["paths"].add(p.strip().rstrip("."))
for e in EXTRA:
    repos.setdefault(e.lower(), {"name": e, "known": set(), "paths": set()})

for rec in repos.values():
    for p in list(rec["paths"]):
        base = p.split(" @")[0].split(" with ")[0].split(" re-fetched")[0].strip()
        if os.path.isdir(base):
            for f in glob.glob(os.path.join(base, "**", "*"), recursive=True)[:400]:
                fn = os.path.basename(f)
                for h in HEX.findall(fn.lower()):
                    if not h.isdigit():
                        rec["known"].add(h)
                if fn.upper() in ("SOURCE-RECORD.MD", "SOURCE.TXT", "SOURCE-RECORD.JSON") and os.path.getsize(f) < 200000:
                    for h in HEX.findall(open(f, encoding="utf-8", errors="ignore").read().lower()):
                        if len(h) >= 7 and not h.isdigit():
                            rec["known"].add(h)

results = []
for key in sorted(repos):
    rec = repos[key]
    url = "https://github.com/%s" % rec["name"]
    try:
        r = subprocess.run(["git", "ls-remote", url, "HEAD"], capture_output=True, text=True, timeout=60,
                           env=dict(os.environ, GIT_TERMINAL_PROMPT="0"))
        head = r.stdout.split()[0] if r.stdout.strip() else None
        err = None if head else (r.stderr.strip().splitlines() or ["no output"])[-1]
    except Exception as ex:
        head, err = None, str(ex)
    known = sorted(rec["known"])
    if not head:
        status = "unreachable"
    elif not known:
        status = "no recorded commit"
    elif any(head.startswith(k) or k.startswith(head[:len(k)]) for k in known):
        status = "up to date"
    else:
        status = "UPDATED"
    results.append({"repo": rec["name"], "head": head, "recorded": known[:6], "status": status,
                    "paths": sorted(rec["paths"]), "error": err})
    print("%-18s %-45s %s" % (status, rec["name"], (head or err or "")[:12]))
json.dump(results, open(OUT, "w", encoding="utf-8"), indent=1)
print("report", OUT)
