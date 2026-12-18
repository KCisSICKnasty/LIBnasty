import os, sys, struct, gzip, json, time
from pathlib import Path

_REPO_ROOT = str(Path(__file__).resolve().parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)
from config.libnasty_paths import get_path

GAME = str(get_path('fo4_root', r'D:\SteamLibrary\steamapps\common\Fallout 4') / 'Data')
MO2 = str(get_path('mo2_root', r'D:\SICKnasty Suite') / 'mods')
OUT = str(get_path('tools_root', r'D:\Claude\tools') / 'cache' / 'asset_index.json.gz')

def ba2_names(path):
    with open(path, 'rb') as f:
        h = f.read(24)
        if len(h) < 24 or h[:4] != b'BTDX':
            return []
        ver, typ, count, nameoff = struct.unpack_from('<I4sIQ', h, 4)
        f.seek(nameoff)
        raw = f.read()
    out = []; p = 0
    for _ in range(count):
        if p + 2 > len(raw): break
        n = struct.unpack_from('<H', raw, p)[0]
        out.append(raw[p + 2:p + 2 + n].decode('cp1252', 'replace').replace('/', '\\').lower())
        p += 2 + n
    return out

def walk_loose(root, skip_ext=('.ba2', '.esp', '.esm', '.esl', '.ini', '.txt', '.md', '.json', '.xml', '.png', '.jpg')):
    res = []
    stack = [root]
    while stack:
        d = stack.pop()
        try:
            it = os.scandir(d)
        except OSError:
            continue
        with it:
            for e in it:
                if e.is_dir(follow_symlinks=False):
                    if e.name.lower() in ('fomod', 'source', 'docs'):
                        continue
                    stack.append(e.path)
                else:
                    n = e.name.lower()
                    if n.endswith(skip_ext):
                        continue
                    res.append(os.path.relpath(e.path, root).lower())
    return res

def main():
    t = time.time()
    idx = {'game': {}, 'mo2': {}}
    for n in os.listdir(GAME):
        if n.lower().endswith('.ba2'):
            idx['game'][n] = ba2_names(os.path.join(GAME, n))
    idx['game']['<loose>'] = walk_loose(GAME)
    for m in sorted(os.listdir(MO2)):
        mp = os.path.join(MO2, m)
        if not os.path.isdir(mp): continue
        ent = {}
        for n in os.listdir(mp):
            if n.lower().endswith('.ba2'):
                try: ent[n] = ba2_names(os.path.join(mp, n))
                except Exception as ex: ent[n] = []
        ent['<loose>'] = walk_loose(mp)
        idx['mo2'][m] = ent
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with gzip.open(OUT, 'wt', encoding='utf-8') as f:
        json.dump(idx, f)
    tot = sum(len(v) for v in idx['game'].values()) + sum(len(x) for e in idx['mo2'].values() for x in e.values())
    print('mods', len(idx['mo2']), 'entries', tot, 'secs', round(time.time() - t))

if __name__ == '__main__':
    main()
