fixes = {
    r'D:\Claude\Working Notes\Resource Catalog\LINKS.md': [(b'Sources\x0co4-isotope', b'Sources\\fo4-isotope')],
    r'D:\Claude\HANDOFF.md': [(b'necessity\x08uild\\mmf-2026-11-21\x0cinal', b'necessity\\build\\mmf-2026-11-21\\final'), (b'mp3, \x0clutie8211', b'mp3, flutie8211')],
}
for p, rs in fixes.items():
    b = open(p, 'rb').read()
    for a, c in rs:
        print(p, b.count(a)); b = b.replace(a, c)
    open(p, 'wb').write(b)
    print('left ff', b.count(b'\x0c'), 'bs', b.count(b'\x08'))
