import os, sys, hashlib, shutil, csv, datetime
from pathlib import Path
_REPO_ROOT = str(Path(__file__).resolve().parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)
from config.libnasty_paths import get_path

D = str(get_path('workspace_root', '.') / 'Claude outputs')
F = str(get_path('outputs_root', '.'))
CLEANUP_LOG = str(get_path('tools_root', '.') / '_cleanup-log.csv')
def h(p):
    s = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 22), b''):
            s.update(b)
    return s.hexdigest().upper()
for folder in sys.argv[1:]:
    for name in os.listdir(os.path.join(D, folder)):
        src = os.path.join(D, folder, name)
        if not os.path.isfile(src):
            continue
        dst = os.path.join(F, folder, name)
        hs = h(src)
        if os.path.exists(dst) and h(dst) == hs:
            print('same   ', folder, name)
            continue
        bad = dst + '.corrupt-2026-11-24'
        if os.path.exists(dst):
            os.replace(dst, bad)
        shutil.copy2(src, dst + '.tmp')
        assert h(dst + '.tmp') == hs
        os.replace(dst + '.tmp', dst)
        if os.path.exists(bad):
            os.remove(bad)
        with open(CLEANUP_LOG, 'a', newline='') as f:
            csv.writer(f).writerow([datetime.datetime.now().isoformat(timespec='seconds'), 'recopy-verify', src, dst, hs, 'replaced corrupt F copy from 11-24 move'])
        print('fixed  ', folder, name, hs[:8])
