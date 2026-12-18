import os, sys
from pathlib import Path
_pynifly_env = os.environ.get('LIBNASTY_PYNIFLY', '').strip()
if not _pynifly_env:
    sys.exit('Set LIBNASTY_PYNIFLY to the io_scene_nifly package directory')
PKG = Path(_pynifly_env)
sys.path.insert(0, str(PKG))
import pyn.pynifly as pn
pn.NifFile.Load(str(PKG / 'NiflyDLL.dll'))
n = pn.NifFile(sys.argv[1])
for s in n.shapes:
    p = s.parent
    print('%s -> %s' % (s.name, p.name if p else None))
for name, node in n.nodes.items():
    p = node.parent
    print('NODE %s -> %s' % (name, p.name if p else None))
