import sys, json, os, re, urllib.request
from pathlib import Path
_REPO_ROOT = str(Path(__file__).resolve().parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)
from config.libnasty_paths import get_path
sys.path.insert(0, str(get_path('script_library', '.') / 'Agent Work Scripts' / 'Project Working Assets Tools'))
from nexus_dl import key, api

k = key()
mods = [int(x) for x in sys.argv[2].split(',')]
have_dirs = sys.argv[3].split('|')
have = set()
for d in have_dirs:
    for r, _, fs in os.walk(d):
        for f in fs: have.add(f.lower())
plan = []
for m in mods:
    try:
        files = api('games/fallout4/mods/%d/files.json' % m, k)['files']
    except Exception as e:
        print('ERR', m, e); continue
    for f in files:
        cat = f.get('category_name') or ''
        if cat in ('OLD_VERSION', 'ARCHIVED', 'DELETED') or cat is None: continue
        name = f['file_name']
        got = name.lower() in have
        plan.append({'mod': m, 'file_id': f['file_id'], 'name': name, 'cat': cat, 'version': f.get('version'), 'size': f.get('size_in_bytes') or 0, 'have': got, 'uploaded': f.get('uploaded_time')})
json.dump(plan, open(sys.argv[1], 'w', encoding='utf-8'), indent=1)
need = [p for p in plan if not p['have']]
for p in need: print('%6d %9d %-12s %-10s %s' % (p['mod'], p['file_id'], p['cat'], p['version'], p['name']))
print('files', len(plan), 'need', len(need), 'MB', round(sum(p['size'] for p in need) / 1e6, 1))
