import csv, hashlib, os, shutil, datetime
S = "C:/Users/User/AppData/Local/Temp/claude/b70d0e96dfc39538/294f17d3-e80a-44f5-bc3e-5a66bcfa73ce/scratchpad/rsdl"
DL = "D:/SICKnasty Suite/downloads"
ROOT = "D:/SICKnasty Suite/mods/ReShade/Root"
BK = "F:/Claude/backup/SICKnasty Suite ReShade/moved out of Root 2026-12-02"
def h(p):
    s = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            s.update(b)
    return s.hexdigest().upper()
now = lambda: datetime.datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
rows = []
items = [
    ("ReShade_Setup_6.8.0_Addon.exe", "AFE4C8F13048306307983B8B3D41D5BF00A86820440B0E57DEA10950E1176445",
     "[General]\r\nmanualURL=https://reshade.me/downloads/ReShade_Setup_6.8.0_Addon.exe\r\nprompt=Download ReShade 6.8.0 with full add-on support (ReShade_Setup_6.8.0_Addon.exe) from reshade.me\r\ninstalled=true\r\n"),
    ("reshade-shaders-fd0022170615ce0d8162d219bff07232fa6dd84f.zip", "A3B110BA5118F3B944D74F0B0746C21280071D389ED98D615BF3C4B3A1778586",
     "[General]\r\ndirectURL=https://github.com/crosire/reshade-shaders/archive/fd0022170615ce0d8162d219bff07232fa6dd84f.zip\r\ninstalled=true\r\n"),
    ("SweetFX-93ddf39b357f5da534ed6d34ba4ec8cc7dcfa361.zip", "E1E1D6515D29C65FCF115C9692A1C5F91FFB8D9734E6871BCF67AC48588DBBCE",
     "[General]\r\ndirectURL=https://github.com/CeeJayDK/SweetFX/archive/93ddf39b357f5da534ed6d34ba4ec8cc7dcfa361.zip\r\ninstalled=true\r\n"),
]
for name, want, meta in items:
    src, dst = S + "/" + name, DL + "/" + name
    if os.path.exists(dst) or os.path.exists(dst + ".meta"):
        raise SystemExit("already exists: " + dst)
    if h(src) != want:
        raise SystemExit("source hash changed: " + name)
    shutil.copyfile(src, dst)
    if h(dst) != want:
        raise SystemExit("copy hash mismatch: " + name)
    open(dst + ".meta", "wb").write(meta.encode("utf-8"))
    rows.append([now(), "copy+verify", src, dst, want, "Wabbajack source for ReShade mod (KC 2026-12-02: manualURL + GitHub shaders)"])
    rows.append([now(), "create", dst + ".meta", "", h(dst + ".meta"), "Wabbajack .meta"])
os.makedirs(BK, exist_ok=True)
for name in ["ReShade_Setup_6.8.0.exe", "ReShade_Setup_6.8.0_Addon.exe"]:
    src, dst = ROOT + "/" + name, BK + "/" + name
    hs = h(src)
    tmp = dst + ".part"
    shutil.copyfile(src, tmp)
    if h(tmp) != hs:
        raise SystemExit("backup hash mismatch: " + name)
    os.replace(tmp, dst)
    os.remove(src)
    rows.append([now(), "move+verify", src, dst, hs, "setup exe out of ReShade Root (would be copied into game root); Addon exe now sourced from downloads"])
with open("D:/Claude/_cleanup-log.csv", "a", newline="", encoding="utf-8") as f:
    csv.writer(f, quoting=csv.QUOTE_ALL).writerows(rows)
for r in rows:
    print(r[1], r[3] or r[2])
