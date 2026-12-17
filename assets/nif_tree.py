import sys
from pyffi.formats.nif import NifFormat
data = NifFormat.Data()
with open(sys.argv[1], 'rb') as f:
    data.read(f)
def walk(b, d=0):
    name = b.name.decode('latin-1') if hasattr(b, 'name') and b.name else ''
    extra = ''
    if hasattr(b, 'translation'):
        t = b.translation
        extra = ' t=(%.2f,%.2f,%.2f)' % (t.x, t.y, t.z)
    print('  ' * d + '%s %s%s' % (b.__class__.__name__, name, extra))
    if hasattr(b, 'children'):
        for c in b.children:
            if c is not None:
                walk(c, d + 1)
for r in data.roots:
    walk(r)
