import os, sys, zipfile, hashlib, re, json, ctypes
import xml.etree.ElementTree as ET

from pathlib import Path

_REPO_ROOT = str(Path(__file__).resolve().parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)
from config.libnasty_paths import get_path

ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x40)
OUT = str(get_path("outputs_root", "."))
TESTERS = ["dovakhin1998", "lexinight", "soupsavior", "Just-Bosmer-Thingss"]
README = re.compile(r"(^|/)(read ?me|readme)[^/]*\.(txt|md|pdf|html?)$", re.I)


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest().upper()


def strip_ns(root):
    for el in root.iter():
        if "}" in el.tag:
            el.tag = el.tag.split("}", 1)[1]
    return root


def check_zip(path):
    r = {"zip": os.path.relpath(path, OUT), "bytes": os.path.getsize(path), "issues": [], "notes": []}
    I, N = r["issues"], r["notes"]
    if r["bytes"] > 20 * 1000 ** 3:
        I.append("over Nexus 20 GB limit")
    folder = os.path.dirname(path)
    shafile = os.path.join(folder, "SHA256.txt")
    h = sha(path)
    r["sha256"] = h
    if os.path.exists(shafile):
        t = open(shafile, encoding="utf-8", errors="replace").read().upper()
        if h not in t:
            I.append("SHA256 not in SHA256.txt (zip changed after hashing or stale txt)")
    else:
        N.append("no SHA256.txt in folder")
    try:
        z = zipfile.ZipFile(path)
    except Exception as e:
        I.append("cannot open zip: %s" % e)
        return r
    names = z.namelist()
    low = {n.lower().replace("\\", "/"): n for n in names}
    r["entries"] = len(names)
    bad = z.testzip()
    if bad:
        I.append("CRC failure in %s" % bad)
    for i in z.infolist():
        n = i.filename.lower()
        if i.compress_type == 9:
            I.append("Deflate64 used: %s" % i.filename)
            break
    for i in z.infolist():
        n = i.filename.lower()
        if n.endswith((".ba2", ".dds")) and i.compress_type != 0:
            N.append("BA2/DDS not stored: %s" % i.filename)
            break
    for n in names:
        if README.search(n.replace("\\", "/")):
            I.append("ReadMe shipped: %s" % n)
    plugins = [n for n in names if n.lower().endswith((".esp", ".esm", ".esl"))]
    r["plugins"] = len(plugins)
    for p in plugins:
        base = p.replace("\\", "/").rsplit("/", 1)[-1]
        if base != base.lower():
            I.append("plugin name not lowercase: %s" % p)
    for n in names:
        if n.lower().endswith(".ba2"):
            with z.open(n) as f:
                head = f.read(12)
            if head[:4] != b"BTDX":
                I.append("not a BA2: %s" % n)
            else:
                v = int.from_bytes(head[4:8], "little")
                if v != 8:
                    I.append("BA2 version %d (want 8): %s" % (v, n))
    for n in plugins:
        with z.open(n) as f:
            hd = f.read(64)
        if hd[:4] == b"TES4":
            i = hd.find(b"HEDR")
            if i >= 0:
                import struct
                ver = struct.unpack("<f", hd[i + 6:i + 10])[0]
                if abs(ver - 1.0) > 0.001 and abs(ver - 0.95) > 0.001:
                    I.append("HEDR %.2f (want 1.00/0.95): %s" % (ver, n))
            if hd.find(b"SNAM") >= 0 and hd.find(b"SNAM") < hd.find(b"MAST") if hd.find(b"MAST") >= 0 else False:
                N.append("plugin may carry a description (SNAM): %s" % n)
    mc = low.get("fomod/moduleconfig.xml")
    inf = low.get("fomod/info.xml")
    if not mc:
        if len(plugins) > 1:
            N.append("no FOMOD")
        return r
    raw = z.read(mc)
    first = raw.lstrip(b"\xef\xbb\xbf")[:80]
    if first.startswith(b"<?xml") and b"'" in first.split(b"?>")[0]:
        I.append("ModuleConfig XML declaration uses single quotes (Vortex breaks)")
    try:
        root = strip_ns(ET.fromstring(raw))
    except ET.ParseError as e:
        I.append("ModuleConfig does not parse: %s" % e)
        return r
    missing = []
    for el in root.iter():
        if el.tag in ("file", "folder") and el.get("source"):
            s = el.get("source").replace("\\", "/").strip("/").lower()
            if el.tag == "file":
                if s not in low:
                    missing.append(el.get("source"))
            else:
                if not any(k.startswith(s + "/") for k in low):
                    missing.append(el.get("source") + "/")
        if el.tag == "image" and el.get("path"):
            s = el.get("path").replace("\\", "/").strip("/").lower()
            if s not in low:
                missing.append("image " + el.get("path"))
    for m in missing[:8]:
        I.append("FOMOD source missing in zip: %s" % m)
    if len(missing) > 8:
        I.append("... %d more missing FOMOD sources" % (len(missing) - 8))
    r["fomod_sources_missing"] = len(missing)
    dep = sum(1 for el in root.iter() if el.tag == "fileDependency")
    r["auto_detect_rules"] = dep
    if inf:
        try:
            iroot = strip_ns(ET.fromstring(z.read(inf)))
            r["version"] = (iroot.findtext("Version") or "").strip()
            r["author"] = (iroot.findtext("Author") or "").strip()
            if r["author"] and "kcissicknasty" not in r["author"].lower():
                N.append("info.xml author: %s" % r["author"])
        except ET.ParseError as e:
            I.append("info.xml does not parse: %s" % e)
    else:
        N.append("no fomod/info.xml")
    return r


def folder_checks(folder):
    n = []
    files = os.listdir(folder)
    desc = [f for f in files if f.lower().startswith("nexus description")]
    if desc:
        t = open(os.path.join(folder, desc[0]), encoding="utf-8", errors="replace").read()
        miss = [x for x in TESTERS if x.lower() not in t.lower()]
        if miss:
            n.append("Nexus Description lacks tester credit: " + ", ".join(miss))
    else:
        n.append("no Nexus Description.txt")
    if not any("tester notes" in f.lower() for f in files):
        n.append("no tester notes (1.0.0 should have them)")
    return n


targets = sys.argv[1:]
report = []
for t in targets:
    folder = os.path.dirname(t)
    r = check_zip(t)
    if os.path.basename(os.path.dirname(t)).lower() != "separate patches":
        r["folder"] = folder_checks(folder)
    report.append(r)
    print(json.dumps({k: r[k] for k in r if k not in ("sha256",)}, ensure_ascii=False), flush=True)
json.dump(report, open(os.path.join(str(get_path("workspace_root", ".")), "Working Notes", "release-qc-1.0.0-2026-11-30.json"), "w", encoding="utf-8"), indent=1)
