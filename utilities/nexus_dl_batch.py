import sys, json, os, subprocess, csv, datetime, hashlib
from pathlib import Path
_REPO_ROOT = str(Path(__file__).resolve().parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)
from config.libnasty_paths import get_path
pick = json.load(open(sys.argv[1], encoding='utf-8'))
root = sys.argv[2]
skip = set(int(x) for x in sys.argv[3].split(',')) if len(sys.argv) > 3 and sys.argv[3] else set()
dl = str(get_path('script_library', '.') / 'Agent Work Scripts' / 'Project Working Assets Tools' / 'nexus_dl.py')
CLEANUP_LOG = str(get_path('tools_root', '.') / '_cleanup-log.csv')
rows = []
for f in pick:
    if f['file_id'] in skip: continue
    out = os.path.join(root, '%d' % f['mod'])
    if os.path.exists(os.path.join(out, f['name'])) and os.path.getsize(os.path.join(out, f['name'])) == f['size']:
        print('have', f['name']); continue
    r = subprocess.run([sys.executable, '-I', dl, str(f['mod']), out, str(f['file_id'])], capture_output=True, text=True)
    print(r.stdout.strip() or r.stderr.strip()[-400:], flush=True)
    p = os.path.join(out, f['name'])
    if os.path.exists(p):
        h = hashlib.sha256(open(p, 'rb').read()).hexdigest().upper()
        rows.append([datetime.datetime.now().isoformat(timespec='seconds'), 'download', 'https://www.nexusmods.com/fallout4/mods/%d file %d' % (f['mod'], f['file_id']), p, h, 'FYI 2.0.0 source (KC 2026-11-29: Just download them)'])
with open(CLEANUP_LOG, 'a', newline='', encoding='utf-8') as fh:
    csv.writer(fh).writerows(rows)
print('done', len(rows))
