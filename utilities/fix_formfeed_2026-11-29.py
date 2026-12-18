import os, sys
from pathlib import Path
_REPO_ROOT = str(Path(__file__).resolve().parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)
from config.libnasty_paths import get_path
_WORK = str(get_path("workspace_root", "."))
fixes = {
    os.path.join(_WORK, 'Working Notes', 'Resource Catalog', 'LINKS.md'): [(b'Sources\x0co4-isotope', b'Sources\\fo4-isotope')],
    os.path.join(_WORK, 'HANDOFF.md'): [(b'necessity\x08uild\\mmf-2026-11-21\x0cinal', b'necessity\\build\\mmf-2026-11-21\\final'), (b'mp3, \x0clutie8211', b'mp3, flutie8211')],
}
for p, rs in fixes.items():
    b = open(p, 'rb').read()
    for a, c in rs:
        print(p, b.count(a)); b = b.replace(a, c)
    open(p, 'wb').write(b)
    print('left ff', b.count(b'\x0c'), 'bs', b.count(b'\x08'))
