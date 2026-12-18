import sys, os, re, struct, zipfile, subprocess, json, collections, shutil, hashlib
from pathlib import Path
_REPO_ROOT = str(Path(__file__).resolve().parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)
from config.libnasty_paths import get_path
sys.path.insert(0, os.environ.get("LIBNASTY_MERGENASTY_SRC") or os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "MERGEnasty", "src")))
sys.path.insert(0, str(get_path("tools_root", ".")))
from mergenasty.esp.binary import load_plugin, Record
from mergenasty.ba2.archive import read_archive
import release_audit as RA

_WORK = str(get_path("workspace_root", "."))
CH = os.environ.get("LIBNASTY_CHAMPOLLION") or shutil.which("Champollion.exe") or "Champollion.exe"
DATA = os.environ.get("LIBNASTY_XEDIT_DATA_DIR") or os.path.join(_WORK, "f34-retool", "xdata", "Data")
GAME_DATA = str(get_path("fo4_root", ".") / "Data")
_idx = None
_master_cache = {}


def idx():
    global _idx
    if _idx is None:
        _idx = RA.Index()
    return _idx


def master_ids(name):
    key = name.lower()
    if key in _master_cache:
        return _master_cache[key]
    path = None
    for d in (DATA, GAME_DATA):
        p = os.path.join(d, name)
        if os.path.exists(p):
            path = p
            break
    if not path:
        _master_cache[key] = None
        return None
    P = load_plugin(open(path, "rb").read(), name)
    mo = len(P.masters)
    recs = {}
    for r in P.iter_records():
        if (r.form_id >> 24) == mo:
            recs[r.form_id & 0xFFFFFF] = r
    _master_cache[key] = recs
    return recs


def s(b):
    return (b or b"").rstrip(b"\0").decode("cp1252", "replace")


def ws(d, o):
    n = struct.unpack_from("<H", d, o)[0]
    return d[o + 2:o + 2 + n].decode("cp1252", "replace"), o + 2 + n


def skipval(d, o, t):
    if t == 1:
        return o + 8
    if t == 2:
        return ws(d, o)[1]
    if t in (3, 4):
        return o + 4
    if t == 5:
        return o + 1
    if t == 6:
        return o + 4
    if t == 7:
        n = struct.unpack_from("<I", d, o)[0]
        o += 4
        for _ in range(n):
            _, o = ws(d, o)
            mt = d[o]
            o += 2
            o = skipval(d, o, mt)
        return o
    if t == 17:
        n = struct.unpack_from("<I", d, o)[0]
        o += 4
        for _ in range(n):
            o = skipval(d, o, 7)
        return o
    if 11 <= t <= 15:
        n = struct.unpack_from("<I", d, o)[0]
        o += 4
        for _ in range(n):
            o = skipval(d, o, t - 10)
        return o
    raise ValueError(t)


def vmad_scripts(d):
    out = []
    ver, fmt, n = struct.unpack_from("<hhH", d, 0)
    o = 6
    for _ in range(n):
        name, o = ws(d, o)
        o += 1
        pc = struct.unpack_from("<H", d, o)[0]
        o += 2
        props = {}
        for _ in range(pc):
            pn, o = ws(d, o)
            t = d[o]
            o += 2
            st = o
            o = skipval(d, o, t)
            if t == 1:
                props[pn.lower()] = ("obj", struct.unpack_from("<I", d, st + 4)[0])
            elif t == 11:
                cnt = struct.unpack_from("<I", d, st)[0]
                props[pn.lower()] = ("objarr", [struct.unpack_from("<I", d, st + 4 + i * 8 + 4)[0] for i in range(cnt)])
            else:
                props[pn.lower()] = ("val", t)
        out.append((name, props))
    return out


def decl_props(text):
    props = {}
    for m in re.finditer(r"(?im)^\s*([\w:]+(?:\[\])?)\s+Property\s+(\w+)\b(.*)$", text):
        rest = m.group(3)
        if re.search(r"(?i)\bAuto\b", rest) or re.search(r"(?i)\bAutoReadOnly\b", rest):
            props[m.group(2).lower()] = bool(re.search(r"(?i)\bmandatory\b", rest))
        else:
            props[m.group(2).lower()] = False
    return props


def parents(text):
    m = re.search(r"(?im)^ScriptName\s+([\w:]+)(?:\s+extends\s+([\w:]+))?", text)
    return (m.group(1).lower(), (m.group(2) or "").lower()) if m else (None, None)


def lint(zp, work):
    rep = collections.defaultdict(list)
    os.makedirs(work, exist_ok=True)
    z = zipfile.ZipFile(zp)
    plugins = {}
    scripts = {}
    zip_names = [i.filename.replace("\\", "/") for i in z.infolist() if not i.is_dir()]
    for n in zip_names:
        low = n.lower()
        if low.endswith((".esp", ".esm", ".esl")):
            plugins.setdefault(os.path.basename(low), []).append((n, z.read(n.replace("/", "\\")) if n.replace("/", "\\") in z.namelist() else z.read(n)))
        elif low.endswith(".ba2") and "texture" not in low:
            info = z.getinfo(n.replace("/", "\\")) if n.replace("/", "\\") in z.namelist() else z.getinfo(n)
            if info.file_size > 1500 * 1024 * 1024:
                rep["info"].append("%s: %d MB BA2 skipped for script scan (size guard)" % (n, info.file_size >> 20))
                continue
            raw = z.read(info)
            if raw[:4] != b"BTDX" or raw[8:12] != b"GNRL":
                continue
            for f in read_archive(raw):
                fn = f.name.replace("/", "\\").lower()
                if fn.endswith(".pex"):
                    scripts.setdefault(fn[8:-4] if fn.startswith("scripts\\") else fn[:-4], f.data)
        elif low.endswith(".pex"):
            fn = low.replace("/", "\\")
            key = fn.split("scripts\\", 1)[1][:-4] if "scripts\\" in fn else os.path.basename(fn)[:-4]
            scripts.setdefault(key, z.read(n.replace("/", "\\")) if n.replace("/", "\\") in z.namelist() else z.read(n))
    pexdir = os.path.join(work, "pex")
    pscdir = os.path.join(work, "psc")
    for d in (pexdir, pscdir):
        shutil.rmtree(d, ignore_errors=True)
        os.makedirs(d)
    for k, data in scripts.items():
        p = os.path.join(pexdir, k.replace("\\", "__") + ".pex")
        open(p, "wb").write(data)
    if scripts:
        try:
            subprocess.run([CH, "-p", pscdir, "-t", pexdir], capture_output=True, timeout=900)
        except subprocess.TimeoutExpired:
            rep["info"].append("Champollion timed out; partial decompile used")
    src = {}
    for f in os.listdir(pscdir):
        t = open(os.path.join(pscdir, f), encoding="utf-8", errors="ignore").read()
        nm, ext = parents(t)
        if nm:
            src[nm] = (t, ext, f)
    vanilla = idx().game
    mo2 = idx().mo2

    def script_known(name):
        k = name.lower().replace(":", "\\")
        return k in src or k in scripts or ("scripts\\" + k + ".pex") in vanilla or ("scripts\\" + k + ".pex") in mo2

    def all_props(name, seen=None):
        seen = seen or set()
        n = name.lower()
        if n in seen or n not in src:
            return None
        seen.add(n)
        t, ext, _ = src[n]
        p = decl_props(t)
        if ext:
            if ext in src:
                q = all_props(ext, seen)
                if q:
                    for a, b in q.items():
                        p.setdefault(a, b)
            elif ("scripts\\" + ext.replace(":", "\\") + ".pex") not in vanilla:
                p["__unknown_parent__"] = False
        return p

    known_plugins = set(idx().plugins_game) | {n.lower() for n in idx().plugins_kc} if hasattr(idx(), "plugins_kc") else set(idx().plugins_game)
    for m in idx().mo2:
        pass
    plugin_names_mo2 = set()
    for k in getattr(idx(), "mo2_plugins", {}) or {}:
        plugin_names_mo2.add(k)

    own_plugins = {}
    for base, lst in plugins.items():
        for path, data in lst:
            try:
                P = load_plugin(data, base)
            except Exception as e:
                rep["error"].append("%s: cannot parse (%s)" % (path, e))
                continue
            own_plugins.setdefault(base, P)
            own = len(P.masters)
            hedr = struct.unpack("<fII", P.header.find(b"HEDR"))
            ed = {}
            ids = []
            recs = list(P.iter_records())
            for r in recs:
                ed[r.form_id] = s(r.find(b"EDID"))
                if (r.form_id >> 24) == own:
                    ids.append(r.form_id & 0xFFFFFF)
            esl = bool(P.header.flags & 0x200)
            if esl and ids and min(ids) < 0x800:
                rep["esl_low_ids"].append("%s: %d new records below 0x800 (NG/AE 1.10.980+ only)" % (path, sum(1 for i in ids if i < 0x800)))
            if esl and ids and max(ids) > 0xFFF:
                rep["error"].append("%s: ESL flagged but IDs reach %03X" % (path, max(ids)))
            if s(P.header.find(b"SNAM")):
                rep["style"].append("%s: TES4 SNAM description is not blank" % path)
            if P.header.flags & 0x80:
                rep["info"].append("%s: localized plugin" % path)
            for r in recs:
                mi = r.form_id >> 24
                if mi < own and r.type not in (b"CELL", b"WRLD", b"DIAL", b"NAVM", b"REFR", b"ACHR", b"PGRE", b"PHZD", b"LAND"):
                    mr = (master_ids(P.masters[mi]) or {}).get(r.form_id & 0xFFFFFF)
                    if mr is not None and [(x.code, x.data) for x in mr.subrecords] == [(x.code, x.data) for x in r.subrecords] and (mr.flags & ~0x1000) == (r.flags & ~0x1000):
                        rep["itm"].append("%s: ITM %s %s|%06X %s" % (path, r.type.decode(), P.masters[mi], r.form_id & 0xFFFFFF, ed.get(r.form_id, "")))
                v = r.find(b"VMAD")
                if not v or r.type in (b"QUST", b"INFO", b"PERK", b"SCEN", b"PACK", b"TERM"):
                    pass
                if v:
                    try:
                        vs = vmad_scripts(v)
                    except Exception as e:
                        rep["vmad"].append("%s: %s %s VMAD parse stopped (%s)" % (path, r.type.decode(), ed.get(r.form_id), e))
                        vs = []
                    for name, props in vs:
                        if not script_known(name):
                            rep["missing_script"].append("%s: %s %s uses script %s (not in archive, vanilla or MO2)" % (path, r.type.decode(), ed.get(r.form_id), name))
                            continue
                        dp = all_props(name)
                        for pn, (kind, val) in props.items():
                            vals = val if kind == "objarr" else ([val] if kind == "obj" else [])
                            for fid in vals:
                                if fid == 0 or (fid & 0xFFFFFF) in (0x14, 0x7) and (fid >> 24) < own:
                                    continue
                                if (fid >> 24) == own and fid not in ed:
                                    rep["broken_ref"].append("%s: %s %s script %s property %s -> %08X does not exist" % (path, r.type.decode(), ed.get(r.form_id), name, pn, fid))
                                elif (fid >> 24) < own:
                                    mm = P.masters[fid >> 24]
                                    if mm.lower() == "fallout4.esm" and (fid & 0xFFFFFF) < 0x800:
                                        continue
                                    mids = master_ids(mm)
                                    if mids is not None and (fid & 0xFFFFFF) not in mids:
                                        rep["broken_ref"].append("%s: %s %s script %s property %s -> %s|%06X not in master" % (path, r.type.decode(), ed.get(r.form_id), name, pn, mm, fid & 0xFFFFFF))
                                elif (fid >> 24) > own:
                                    rep["broken_ref"].append("%s: %s %s script %s property %s -> %08X bad master index" % (path, r.type.decode(), ed.get(r.form_id), name, pn, fid))
                            if kind == "obj" and val == 0 and dp and dp.get(pn):
                                rep["unset_mandatory"].append("%s: %s %s script %s property %s is None" % (path, r.type.decode(), ed.get(r.form_id), name, pn))
                        if dp:
                            for pn, mand in dp.items():
                                if mand and pn not in props:
                                    rep["unset_mandatory"].append("%s: %s %s script %s mandatory property %s not set" % (path, r.type.decode(), ed.get(r.form_id), name, pn))
                            for pn in props:
                                if pn not in dp and "__unknown_parent__" not in dp:
                                    rep["stale_property"].append("%s: %s %s script %s sets %s which the script does not declare" % (path, r.type.decode(), ed.get(r.form_id), name, pn))
                if r.type == b"QUST":
                    qtgl = {struct.unpack_from("<I", x.data)[0] for x in r.subrecords if x.code == b"QTGL"}
                    aliases = {}
                    cur = None
                    for x in r.subrecords:
                        if x.code in (b"ALST", b"ALLS"):
                            cur = [None, 0]
                        elif x.code == b"ALID" and cur is not None:
                            cur[0] = s(x.data)
                        elif x.code == b"FNAM" and cur is not None and len(x.data) == 4:
                            cur[1] = struct.unpack("<I", x.data)[0]
                        elif x.code == b"ALED" and cur is not None:
                            if cur[0]:
                                aliases[cur[0].lower()] = cur[1]
                            cur = None
                    for x in r.subrecords:
                        if x.code == b"NNAM":
                            t = s(x.data)
                            for a in re.findall(r"<Alias(?:\.\w+)?=(\w+)>", t):
                                f = aliases.get(a.lower())
                                if f is None:
                                    rep["text_tag"].append("%s: QUST %s objective uses <Alias=%s> but no such alias" % (path, ed.get(r.form_id), a))
                                elif not f & 0x100:
                                    rep["text_tag"].append("%s: QUST %s objective uses <Alias=%s> but alias lacks Stores Text" % (path, ed.get(r.form_id), a))
                            for g in re.findall(r"<Global=(\w+)>", t):
                                gid = [k for k, v in ed.items() if v.lower() == g.lower()]
                                if gid and gid[0] not in qtgl:
                                    rep["text_tag"].append("%s: QUST %s objective uses <Global=%s> not in QTGL" % (path, ed.get(r.form_id), g))
                if r.type == b"MESG":
                    t = s(r.find(b"DESC"))
                    q = r.find(b"QNAM")
                    if "<Global=" in t:
                        qr = [x for x in recs if q and x.form_id == struct.unpack("<I", q)[0]]
                        qtgl = {struct.unpack_from("<I", x.data)[0] for x in qr[0].subrecords if x.code == b"QTGL"} if qr else set()
                        for g in re.findall(r"<Global=(\w+)>", t):
                            gid = [k for k, v in ed.items() if v.lower() == g.lower()]
                            if not qr:
                                rep["text_tag"].append("%s: MESG %s uses <Global=%s> but has no owner quest" % (path, ed.get(r.form_id), g))
                            elif gid and gid[0] not in qtgl:
                                rep["text_tag"].append("%s: MESG %s uses <Global=%s> not in its quest's QTGL" % (path, ed.get(r.form_id), g))
            rep["_plugins"].append(dict(path=path, esl=esl, hedr=hedr[0], masters=P.masters, new=len(ids), records=len(recs)))

    lit_plugins = collections.Counter()
    for nm, (t, ext, f) in src.items():
        body = [re.sub(r"\s*; #DEBUG_LINE_NO:\d+", "", l) for l in t.splitlines()]
        text = "\n".join(body)
        for m in re.finditer(r"Game\.GetFormFromFile\(\s*(-?\d+)\s*,\s*\"([^\"]+)\"\s*\)", text):
            fid = int(m.group(1)) & 0xFFFFFF
            pn = m.group(2)
            lit_plugins[pn.lower()] += 1
            if pn.lower() in own_plugins:
                P = own_plugins[pn.lower()]
                own = len(P.masters)
                if not any((r.form_id >> 24) == own and (r.form_id & 0xFFFFFF) == fid for r in P.iter_records()):
                    rep["bad_lookup"].append("%s: GetFormFromFile(0x%06X, \"%s\") - no such record in the shipped plugin" % (f, fid, pn))
            else:
                mids = master_ids(pn)
                if mids is not None and fid not in mids:
                    rep["bad_lookup"].append("%s: GetFormFromFile(0x%06X, \"%s\") - no such record in that plugin" % (f, fid, pn))
        for m in re.finditer(r"IsPluginInstalled\(\s*\"([^\"]+)\"\s*\)", text):
            lit_plugins[m.group(1).lower()] += 1
        if re.search(r"GetLeveledActorBase\(\)", text) and re.search(r"\w+\[\w+\]\s*=\s*\w+\.GetLeveledActorBase\(\)|^\s*\w+\s*=\s*\w+\.GetLeveledActorBase\(\)", text, re.M):
            for l in body:
                if "GetLeveledActorBase()" in l and "=" in l and not re.search(r"^\s*(ActorBase|LeveledActor)\s+\w+\s*=", l):
                    rep["pattern"].append("%s: stores GetLeveledActorBase() in a persistent variable (temporary form): %s" % (f, l.strip()))
        if re.search(r"(?m)^\s*Self\.RegisterForUpdate\(|^\s*RegisterForUpdate\(", text):
            rep["pattern"].append("%s: RegisterForUpdate (repeating) - check it is unregistered" % f)
        for ev in ("OnHit", "OnUpdate", "OnTimer", "OnItemAdded"):
            m = re.search(r"(?ims)^\s*Event\s+%s\(.*?^\s*EndEvent" % ev, text)
            if m and "Utility.Wait(" in m.group(0):
                rep["pattern"].append("%s: Utility.Wait inside %s" % (f, ev))
        m = re.search(r"(?ims)^\s*Event\s+OnLoad\(\).*?^\s*EndEvent", text)
        if m and re.search(r"(?m)^\s*\w+\s*=\s*new\s+\w+\[", m.group(0)):
            ls = m.group(0).splitlines()
            for i, l in enumerate(ls):
                mm = re.search(r"^\s*(\w+)\s*=\s*new\s+\w+\[", l)
                if mm and not (i > 0 and re.search(r"(?i)If\s+(!|Not\s+)\s*%s\b|If\s+%s\s*==\s*None" % (mm.group(1), mm.group(1)), ls[i - 1])):
                    rep["pattern"].append("%s: OnLoad resets array (%s) - loses tracked state on reload" % (f, l.strip()))
        if "FindRandomActorFromRef" in text or "FindAllReferencesWithKeyword" in text or "FindAllReferencesOfType" in text:
            if "PathToReference" in text or "StartCombat" in text:
                if "IsPlayerTeammate" not in text:
                    rep["pattern"].append("%s: grabs nearby actors and paths/fights them without excluding player teammates" % f)
        for l in body:
            if re.search(r"\.Show\(\)\s*$|\.Show\(\)\s*[;)]", l):
                pass
    rep["_literal_plugins"] = sorted(lit_plugins)
    rep["_scripts"] = len(scripts)
    return rep


if __name__ == "__main__":
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    summary = {}
    for zp in sys.argv[2:]:
        name = os.path.splitext(os.path.basename(zp))[0]
        work = os.path.join(out, re.sub(r"[^\w\- ]", "_", name))
        try:
            rep = lint(zp, work)
        except Exception as e:
            import traceback
            rep = {"error": ["lint crashed: %s" % traceback.format_exc()[-800:]]}
        json.dump(rep, open(os.path.join(work if os.path.isdir(work) else out, "lint.json"), "w"), indent=1, default=str)
        counts = {k: len(v) for k, v in rep.items() if not k.startswith("_") and v}
        summary[name] = counts
        print(name, counts, flush=True)
    json.dump(summary, open(os.path.join(out, "summary.json"), "w"), indent=1)
