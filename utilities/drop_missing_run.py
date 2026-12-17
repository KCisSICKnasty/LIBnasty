import sys, os, glob, shutil, subprocess, hashlib
sys.path.insert(0, r"D:\Claude\MERGEnasty\src")
from mergenasty.esp.binary import load_plugin

X = r"D:\Claude\f34-retool\xdata\Data"
MODS = r"D:\SICKnasty Suite\mods"
GAME = r"D:\SteamLibrary\steamapps\common\Fallout 4\Data"
PS = r"F:\Claude\Script Library\Agent Work Scripts\Project Working Assets Tools\xedit-check.ps1"
KCDIR = r"D:\Claude\tools\xedit-kc"
SCRIPT = os.path.join(KCDIR, "KC Drop Missing Masters.pas")
src, out, mode, drop = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4:]
name = os.path.basename(src)
tag = "dm-" + os.path.splitext(name)[0].replace(" ", "_")
bk = os.path.join(r"D:\Claude\f34-retool\xdata", "bak-" + tag)
os.makedirs(bk, exist_ok=True)
have = {f.lower(): f for f in os.listdir(X)}
placed, order, seen = [], [], set()


def place(p, n):
    if n.lower() in have:
        dst = os.path.join(X, have[n.lower()])
        if not os.path.exists(os.path.join(bk, have[n.lower()])):
            shutil.copy2(dst, os.path.join(bk, have[n.lower()]))
    else:
        placed.append(n)
    shutil.copy2(p, os.path.join(X, n))
    have[n.lower()] = n


def locate(m):
    if m.lower() in have:
        return os.path.join(X, have[m.lower()])
    hits = [os.path.join(MODS, d, m) for d in os.listdir(MODS) if os.path.isfile(os.path.join(MODS, d, m))]
    if hits:
        return hits[-1]
    g = os.path.join(GAME, m)
    if os.path.exists(g):
        return g
    extra = {"armorkeywords.esm": r"F:\Claude\Sources\AWKCR\Armor and Weapon Keywords Community Resource 9.2.1-6091-v9-2-1-1772676552\Armor and Weapon Keywords Community Resource v9.2.1\ArmorKeywords.esm"}
    return extra.get(m.lower())


def need(m):
    if m.lower() in seen or m.lower() == "fallout4.esm":
        return
    seen.add(m.lower())
    p = locate(m)
    if not p:
        print("MISSING MASTER", m)
        return
    if m.lower() not in have:
        place(p, os.path.basename(p))
    for mm in load_plugin(open(p, "rb").read(), m).masters:
        need(str(mm))
    order.append(os.path.basename(p))


for mm in load_plugin(open(src, "rb").read(), name).masters:
    need(str(mm))
place(src, name)
pl = os.path.join(r"D:\Claude\f34-retool\xdata", "plugins-%s.txt" % tag)
open(pl, "w").write("\n".join("*" + n for n in order + [name]) + "\n")
open(os.path.join(KCDIR, "KC_Drop_Missing.txt"), "w").write("\n".join([name, mode] + drop) + "\n")
done = os.path.join(KCDIR, "KC_Drop_Missing_done.txt")
if os.path.exists(done):
    os.remove(done)
r = subprocess.run(["powershell", "-NoProfile", "-Command", "& '%s' -PluginsFile '%s' -DataPath '%s' -Script '%s' -CompletionFile '%s' -Targets '%s' -TimeoutSec 3000 -PseudoESL" % (PS, pl, X, SCRIPT, done, name.replace("'", "''"))], capture_output=True, text=True, timeout=3600)
ok = os.path.exists(done)
res = os.path.join(X, name)
if ok:
    shutil.copy2(res, out)
for n in os.listdir(bk):
    shutil.copy2(os.path.join(bk, n), os.path.join(X, n))
for n in placed:
    if n.lower() not in {x.lower() for x in os.listdir(bk)}:
        p = os.path.join(X, n)
        if os.path.exists(p):
            os.remove(p)
shutil.rmtree(bk)
if not ok:
    print("NO COMPLETION FILE")
    print(r.stdout[-3000:], r.stderr[-1500:])
    sys.exit(1)
lines = open(done, encoding="utf-8", errors="replace").read().splitlines()
print("\n".join(l for l in lines if not l.startswith("MASTER ")))
print("masters after:", sum(1 for l in lines if l.startswith("MASTER ")), "dropped still present:", [l for l in lines if l.startswith("MASTER ") and l[7:].lower() in [d.lower() for d in drop]])
print("out", out, hashlib.sha256(open(out, "rb").read()).hexdigest().upper()[:8])
