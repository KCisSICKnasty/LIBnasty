import os, sys
from pathlib import Path
PKG = Path(os.environ.get('LIBNASTY_PYNIFLY', r'F:\Claude\Sources\Tools\PyNifly-V30.1.0\package\io_scene_nifly'))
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
