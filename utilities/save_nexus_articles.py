import os, sys, re, html, urllib.request, hashlib, csv, datetime
from pathlib import Path
_REPO_ROOT = str(Path(__file__).resolve().parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)
from config.libnasty_paths import get_path

OUT = str(get_path("sources_root", ".") / "Docs & Tutorials" / "Nexus articles 2026-11-30")
CLEANUP_LOG = str(get_path("tools_root", ".") / "_cleanup-log.csv")
os.makedirs(OUT, exist_ok=True)
ARTS = {371: "HUDFramework - creating a HUD widget", 372: "HUDFramework - FAQ", 2794: "Tactical Reload Framework - adding a mod weapon",
        2821: "Tactical Reload Framework - CK walkthrough (MWStriker example)", 6633: "Compatibility notice - Workshop Rebuilt vs Settlement Menu Manager"}
rows = []
for aid, title in ARTS.items():
    url = "https://www.nexusmods.com/fallout4/articles/%d" % aid
    raw = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=60).read().decode("utf-8", "ignore")
    m = re.search(r'<div[^>]+class="[^"]*(?:article-content|tab-description)[^"]*"[^>]*>(.*?)</section>', raw, re.S) or re.search(r"<article[^>]*>(.*?)</article>", raw, re.S)
    body = m.group(1) if m else raw
    body = re.sub(r"<(script|style)[^>]*>.*?</\1>", "", body, flags=re.S)
    body = re.sub(r"<br\s*/?>|</p>|</li>|</h\d>", "\n", body)
    text = html.unescape(re.sub(r"<[^>]+>", "", body))
    text = re.sub(r"\n\s*\n+", "\n\n", text).strip()
    p = os.path.join(OUT, "%d - %s.txt" % (aid, title))
    open(p, "w", encoding="utf-8").write("Source: %s\nSaved %s for reference (KC link)\n\n%s\n" % (url, datetime.date.today(), text))
    h = hashlib.sha256(open(p, "rb").read()).hexdigest().upper()
    rows.append([datetime.datetime.now().isoformat(timespec="seconds"), "download", url, p, h, "KC 11-30 link: Nexus article saved as text reference"])
    print(aid, len(text), "chars", title)
with open(CLEANUP_LOG, "a", newline="", encoding="utf-8") as f:
    csv.writer(f, quoting=csv.QUOTE_ALL).writerows(rows)
