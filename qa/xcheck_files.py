import sys, os, glob, shutil, subprocess, json
sys.path.insert(0, r"D:\Claude\MERGEnasty\src")
from mergenasty.esp.binary import load_plugin

X = r"D:\Claude\f34-retool\xdata\Data"
MODS = r"D:\SICKnasty Suite\mods"
GAME = r"D:\SteamLibrary\steamapps\common\Fallout 4\Data"
PS = r"F:\Claude\Script Library\Agent Work Scripts\Project Working Assets Tools\xedit-check.ps1"
tag = sys.argv[1]
files = sys.argv[2:]
extra = {}
for f in files:
    if f.startswith("@"):
        for p in glob.glob(f[1:]):
            extra[os.path.basename(p).lower()] = p
files = [f for f in files if not f.startswith("@")]
targets = [os.path.basename(f) for f in files]
bk = os.path.join(r"D:\Claude\f34-retool\xdata", "bak-xcheck-" + tag)
os.makedirs(bk, exist_ok=True)
have = {f.lower(): f for f in os.listdir(X)}
placed, order, seen = [], [], set()


def place(src, name):
    if name.lower() in have:
        dst = os.path.join(X, have[name.lower()])
        if not os.path.exists(os.path.join(bk, have[name.lower()])):
            shutil.copy2(dst, os.path.join(bk, have[name.lower()]))
    else:
        placed.append(name)
    shutil.copy2(src, os.path.join(X, name))
    have[name.lower()] = name


def locate(m):
    if m.lower() in extra:
        return extra[m.lower()]
    if m.lower() in have:
        return os.path.join(X, have[m.lower()])
    hits = [os.path.join(MODS, d, m) for d in os.listdir(MODS) if os.path.isfile(os.path.join(MODS, d, m))]
    if hits:
        return hits[-1]
    g = os.path.join(GAME, m)
    if os.path.exists(g):
        return g
    extra2 = {"armorkeywords.esm": r"F:\Claude\Sources\AWKCR\Armor and Weapon Keywords Community Resource 9.2.1-6091-v9-2-1-1772676552\Armor and Weapon Keywords Community Resource v9.2.1\ArmorKeywords.esm"}
    return extra2.get(m.lower())


def need(m):
    if m.lower() in seen or m.lower() == "fallout4.esm":
        return
    seen.add(m.lower())
    p = locate(m)
    if not p:
        print("MISSING MASTER", m)
        return
    if m.lower() in extra or m.lower() not in have:
        place(p, os.path.basename(p))
    P = load_plugin(open(p, "rb").read(), m)
    for mm in P.masters:
        need(str(mm))
    order.append(os.path.basename(p))


for f in files:
    P = load_plugin(open(f, "rb").read(), os.path.basename(f))
    for mm in P.masters:
        need(str(mm))
for f in files:
    place(f, os.path.basename(f))
    seen.add(os.path.basename(f).lower())
pl = os.path.join(r"D:\Claude\f34-retool\xdata", "plugins-%s.txt" % tag)
open(pl, "w").write("\n".join("*" + n for n in order + targets) + "\n")
r = subprocess.run(["powershell", "-NoProfile", "-Command", "& '%s' -PluginsFile '%s' -DataPath '%s' -Targets %s" % (PS, pl, X, ",".join("'%s'" % t.replace("'", "''") for t in (targets if len(targets) > 1 else targets + [order[-1]])))], capture_output=True, text=True, timeout=3600)
log = open(r"D:\xEdit 4.1.5q\KC_Check_Plugins.txt", encoding="utf-8", errors="replace").read()
for n in os.listdir(bk):
    shutil.copy2(os.path.join(bk, n), os.path.join(X, n))
for n in placed:
    if n.lower() not in {x.lower() for x in os.listdir(bk)}:
        os.remove(os.path.join(X, n))
shutil.rmtree(bk)
print("\n".join(l for l in log.splitlines() if l.strip())[-4000:])
