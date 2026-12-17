import sys, os, struct, zlib, re
path, out, pattern = sys.argv[1], sys.argv[2], sys.argv[3]
rx = re.compile(pattern, re.I)
list_only = '--list' in sys.argv
with open(path, 'rb') as f:
    magic, ver, typ, count, nameoff = struct.unpack('<4sI4sIQ', f.read(24))
    if typ != b'GNRL':
        raise SystemExit('GNRL only')
    if ver in (2, 3):
        f.read(8 if ver == 2 else 12)
    entries = []
    for i in range(count):
        nh, ext, dh, flags, off, psize, usize, align = struct.unpack('<I4sIIQIII', f.read(36))
        entries.append((off, psize, usize))
    f.seek(nameoff)
    names = []
    for i in range(count):
        l = struct.unpack('<H', f.read(2))[0]
        names.append(f.read(l).decode('latin-1').replace('/', '\\'))
    n = 0
    for name, (off, psize, usize) in zip(names, entries):
        if not rx.search(name):
            continue
        n += 1
        if list_only:
            print(name, usize)
            continue
        f.seek(off)
        data = f.read(psize if psize else usize)
        if psize:
            data = zlib.decompress(data)
        dst = os.path.join(out, name)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        open(dst, 'wb').write(data)
    print(n, 'matched')
