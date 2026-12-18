import os, sys, shutil, hashlib, csv, datetime
from pathlib import Path
_REPO_ROOT = str(Path(__file__).resolve().parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)
from config.libnasty_paths import get_path
CLEANUP_LOG = str(get_path('tools_root', '.') / '_cleanup-log.csv')

src, dst, note = sys.argv[1], sys.argv[2], sys.argv[3]


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 22), b''):
            h.update(b)
    return h.hexdigest().upper()


assert os.path.isdir(src) and not os.path.exists(dst)
rows = []
for dp, _, fn in os.walk(src):
    for f in fn:
        s = os.path.join(dp, f)
        d = os.path.join(dst, os.path.relpath(s, src))
        os.makedirs(os.path.dirname(d), exist_ok=True)
        shutil.copy2(s, d)
        h = sha(s)
        assert sha(d) == h, s
        rows.append((s, d, h))
now = datetime.datetime.now().isoformat(timespec='seconds')
with open(CLEANUP_LOG, 'a', newline='', encoding='utf-8') as f:
    w = csv.writer(f)
    for s, d, h in rows:
        w.writerow([now, 'move', s, d, h, note])
shutil.rmtree(src)
print(len(rows), 'files moved')
