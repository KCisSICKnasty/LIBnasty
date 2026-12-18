import json
import os
import re
import sys
from collections import Counter
from pathlib import Path

_REPO_ROOT = str(Path(__file__).resolve().parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)
from config.libnasty_paths import get_path

WS = get_path("workspace_root", ".")
OUTPUTS = get_path("outputs_root", ".")
PROJECTS = [
    "the abomination", "the aegis", "the anachronist", "the behemoth", "the courser", "the fiend",
    "the hunter", "the isotope", "the machinist", "the maverick", "the monster", "the prospector",
    "the psyker", "the train - re-railed", "the unstoppable", "the zealot", "appliance weapons",
    "BadBlood", "codex", "cohesion", "coyote tobacco chew", "deep end", "despair", "dreadsharks",
    "eagle", "fcomic", "gloss", "MERGEnasty", "mothership zeta ii", "paladin", "Pressure Washer",
    "Queek - A Point Lookout Companion", "radhorses", "servo", "stageright",
]
PIPELINES = {
    "creature": {"radhorses", "dreadsharks", "the behemoth", "the abomination", "the monster", "Queek - A Point Lookout Companion"},
    "worldspace": {"deep end", "mothership zeta ii", "the train - re-railed"},
    "materials": {"gloss", "servo", "paladin", "eagle"},
    "audio": {"Queek - A Point Lookout Companion", "Pressure Washer", "appliance weapons"},
    "merge_framework": {"cohesion", "codex", "MERGEnasty"},
    "f4se": {"coyote tobacco chew", "fcomic"},
    "quest_framework": {"BadBlood", "stageright", "fcomic", "the psyker", "the courser", "the anachronist", "cohesion", "codex"},
}
SKIP_DIRS = re.compile(r"(^|\\)(\.git|node_modules|venv|\.venv|_xedit\w*|native|backup\w*|superseded\w*|FO4Edit (Cache|Backups)|__pycache__)$", re.I)
EXT = (".esp", ".esm", ".esl", ".psc", ".pex", ".nif", ".dds", ".bgsm", ".bgem", ".hkx", ".xwm", ".fuz", ".wav", ".ba2", ".swf", ".cpp", ".h", ".xml", ".seq")
MAX_FILES = 400000


def scan(root):
    counts = Counter()
    plugins = {}
    has_cmake = False
    n = 0
    for dp, dns, fns in os.walk(root):
        dns[:] = [d for d in dns if not SKIP_DIRS.search(os.path.join(dp, d))]
        for f in fns:
            n += 1
            low = f.lower()
            if low == "cmakelists.txt":
                has_cmake = True
            ext = os.path.splitext(low)[1]
            if ext in EXT:
                counts[ext] += 1
                if ext in (".esp", ".esm", ".esl"):
                    p = os.path.join(dp, f)
                    try:
                        m = os.path.getmtime(p)
                    except OSError:
                        continue
                    plugins.setdefault(low, []).append((m, p))
        if n > MAX_FILES:
            break
    return counts, plugins, has_cmake, n


def pick_plugin(name, plugins):
    if not plugins:
        return None, []
    key = re.sub(r"^the |[^a-z0-9]", "", name.lower())
    def score(fn):
        base = re.sub(r"[^a-z0-9]", "", fn.rsplit(".", 1)[0])
        s = len(plugins[fn])
        if base == key or base == "the" + key:
            s += 10000
        elif " - " in fn:
            s -= 5000
        return s
    best = max(plugins, key=score)
    newest = max(plugins[best])[1]
    return best, newest


def version_for(name, plugin):
    if not OUTPUTS.exists():
        return None
    stem = (plugin or name).rsplit(".", 1)[0].lower()
    vers = []
    for d in OUTPUTS.iterdir():
        m = re.match(r"(.+?)\s+(\d+\.\d+\.\d+)$", d.name)
        if m and re.sub(r"[^a-z0-9]", "", m.group(1).lower()) in (re.sub(r"[^a-z0-9]", "", stem), re.sub(r"^the|[^a-z0-9]", "", name.lower())):
            vers.append(tuple(int(x) for x in m.group(2).split(".")))
    return ".".join(map(str, max(vers))) if vers else None


def main():
    overwrite = "--overwrite" in sys.argv
    summary = []
    for name in PROJECTS:
        root = WS / name
        if not root.exists():
            summary.append({"project": name, "status": "missing folder"})
            continue
        cfg_path = root / "build.config.json"
        counts, plugins, has_cmake, nfiles = scan(root)
        plugin, plugin_path = pick_plugin(name, plugins)
        roles = sorted(k for k, v in PIPELINES.items() if name in v)
        build_type = (
            "Merge" if "merge_framework" in roles and name == "MERGEnasty" else
            "F4SE DLL" if name == "coyote tobacco chew" else
            "Worldspace" if "worldspace" in roles else
            "Creature/Rig" if "creature" in roles else
            "Framework" if "merge_framework" in roles or "quest_framework" in roles else
            "Standard"
        )
        tools = ["fo4edit", "audit-suite", "bsarch"]
        if counts[".psc"]:
            tools += ["papyruscompiler", "caprica", "champollion"]
        if counts[".esp"] + counts[".esm"] + counts[".esl"]:
            tools += ["Spriggit.CLI"]
        if counts[".dds"]:
            tools += ["texconv", "texdiag"]
        if counts[".nif"]:
            tools += ["nif-check"]
        if counts[".hkx"]:
            tools += ["hkxcmd"]
        if counts[".xwm"] + counts[".fuz"] + counts[".wav"]:
            tools += ["ffmpeg", "xwmaencode", "vgmstream-cli", "fuz-extractor"]
        if has_cmake or counts[".cpp"]:
            tools += ["cmake", "ninja"]
        if "worldspace" in roles:
            tools += ["creationkit (previs, attended)"]
        cfg = {
            "ModName": name,
            "PluginName": plugin,
            "PluginPath": plugin_path,
            "Version": version_for(name, plugin),
            "BuildType": build_type,
            "Pipelines": roles,
            "Tools": sorted(set(tools)),
            "AssetCounts": {k: v for k, v in sorted(counts.items())},
            "ScriptSourceGlobs": ["src/**/*.psc", "Scripts/Source/User/**/*.psc", "Data/Scripts/Source/User/**/*.psc"],
            "LoudnessLUFS": -16 if "audio" in roles else None,
            "BuildCommand": None,
            "PackageCommand": None,
            "Notes": "Generated 2026-12-11 by _Tools/scripts/gen_build_configs.py. PluginPath is the newest copy of the most common plugin name in the folder; set it by hand when the canonical build differs. BuildCommand/PackageCommand stay null until a project build script is named, so just build/package fail loudly instead of guessing.",
        }
        if cfg_path.exists() and not overwrite:
            old = json.loads(cfg_path.read_text(encoding="utf-8"))
            for k, v in old.items():
                if k not in ("AssetCounts",) and v not in (None, [], ""):
                    cfg[k] = v
        cfg_path.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
        summary.append({"project": name, "plugin": plugin, "version": cfg["Version"], "type": build_type, "pipelines": roles, "files": nfiles, "tools": cfg["Tools"]})
        print(f"{name:36} {str(plugin):34} {str(cfg['Version']):8} {build_type:12} files={nfiles}", flush=True)
    out = WS / "_Tools" / "manifests" / "project-bindings.json"
    out.write_text(json.dumps(summary, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
