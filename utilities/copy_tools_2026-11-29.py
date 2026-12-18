import os, sys, shutil, hashlib, csv, datetime
from pathlib import Path
_REPO_ROOT = str(Path(__file__).resolve().parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)
from config.libnasty_paths import get_path

def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 22), b''): h.update(b)
    return h.hexdigest().upper()

_SOURCES = get_path("sources_root", ".")
_F_ROOT = _SOURCES.parent if str(_SOURCES) != "." else Path(".")
jobs = [
    (str(_F_ROOT / 'FO4 Header Patcher.exe'), str(_SOURCES / 'Tools' / 'FO4 Header Patcher 112006 1.7 (dovakhin1998)' / 'FO4 Header Patcher.exe')),
    (str(_F_ROOT / 'FO4 Header Patcher - Source Code 112006 1.7 2026-11-29T18-46Z 6VzRnT48b'), str(_SOURCES / 'Tools' / 'FO4 Header Patcher 112006 1.7 (dovakhin1998)' / 'source')),
    (str(_F_ROOT / 'Everything-1.5.0.1424b.x64'), str(_SOURCES / 'Tools' / 'Everything 1.5.0.1424b x64 (voidtools)')),
]
log = open(str(get_path("tools_root", ".") / '_cleanup-log.csv'), 'a', newline='', encoding='utf-8')
w = csv.writer(log)
for src, dst in jobs:
    files = [src] if os.path.isfile(src) else [os.path.join(r, f) for r, _, fs in os.walk(src) for f in fs]
    for f in files:
        rel = os.path.basename(f) if os.path.isfile(src) else os.path.relpath(f, src)
        d = dst if os.path.isfile(src) else os.path.join(dst, rel)
        os.makedirs(os.path.dirname(d), exist_ok=True)
        shutil.copy2(f, d)
        a, b = sha(f), sha(d)
        assert a == b, f
        w.writerow([datetime.datetime.now().isoformat(timespec='seconds'), 'copy+verify', f, d, a, 'toolkit intake KC 2026-11-29 (original kept)'])
        print('ok', d, a[:8])
log.close()
