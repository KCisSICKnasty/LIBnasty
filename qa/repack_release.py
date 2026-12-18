import sys, os, shutil, hashlib, csv, datetime, subprocess, json
from pathlib import Path
_REPO_ROOT = str(Path(__file__).resolve().parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)
from config.libnasty_paths import get_path

SZ = os.environ.get("LIBNASTY_7ZIP") or shutil.which("7z.exe") or next((p for p in [os.path.join(os.environ.get(k, ""), "7-Zip", "7z.exe") for k in ("ProgramFiles", "ProgramFiles(x86)") if os.environ.get(k)] if os.path.isfile(p)), "")
if not SZ:
    sys.exit("Set LIBNASTY_7ZIP or install 7-Zip on PATH")
LOG = str(get_path("tools_root", ".") / "_cleanup-log.csv")


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest().upper()


def log(action, src, dst, digest, note):
    with open(LOG, "a", newline="", encoding="utf-8") as f:
        csv.writer(f).writerow([datetime.datetime.now().isoformat(timespec="seconds"), action, src, dst, digest, note])


spec = json.load(open(sys.argv[1], encoding="utf-8"))
zipp, stage, files, mod, note = spec["zip"], spec["stage"], spec["files"], spec["mod"], spec["note"]
work = spec["work"]
os.makedirs(work, exist_ok=True)
newz = os.path.join(work, os.path.basename(zipp))
if os.path.exists(newz):
    os.remove(newz)
oh = sha(zipp)
shutil.copy2(zipp, newz)
assert sha(newz) == oh
listed = subprocess.run([SZ, "l", "-slt", newz], capture_output=True, text=True).stdout
paths = {l[7:].strip().replace("/", "\\").lower() for l in listed.splitlines() if l.startswith("Path = ")}
for rel in files:
    assert rel.replace("/", "\\").lower() in paths, "not in zip: " + rel
    assert os.path.isfile(os.path.join(stage, rel)), rel
store = [f for f in files if f.lower().endswith((".ba2", ".dds"))]
defl = [f for f in files if f not in store]
for group, args in ((defl, ["-mx=9", "-mm=Deflate", "-mfb=258", "-mpass=15"]), (store, ["-mx=0"])):
    if not group:
        continue
    lst = os.path.join(work, "list.txt")
    open(lst, "w", encoding="utf-8").write("\n".join(group))
    r = subprocess.run([SZ, "a", "-tzip"] + args + [newz, "@" + lst], cwd=stage, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    os.remove(lst)
t = subprocess.run([SZ, "t", newz], capture_output=True, text=True).stdout
assert "Everything is Ok" in t, t[-500:]
after = subprocess.run([SZ, "l", "-slt", newz], capture_output=True, text=True).stdout
apaths = [l[7:].strip().replace("/", "\\").lower() for l in after.splitlines() if l.startswith("Path = ")]
assert len(apaths) == len(set(apaths)) and set(apaths) == paths, "entry set changed"
for rel in files:
    x = subprocess.run([SZ, "e", "-so", newz, rel.replace("/", "\\")], capture_output=True).stdout
    assert hashlib.sha256(x).hexdigest().upper() == sha(os.path.join(stage, rel)), "readback " + rel
nh = sha(newz)
print(mod, "old", oh[:8], "new", nh[:8], os.path.getsize(newz), "entries", len(apaths), "replaced", len(files))
json.dump({"old": oh, "new": nh, "size": os.path.getsize(newz)}, open(os.path.join(work, "result.json"), "w"))
