import sys, os, mmap, re
sys.path.insert(0, os.environ.get('LIBNASTY_MERGENASTY_SRC') or os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'MERGEnasty', 'src')))
from mergenasty.ba2.archive import _HEADER, _DX10_HEADER, _DX10_CHUNK, _read_name_table, _build_dds

def extract(ba2, wanted, out):
    want = {w.lower().replace('/', '\\') for w in wanted}
    got = []
    with open(ba2, 'rb') as f:
        mm = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
        magic, version, atype, count, noff = _HEADER.unpack_from(mm, 0)
        if atype != b'DX10': return got
        names = _read_name_table(mm, noff, count)
        off = 24
        for i in range(count):
            fields = _DX10_HEADER.unpack_from(mm, off); off += _DX10_HEADER.size
            (_h, ext, _d, _u0, cc, chs, hgt, wid, mips, fmt, u1) = fields
            chunks = []
            for _ in range(cc):
                chunks.append(_DX10_CHUNK.unpack_from(mm, off)); off += _DX10_CHUNK.size
            n = names[i]
            if n.lower() in want:
                body = _build_dds(hgt, wid, mips, fmt, chunks, mm, cubemap=bool(u1 & 1))
                dst = os.path.join(out, n.replace('\\', os.sep))
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                open(dst, 'wb').write(body); got.append(n)
        mm.close()
    return got

if __name__ == '__main__':
    out = sys.argv[1]; names = sys.argv[2].split('|'); ba2s = sys.argv[3:]
    for b in ba2s:
        for n in extract(b, names, out): print('extracted', n)
