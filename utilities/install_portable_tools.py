import hashlib
import json
import re
import shutil
import sys
import urllib.request
import zipfile
from pathlib import Path

_REPO_ROOT = str(Path(__file__).resolve().parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)
from config.libnasty_paths import get_path

ROOT = get_path("workspace_root", ".") / "_Tools"
BIN = ROOT / "bin"
PKG = ROOT / "pkg"
MANIFEST = ROOT / "manifests" / "installed-tools.json"
UA = {"User-Agent": "sicknasty-toolchain/1.0", "Accept": "application/vnd.github+json"}

GITHUB = [
    ("just", "casey/just", r"x86_64-pc-windows-msvc\.zip$", ["just.exe"]),
    ("jq", "jqlang/jq", r"^jq-windows-amd64\.exe$", None),
    ("yq", "mikefarah/yq", r"^yq_windows_amd64\.exe$", None),
    ("sd", "chmln/sd", r"x86_64-pc-windows-msvc\.zip$", ["sd.exe"]),
    ("rg", "BurntSushi/ripgrep", r"x86_64-pc-windows-msvc\.zip$", ["rg.exe"]),
    ("fd", "sharkdp/fd", r"x86_64-pc-windows-msvc\.zip$", ["fd.exe"]),
    ("oxipng", "shssoichiro/oxipng", r"x86_64-pc-windows-msvc\.zip$", ["oxipng.exe"]),
    ("texconv", "microsoft/DirectXTex", r"^texconv\.exe$", None),
    ("texdiag", "microsoft/DirectXTex", r"^texdiag\.exe$", None),
    ("texassemble", "microsoft/DirectXTex", r"^texassemble\.exe$", None),
    ("vgmstream-cli", "vgmstream/vgmstream", r"^vgmstream-win64\.zip$", ["vgmstream-cli.exe"]),
    ("spriggit", "Mutagen-Modding/Spriggit", r"^SpriggitCLI\.zip$", ["Spriggit.CLI.exe"]),
]


def get(url, headers=UA):
    return urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=120)


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest().upper()


def release(repo):
    with get(f"https://api.github.com/repos/{repo}/releases/latest") as r:
        return json.load(r)


def install(name, repo, pattern, wanted, record):
    rel = release(repo)
    asset = next((a for a in rel["assets"] if re.search(pattern, a["name"])), None)
    if not asset:
        record[name] = {"repo": repo, "status": "no matching asset", "tag": rel.get("tag_name")}
        return
    dest = PKG / name / rel["tag_name"]
    dest.mkdir(parents=True, exist_ok=True)
    dl = dest / asset["name"]
    if not dl.exists():
        with get(asset["browser_download_url"], {"User-Agent": UA["User-Agent"]}) as r, open(dl, "wb") as o:
            shutil.copyfileobj(r, o)
    exes = []
    if dl.suffix.lower() == ".zip":
        with zipfile.ZipFile(dl) as z:
            bad = [m for m in z.namelist() if m.startswith(("/", "\\")) or ".." in Path(m).parts]
            if bad:
                raise RuntimeError(f"unsafe zip member in {dl}")
            z.extractall(dest / "x")
        for w in wanted:
            found = next((p for p in (dest / "x").rglob(w)), None)
            if found:
                exes.append(found)
    else:
        exes.append(dl)
    shims = []
    for exe in exes:
        target = exe
        if name == "jq":
            target = dest / "jq.exe"
            shutil.copyfile(exe, target)
        if name == "yq":
            target = dest / "yq.exe"
            shutil.copyfile(exe, target)
        shim = BIN / (target.stem + ".cmd")
        shim.write_text(f'@"{target}" %*\r\n', encoding="ascii")
        shims.append(str(shim))
    record[name] = {
        "repo": repo,
        "tag": rel["tag_name"],
        "asset": asset["name"],
        "sha256": sha256(dl),
        "path": [str(e) for e in exes],
        "shims": shims,
        "status": "installed" if exes else "asset downloaded, exe not found",
    }


def main():
    BIN.mkdir(parents=True, exist_ok=True)
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    record = json.loads(MANIFEST.read_text(encoding="utf-8")) if MANIFEST.exists() else {}
    only = set(sys.argv[1:])
    for name, repo, pattern, wanted in GITHUB:
        if only and name not in only:
            continue
        try:
            install(name, repo, pattern, wanted or [], record)
        except Exception as e:
            record[name] = {"repo": repo, "status": f"error: {e}"}
        print(name, record[name].get("tag"), record[name]["status"])
    MANIFEST.write_text(json.dumps(record, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
