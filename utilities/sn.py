import argparse
import glob
import json
import os
import re
import shutil
import struct
import subprocess
import sys
from pathlib import Path

_REPO_ROOT = str(Path(__file__).resolve().parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)
from config.libnasty_paths import get_path

WS = get_path("workspace_root", ".")
TOOLS = WS / "_Tools"
BIN = TOOLS / "bin"
OUT = TOOLS / "out"
GAME = get_path("fo4_root", ".")
SRC = GAME / "Data" / "Scripts" / "Source"
FLAGS = SRC / "Base" / "Institute_Papyrus_Flags.flg"
SKIP = re.compile(r"[\\/](\.git|backup\w*|superseded\w*|_xedit\w*|native|node_modules|venv|\.venv)[\\/]", re.I)


def shim(name):
    return str(BIN / f"{name}.cmd")


def run(cmd, **kw):
    print(">", " ".join(str(c) for c in cmd), flush=True)
    return subprocess.run([str(c) for c in cmd], **kw)


def project(mod):
    p = WS / mod
    if not p.exists():
        cands = [d for d in WS.iterdir() if d.is_dir() and d.name.lower().replace("the ", "") == mod.lower().replace("the ", "")]
        if not cands:
            sys.exit(f"no project folder {mod}")
        p = cands[0]
    cfg = p / "build.config.json"
    if not cfg.exists():
        sys.exit(f"{p} has no build.config.json; run just audit-workspace")
    return p, json.loads(cfg.read_text(encoding="utf-8"))


def files(root, exts, globs=None):
    out = []
    if globs:
        for g in globs:
            out += [Path(x) for x in glob.glob(str(root / g), recursive=True)]
    else:
        for dp, dns, fns in os.walk(root):
            for f in fns:
                if f.lower().endswith(exts):
                    out.append(Path(dp) / f)
    return sorted({p for p in out if not SKIP.search(str(p))})


def compile_papyrus(a):
    root, cfg = project(a.mod)
    pscs = files(root, (".psc",), cfg.get("ScriptSourceGlobs"))
    if not pscs:
        print("no .psc sources found by ScriptSourceGlobs")
        return 0
    dest = OUT / root.name / "pex"
    dest.mkdir(parents=True, exist_ok=True)
    dirs = sorted({str(p.parent) for p in pscs})
    fails = 0
    for d in dirs:
        imports = ";".join([d] + [x for x in dirs if x != d] + cfg.get("ScriptImports", []) + [str(WS / "doomsdayer" / "build-smo-2026-11-16" / "f4sefull"), str(SRC / "User"), str(SRC / "Base"), str(SRC)])
        r = run([shim("papyruscompiler"), ".", "-all", f"-f={FLAGS}", f"-i={imports}", f"-o={dest}"], capture_output=True, text=True, cwd=d)
        tail = (r.stdout + r.stderr).strip().splitlines()[-3:]
        print("\n".join(tail))
        if r.returncode != 0 or re.search(r"\b[1-9]\d* failed", r.stdout + r.stderr):
            fails += 1
    print(f"compile-papyrus {root.name}: {len(pscs)} sources in {len(dirs)} folders, {'FAILED in ' + str(fails) + ' folder(s)' if fails else 'all compiled'} -> {dest}")
    return 1 if fails else 0


def search_scripts(a):
    return run([shim("rg"), "-n", "-i", "--glob", "*.psc", a.pattern, str(SRC)]).returncode


def serialize(a):
    root, cfg = project(a.mod)
    plugs = [p for p in files(root, (".esp", ".esm", ".esl")) if cfg.get("PluginName") and p.name.lower() == cfg["PluginName"].lower()]
    pp = cfg.get("PluginPath")
    target = Path(pp) if pp and Path(pp).exists() else (max(plugs, key=lambda p: p.stat().st_mtime) if plugs else None)
    if not target:
        print("no plugin to serialize (set PluginPath in build.config.json)")
        return 1
    out = root / "Spriggit" / target.stem
    r = run([shim("Spriggit.CLI"), "serialize", "-i", target, "-o", out, "-g", "Fallout4", "-p", "Spriggit.Yaml"])
    return r.returncode


DDS_FMT = re.compile(r"format\s*=\s*(\S+)", re.I)
MIP = re.compile(r"mipLevels\s*=\s*(\d+)", re.I)
DIM = re.compile(r"width\s*=\s*(\d+).*?height\s*=\s*(\d+)", re.I | re.S)


def verify_textures(a):
    root, _ = project(a.mod)
    dds = files(root, (".dds",))
    bad = []
    for p in dds:
        r = subprocess.run([shim("texdiag"), "info", "-nologo", str(p)], capture_output=True, text=True)
        txt = r.stdout
        fm = DDS_FMT.search(txt)
        fmt = fm.group(1) if fm else "?"
        mips = int(MIP.search(txt).group(1)) if MIP.search(txt) else 0
        low = str(p).lower()
        ui = "\\interface\\" in low
        stem = p.stem.lower()
        issues = []
        if r.returncode != 0 or fmt == "?":
            issues.append("unreadable")
        if fmt.startswith(("R8G8B8A8", "B8G8R8A8", "B8G8R8X8")) and not ui and "facecustomization" not in low:
            issues.append(f"uncompressed {fmt}")
        if stem.endswith(("_n",)) and not fmt.startswith("BC5") and not ui:
            issues.append(f"normal map is {fmt}, expected BC5")
        if stem.endswith("_d") and fmt.startswith(("BC5", "BC4")):
            issues.append(f"diffuse is {fmt}")
        if mips <= 1 and not ui:
            issues.append("no mipmaps")
        if issues:
            bad.append((p, fmt, mips, issues))
    for p, fmt, mips, iss in bad:
        print(f"{p.relative_to(root)} | {fmt} | mips {mips} | {'; '.join(iss)}")
    print(f"verify-textures {root.name}: {len(dds)} DDS, {len(bad)} with issues (BC7 diffuse is recommended, not enforced)")
    return 1 if any("unreadable" in i or "uncompressed" in " ".join(i) or "expected BC5" in " ".join(i) for _, _, _, i in bad) else 0


def convert_textures(a):
    root, _ = project(a.mod)
    src = root / "textures_src"
    if not src.exists():
        print(f"no {src}; nothing to convert (put source PNG/TGA there, mirroring Data\\Textures paths)")
        return 0
    n = 0
    for p in files(src, (".png", ".tga", ".tif", ".tiff")):
        rel = p.relative_to(src).with_suffix(".dds")
        dest = root / "Data" / "Textures" / rel.parent
        dest.mkdir(parents=True, exist_ok=True)
        stem = p.stem.lower()
        fmt = "BC5_UNORM" if stem.endswith(("_n", "_s")) else "BC7_UNORM"
        extra = ["-m", "1"] if "interface" in str(rel).lower() else []
        r = run([shim("texconv"), "-nologo", "-y", "-f", fmt, *extra, "-o", dest, p], capture_output=True, text=True)
        n += r.returncode == 0
    print(f"convert-textures: {n} converted into {root / 'Data' / 'Textures'}")
    return 0


def validate_nifs(a):
    root, _ = project(a.mod)
    nifs = files(root, (".nif",))
    bad = []
    mats_missing = []
    have = {str(p.relative_to(root)).lower().replace("/", "\\") for p in files(root, (".bgsm", ".bgem"))}
    have_tail = {h.split("materials\\", 1)[-1] for h in have}
    for p in nifs:
        b = p.read_bytes()
        if not b.startswith(b"Gamebryo File Format, Version 20.2.0.7"):
            bad.append((p, "not a FO4 NIF header"))
            continue
        nl = b.index(b"\n")
        ver, endian, user = struct.unpack_from("<IBI", b, nl + 1)
        bsv = struct.unpack_from("<I", b, nl + 1 + 9 + 4)[0] if len(b) > nl + 20 else 0
        if user != 12 or bsv not in (130, 132, 139, 155):
            bad.append((p, f"user {user} bs {bsv} (FO4 expects 12/130)"))
        for m in set(re.findall(rb"[A-Za-z0-9_ \\/.\-]+\.bg[se]m", b)):
            s = m.decode("ascii", "replace").lower().replace("/", "\\").lstrip("\\")
            s = s.split("materials\\", 1)[-1]
            if s not in have_tail:
                mats_missing.append((p, s))
    for p, why in bad:
        print(f"NIF {p.relative_to(root)}: {why}")
    print(f"validate-nifs {root.name}: {len(nifs)} NIFs, {len(bad)} header problems, {len(mats_missing)} material paths not in this project (may be vanilla or in a BA2)")
    if a.verbose:
        for p, s in mats_missing[:200]:
            print(f"  material {s} <- {p.relative_to(root)}")
    return 1 if bad else 0


def process_audio(a):
    root, cfg = project(a.mod)
    src = root / "audio_src"
    if not src.exists():
        print(f"no {src}; nothing to process")
        return 0
    target = cfg.get("LoudnessLUFS")
    tmp = OUT / root.name / "audio"
    tmp.mkdir(parents=True, exist_ok=True)
    for p in files(src, (".wav", ".flac", ".ogg", ".mp3")):
        rel = p.relative_to(src)
        wav = tmp / rel.with_suffix(".wav")
        wav.parent.mkdir(parents=True, exist_ok=True)
        filt = ["-af", f"loudnorm=I={target}:TP=-1.5:LRA=11"] if target is not None else []
        run([shim("ffmpeg"), "-y", "-loglevel", "error", "-i", p, *filt, "-ar", "44100", "-ac", "1", "-c:a", "pcm_s16le", wav])
        xwm = root / "Data" / "Sound" / rel.with_suffix(".xwm")
        xwm.parent.mkdir(parents=True, exist_ok=True)
        if "\\voice\\" in str(rel).lower():
            shutil.copyfile(wav, xwm.with_suffix(".wav"))
        else:
            run([shim("xwmaencode"), wav, xwm])
    print("process-audio done. Voice lines stay WAV for LipGen/FUZ packing (CK LipGen is attended).")
    return 0


def build_f4se(a):
    root, _ = project(a.mod)
    lists = [p for p in files(root, ("cmakelists.txt",)) if "_deps" not in str(p) and "build" not in p.parent.name.lower()]
    if not lists:
        print("no CMakeLists.txt found")
        return 1
    rc = 0
    for cl in lists:
        b = OUT / root.name / "cmake" / cl.parent.name
        rc |= run(["cmake", "-S", cl.parent, "-B", b, "-G", "Ninja", "-DCMAKE_BUILD_TYPE=Release"]).returncode
        rc |= run(["cmake", "--build", b]).returncode
    print("build-f4se: OG/NG/AE runtime support must still be checked against Address Library IDs per runtime.")
    return rc


def build_previs(a):
    root, cfg = project(a.mod)
    print(f"build-previs {root.name}: precombines/previs need the Creation Kit (PJM 69978 GeneratePrevisbines.bat in {get_path('tools_root', '.')}). That runs the CK GUI and is an attended step; it is not run headless here.")
    return 3


def ba2_version(path):
    with open(path, "rb") as f:
        h = f.read(8)
    return struct.unpack_from("<I", h, 4)[0] if h[:4] == b"BTDX" else None


def pack_ba2(a):
    root, cfg = project(a.mod)
    stage = Path(a.stage) if a.stage else root / "Data"
    if not stage.exists():
        print(f"no stage folder {stage}")
        return 1
    name = (cfg.get("PluginName") or root.name).rsplit(".", 1)[0]
    dest = OUT / root.name / "ba2"
    dest.mkdir(parents=True, exist_ok=True)
    tex = stage / "Textures"
    main_stage = OUT / root.name / "stage-main"
    tex_stage = OUT / root.name / "stage-tex"
    for d in (main_stage, tex_stage):
        shutil.rmtree(d, ignore_errors=True)
    def skip(d, names):
        out = set()
        for n in names:
            full = os.path.join(d, n)
            if os.path.isdir(full):
                if os.path.normcase(os.path.abspath(d)) == os.path.normcase(os.path.abspath(stage)) and n.lower() in ("textures", "f4se", "mcm"):
                    out.add(n)
            elif n.lower().endswith((".esp", ".esm", ".esl", ".ini", ".txt")):
                out.add(n)
        return out
    shutil.copytree(stage, main_stage, ignore=skip)
    rc = 0
    outs = []
    if any(main_stage.rglob("*.*")):
        o = dest / f"{name} - Main.ba2"
        rc |= run([shim("bsarch"), "pack", main_stage, o, "-fo4", "-mt"], stdin=subprocess.DEVNULL).returncode
        outs.append(o)
    if tex.exists():
        shutil.copytree(tex, tex_stage / "Textures")
        o = dest / f"{name} - Textures.ba2"
        rc |= run([shim("bsarch"), "pack", tex_stage, o, "-fo4dds", "-mt"], stdin=subprocess.DEVNULL).returncode
        outs.append(o)
    for o in outs:
        v = ba2_version(o)
        if v != 8:
            with open(o, "r+b") as f:
                f.seek(4)
                f.write(struct.pack("<I", 8))
            print(f"{o.name}: header version {v} -> 8 (Suite rule: v8 only)")
        print(f"{o.name}: v{ba2_version(o)} {o.stat().st_size} bytes")
    return rc


def check_esl(a):
    return run([sys.executable, TOOLS / "scripts" / "Audit-SuiteIntegrity.py", "--mod", a.mod, "--no-itm"]).returncode


def lint_configs(root):
    bad = 0
    for p in files(root, (".json",)):
        try:
            json.loads(p.read_text(encoding="utf-8-sig"))
        except Exception as e:
            print(f"JSON {p.relative_to(root)}: {e}")
            bad += 1
    try:
        from lxml import etree
    except ImportError:
        etree = None
    for p in files(root, (".xml",)):
        if p.name.lower() != "moduleconfig.xml":
            continue
        head = p.read_bytes()[:60]
        if b"encoding='" in head:
            print(f"FOMOD {p.relative_to(root)}: single-quoted XML declaration breaks Vortex")
            bad += 1
        if etree is None:
            continue
        try:
            doc = etree.parse(str(p))
        except Exception as e:
            print(f"FOMOD {p.relative_to(root)}: {e}")
            bad += 1
            continue
        base = p.parent.parent
        for el in doc.iter():
            src = el.get("source")
            if src and el.tag.split("}")[-1] in ("file", "folder") and not (base / src).exists():
                print(f"FOMOD {p.relative_to(root)}: missing source {src}")
                bad += 1
    print(f"lint-configs {root.name}: {bad} problems")
    return 1 if bad else 0


def lint_assets(a):
    root, _ = project(a.mod)
    rc = lint_configs(root)
    rc |= verify_textures(a)
    rc |= validate_nifs(argparse.Namespace(mod=a.mod, verbose=False))
    return rc


def cfg_cmd(a, key):
    root, cfg = project(a.mod)
    cmd = cfg.get(key)
    if not cmd:
        print(f"{root.name}: {key} is not set in build.config.json. Builds go through each project's own script (MERGEnasty for merges); name it there first.")
        return 2
    return subprocess.run(cmd, shell=True, cwd=root).returncode


def audit_workspace(a):
    sys.path.insert(0, str(TOOLS / "scripts"))
    from gen_build_configs import PROJECTS
    bad = 0
    for name in PROJECTS:
        p = WS / name / "build.config.json"
        try:
            c = json.loads(p.read_text(encoding="utf-8"))
            missing = [k for k in ("ModName", "PluginName", "Version", "BuildType", "Tools") if k not in c]
            status = "ok" if not missing else f"missing keys {missing}"
        except Exception as e:
            status = f"INVALID: {e}"
        if status != "ok":
            bad += 1
        print(f"{name:36} {status}")
    print(f"{len(PROJECTS) - bad}/{len(PROJECTS)} build.config.json valid")
    return 1 if bad else 0


def test_all(a):
    rc = check_esl(a)
    rc |= compile_papyrus(a)
    rc |= lint_assets(a)
    return rc


def main():
    ap = argparse.ArgumentParser(prog="sn")
    sp = ap.add_subparsers(dest="cmd", required=True)
    for name, fn in [("compile-papyrus", compile_papyrus), ("serialize", serialize), ("verify-textures", verify_textures),
                     ("convert-textures", convert_textures), ("process-audio", process_audio), ("build-f4se", build_f4se),
                     ("build-previs", build_previs), ("check-esl", check_esl), ("lint-assets", lint_assets), ("test-all", test_all)]:
        s = sp.add_parser(name)
        s.add_argument("mod")
        s.set_defaults(fn=fn)
    s = sp.add_parser("validate-nifs"); s.add_argument("mod"); s.add_argument("-v", "--verbose", action="store_true"); s.set_defaults(fn=validate_nifs)
    s = sp.add_parser("pack-ba2"); s.add_argument("mod"); s.add_argument("stage", nargs="?"); s.set_defaults(fn=pack_ba2)
    s = sp.add_parser("search-scripts"); s.add_argument("pattern"); s.set_defaults(fn=search_scripts)
    s = sp.add_parser("build"); s.add_argument("mod"); s.set_defaults(fn=lambda a: cfg_cmd(a, "BuildCommand"))
    s = sp.add_parser("package"); s.add_argument("mod"); s.set_defaults(fn=lambda a: cfg_cmd(a, "PackageCommand"))
    s = sp.add_parser("audit-workspace"); s.set_defaults(fn=audit_workspace)
    a = ap.parse_args()
    sys.exit(a.fn(a) or 0)


if __name__ == "__main__":
    main()
