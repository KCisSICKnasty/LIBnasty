import os, re

USE = [
    (r"nif|mesh|pynifly|blender", "inspect, convert or patch NIF meshes"),
    (r"half.?prec", "convert full-precision NIF verts so the CK can precombine them"),
    (r"previs|precomb|cdx|csg|uvd", "build or merge precombines/previs data"),
    (r"ba2|bsarch|archive2|pack|repack", "pack, unpack or verify BA2 archives"),
    (r"fomod|moduleconfig", "build, audit or validate FOMOD installers"),
    (r"xedit|fo4edit|\.pas$|esl|esp|esm|plugin|record|formid|master|remap", "read, check or patch ESP/ESM/ESL plugin records"),
    (r"dds|texture|texconv|bc7|mip", "convert, check or batch textures"),
    (r"psc|pex|papyrus|compile", "compile or inspect Papyrus scripts"),
    (r"swf|ffdec|menu|hud|icon", "build or patch Scaleform menus and icons"),
    (r"hkx|havok|anim|skeleton|rig", "inspect or edit Havok animation/skeleton data"),
    (r"hash|sha|verify|audit|check|validate|scan", "verify files, hashes or build output"),
    (r"zip|7z|release|package|deliver", "package release ZIPs"),
    (r"nexus|download|api", "query Nexus metadata or download files"),
    (r"inventory|catalog|index|library|log", "catalog and log files into the libraries"),
    (r"merge|mergenasty", "merge plugins and assets with MERGEnasty"),
    (r"sound|audio|wav|xwm|fuz|voice", "convert or check sound and voice files"),
    (r"facegen|face", "fix or regenerate FaceGen meshes/textures"),
    (r"navmesh|navi|cell|worldspace|wrld", "work on cells, worldspaces or navmesh"),
]
KIND = {".py": "Python script", ".ps1": "PowerShell script", ".bat": "batch script", ".pas": "xEdit Pascal script", ".sh": "shell script",
        ".psc": "Papyrus source", ".pex": "compiled Papyrus script", ".nif": "NIF mesh", ".dds": "DDS texture", ".bgsm": "material",
        ".bgem": "effect material", ".swf": "Scaleform SWF", ".wav": "sound", ".xwm": "sound", ".hkx": "Havok file"}

def header(path):
    try:
        with open(path, "r", encoding="utf-8", errors="ignore") as fh:
            txt = fh.read(3000)
    except OSError:
        return ""
    m = re.search(r'"""(.*?)"""', txt, re.S) or re.search(r"'''(.*?)'''", txt, re.S)
    if m:
        line = m.group(1).strip().splitlines()
        if line: return line[0].strip()[:160]
    for ln in txt.splitlines()[:15]:
        s = ln.strip()
        if s.startswith(("#", "//", "::", "REM ", "{")) and len(s) > 6 and not s.startswith("#!"):
            return s.lstrip("#/:{} ").replace("REM ", "")[:160]
    return ""

def describe(path, project=""):
    name = os.path.basename(path)
    ext = os.path.splitext(name)[1].lower()
    kind = KIND.get(ext, "file" if ext else "folder")
    h = header(path) if ext in (".py", ".ps1", ".bat", ".pas", ".sh", ".psc") else ""
    desc = f"{name} - {kind}" + (f" from {project}" if project else "") + (f": {h}" if h else " (unverified, from name)")
    key = (name + " " + h).lower()
    uses = [u for pat, u in USE if re.search(pat, key)]
    use = "; ".join(dict.fromkeys(uses[:2])) if uses else "unverified: reuse for similar " + (project or "Suite") + " tasks"
    if project and uses:
        use += f" (seen in {project})"
    return desc, use
