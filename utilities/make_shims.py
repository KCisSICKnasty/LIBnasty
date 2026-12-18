import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

_REPO_ROOT = str(Path(__file__).resolve().parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)
from config.libnasty_paths import get_path

_WORK = get_path("workspace_root", ".")
_FO4 = get_path("fo4_root", ".")
_XEDIT_DIR = get_path("xedit_exe", "xFOEdit.exe").parent
_SOURCES_TOOLS = get_path("sources_root", ".") / "Tools"
_TOOLS = get_path("tools_root", ".")
_PF = Path(os.environ.get("ProgramFiles", "."))

ROOT = _WORK / "_Tools"
BIN = ROOT / "bin"
OUT = ROOT / "manifests" / "agent-tooling.json"

LOCAL = {
    "papyruscompiler": str(_FO4 / "Papyrus Compiler" / "PapyrusCompiler.exe"),
    "archive2": str(_FO4 / "Tools" / "Archive2" / "Archive2.exe"),
    "creationkit": str(_FO4 / "CreationKit.exe"),
    "fo4edit": str(_XEDIT_DIR / "xFOEdit.exe"),
    "fo4edit-qac": str(os.environ.get("LIBNASTY_FO4EDIT_QAC") or (_XEDIT_DIR / "FO4EditQuickAutoClean.exe")),
    "bsarch": str(_SOURCES_TOOLS / "BMAT 0.8.4" / "BSArch Module" / "Tools" / "BMAT" / "BSArch" / "BSArch64.exe"),
    "caprica": str(_SOURCES_TOOLS / "Caprica.v0.3.0" / "Caprica.exe"),
    "champollion": str(os.environ.get("LIBNASTY_CHAMPOLLION") or (_SOURCES_TOOLS / "Champollion GUI v2.1.0.1-92452-2-1-0-1-1706493527" / "Champollion.exe")),
    "pyro": str(_SOURCES_TOOLS / "pyro-master-1656807840" / "pyro.exe"),
    "classic": str(_SOURCES_TOOLS / "CLASSIC 56255 9.1.0 2026-10-18T09-01Z LKSG8HbVu" / "CLASSIC.exe"),
    "resaver": str(_SOURCES_TOOLS / "Modders Resources" / "FallrimTools -- Script cleaning and more" / "ReSaver.exe"),
    "hkxcmd": str(_SOURCES_TOOLS / "Cathedral Assets Optimizer" / "bin" / "hkxcmd.exe"),
    "lootcli": str(_SOURCES_TOOLS / "MO2 Editor" / "loot" / "lootcli.exe"),
    "synthesis": str(_SOURCES_TOOLS / "Synthesis" / "Synthesis.exe"),
    "xwmaencode": str(_SOURCES_TOOLS / "Modders Resources" / "MultiXwm" / "bin" / "xWMAEncode.exe"),
    "sox": str(_TOOLS / "SoX" / "sox.exe"),
    "ffmpeg": str(shutil.which("ffmpeg.exe") or (_SOURCES_TOOLS / "Fallout34 Installer" / "Fallout34_Installer_v0.9.160" / "payload" / "bin" / "ffmpeg.exe")),
    "blender": str(os.environ.get("LIBNASTY_BLENDER") or shutil.which("blender.exe") or (_SOURCES_TOOLS / "Blender" / "blender.exe")),
    "fuz-extractor": str(_TOOLS / "fuz_extractor" / "fuz_extractor.exe"),
    "7z": str(os.environ.get("LIBNASTY_7ZIP") or shutil.which("7z.exe") or (_PF / "7-Zip" / "7z.exe")),
}

PROBE = {
    "just": ["--version"], "jq": ["--version"], "yq": ["--version"], "sd": ["--version"],
    "rg": ["--version"], "fd": ["--version"], "oxipng": ["--version"], "texconv": [],
    "texdiag": [], "texassemble": [], "vgmstream-cli": ["-h"], "Spriggit.CLI": ["--version"],
    "ffmpeg": ["-version"], "sox": ["--version"], "7z": [], "blender": ["--version"],
    "caprica": ["--help"], "papyruscompiler": [], "hkxcmd": ["help"],
}

GUI_ONLY = {"creationkit", "fo4edit", "classic", "resaver", "synthesis", "champollion", "fo4edit-qac"}


def main():
    BIN.mkdir(parents=True, exist_ok=True)
    tools = {}
    for name, path in LOCAL.items():
        p = Path(path)
        if not p.exists() and name == "7z":
            p = _PF / "NanaZip" / "NanaZip.Console.exe"
        if not p.exists():
            tools[name] = {"path": path, "status": "missing"}
            continue
        (BIN / f"{name}.cmd").write_text(f'@"{p}" %*\r\n', encoding="ascii")
        tools[name] = {"path": str(p), "shim": str(BIN / f"{name}.cmd"), "status": "gui/no-cli-probe" if name in GUI_ONLY else "found"}
    installed = json.loads((ROOT / "manifests" / "installed-tools.json").read_text(encoding="utf-8"))
    for name, rec in installed.items():
        for s in rec.get("shims", []):
            tools[Path(s).stem] = {"path": rec["path"][0], "shim": s, "version": rec.get("tag"), "source": rec["repo"], "status": "installed"}
    for name, rec in tools.items():
        if "shim" not in rec or name not in PROBE:
            continue
        try:
            r = subprocess.run(["cmd", "/c", rec["shim"], *PROBE[name]], capture_output=True, text=True, timeout=30, stdin=subprocess.DEVNULL)
            line = ((r.stdout or "") + (r.stderr or "")).strip().splitlines()
            rec["probe"] = line[0][:160] if line else f"exit {r.returncode}"
            rec["probe_ok"] = bool(line)
        except Exception as e:
            rec["probe"] = f"error: {e}"
            rec["probe_ok"] = False
    data = {"generated": "2026-12-11", "bin": str(BIN), "tools": tools}
    OUT.write_text(json.dumps(data, indent=2), encoding="utf-8")
    for n, r in sorted(tools.items()):
        print(f"{n:16} {r['status']:16} {r.get('probe', '')[:90]}")


if __name__ == "__main__":
    main()
