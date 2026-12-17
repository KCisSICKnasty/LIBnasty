import json
import subprocess
from pathlib import Path

ROOT = Path(r"D:\Claude\_Tools")
BIN = ROOT / "bin"
OUT = ROOT / "manifests" / "agent-tooling.json"

LOCAL = {
    "papyruscompiler": r"D:\SteamLibrary\steamapps\common\Fallout 4\Papyrus Compiler\PapyrusCompiler.exe",
    "archive2": r"D:\SteamLibrary\steamapps\common\Fallout 4\Tools\Archive2\Archive2.exe",
    "creationkit": r"D:\SteamLibrary\steamapps\common\Fallout 4\CreationKit.exe",
    "fo4edit": r"D:\xEdit 4.1.5q\xFOEdit.exe",
    "fo4edit-qac": r"D:\FO4Edit\FO4EditQuickAutoClean.exe",
    "bsarch": r"F:\Claude\Sources\Tools\BMAT 0.8.4\BSArch Module\Tools\BMAT\BSArch\BSArch64.exe",
    "caprica": r"F:\Claude\Sources\Tools\Caprica.v0.3.0\Caprica.exe",
    "champollion": r"F:\Claude\Sources\Tools\Champollion GUI v2.1.0.1-92452-2-1-0-1-1706493527\Champollion.exe",
    "pyro": r"F:\Claude\Sources\Tools\pyro-master-1656807840\pyro.exe",
    "classic": r"F:\Claude\Sources\Tools\CLASSIC 56255 9.1.0 2026-10-18T09-01Z LKSG8HbVu\CLASSIC.exe",
    "resaver": r"F:\Claude\Sources\Tools\Modders Resources\FallrimTools -- Script cleaning and more\ReSaver.exe",
    "hkxcmd": r"F:\Claude\Sources\Tools\Cathedral Assets Optimizer\bin\hkxcmd.exe",
    "lootcli": r"F:\Claude\Sources\Tools\MO2 Editor\loot\lootcli.exe",
    "synthesis": r"F:\Claude\Sources\Tools\Synthesis\Synthesis.exe",
    "xwmaencode": r"F:\Claude\Sources\Tools\Modders Resources\MultiXwm\bin\xWMAEncode.exe",
    "sox": r"F:\Claude\Tools\SoX\sox.exe",
    "ffmpeg": r"F:\Claude\Sources\Tools\Fallout34 Installer\Fallout34_Installer_v0.9.160\payload\bin\ffmpeg.exe",
    "blender": r"F:\Claude\Sources\Tools\Blender\blender.exe",
    "fuz-extractor": r"F:\Claude\Tools\fuz_extractor\fuz_extractor.exe",
    "7z": r"C:\Program Files\7-Zip\7z.exe",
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
            p = Path(r"C:\Program Files\NanaZip\NanaZip.Console.exe")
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
