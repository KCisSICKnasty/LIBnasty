import os, hashlib, sys, re
root = sys.argv[1]
def h(p):
    s = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 22), b''):
            s.update(b)
    return s.hexdigest().upper()
for d in sorted(os.listdir(root)):
    p = os.path.join(root, d)
    sf = os.path.join(p, 'SHA256.txt')
    if not os.path.isdir(p) or not os.path.exists(sf):
        continue
    for line in open(sf, encoding='utf-8', errors='replace'):
        m = re.match(r'\s*([0-9A-Fa-f]{64})\s+\*?\s*(.+?\.(?:zip|7z))\b', line)
        if not m:
            continue
        want, name = m.group(1).upper(), m.group(2).strip()
        z = os.path.join(p, name)
        if not os.path.exists(z):
            print('MISSING ', d, name)
            continue
        got = h(z)
        print('OK      ' if got == want else 'MISMATCH', d, name, got[:8], 'want', want[:8])
