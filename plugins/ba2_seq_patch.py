import sys, os, struct, zlib
sys.path.insert(0, os.environ.get('LIBNASTY_MERGENASTY_SRC') or os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'MERGEnasty', 'src')))
from mergenasty.ba2.writer import bs_hash, _split_name, _ext4

TAIL = 0xBAADF00D


def read_raw(data):
    magic, ver, typ, n, nameoff = struct.unpack_from('<4sI4sIQ', data, 0)
    if magic != b'BTDX' or typ != b'GNRL':
        raise ValueError('not a GNRL BA2')
    hdr = 24 + (8 if ver == 2 else 12 if ver == 3 else 0)
    ents = []
    p = hdr
    for i in range(n):
        e = list(struct.unpack_from('<I4sIIQIII', data, p))
        p += 36
        ents.append(e)
    names = []
    q = nameoff
    for i in range(n):
        l = struct.unpack_from('<H', data, q)[0]
        names.append(data[q + 2:q + 2 + l])
        q += 2 + l
    blobs = []
    for e in ents:
        off, packed, unpacked = e[4], e[5], e[6]
        blobs.append(data[off:off + (packed if packed else unpacked)])
    return ver, data[:hdr], ents, names, blobs


def patch(data, replace):
    ver, head, ents, names, blobs = read_raw(data)
    backslash = any(b'\\' in nm for nm in names)
    lower = {nm.decode('cp1252').replace('\\', '/').lower(): i for i, nm in enumerate(names)}
    done = set()
    for key, raw in replace.items():
        k = key.replace('\\', '/').lower()
        if k in lower:
            i = lower[k]
            ents[i][5] = 0
            ents[i][6] = len(raw)
            blobs[i] = raw
        else:
            d, stem, ext = _split_name(key)
            nm = key.replace('/', '\\') if backslash else key.replace('\\', '/')
            ents.append([bs_hash(stem), _ext4(ext), bs_hash(d), 0x00100100, 0, 0, len(raw), TAIL])
            names.append(nm.encode('cp1252'))
            blobs.append(raw)
        done.add(k)
    n = len(ents)
    hdr = len(head)
    off = hdr + 36 * n
    body = bytearray()
    out_ents = bytearray()
    for e, b in zip(ents, blobs):
        e[4] = off
        out_ents += struct.pack('<I4sIIQIII', *e)
        body += b
        off += len(b)
    nt = bytearray()
    for nm in names:
        nt += struct.pack('<H', len(nm)) + nm
    h = bytearray(head)
    struct.pack_into('<I', h, 12, n)
    struct.pack_into('<Q', h, 16, off)
    return bytes(h) + bytes(out_ents) + bytes(body) + bytes(nt)


def read_files(data):
    ver, head, ents, names, blobs = read_raw(data)
    out = {}
    for e, nm, b in zip(ents, names, blobs):
        out[nm.decode('cp1252').replace('\\', '/').lower()] = zlib.decompress(b) if e[5] else b
    return out


if __name__ == '__main__':
    src, dst = sys.argv[1], sys.argv[2]
    rep = {}
    for a in sys.argv[3:]:
        name, path = a.split('=', 1)
        rep[name] = open(path, 'rb').read()
    data = open(src, 'rb').read()
    new = patch(data, rep)
    before = read_files(data)
    after = read_files(new)
    for k, v in rep.items():
        before[k.replace('\\', '/').lower()] = v
    assert before == after
    open(dst, 'wb').write(new)
    print('ok', len(after))
