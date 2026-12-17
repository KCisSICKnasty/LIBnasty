import sys, struct, zlib

def walk(data, pos, end, out, stack):
    while pos + 24 <= end:
        sig = data[pos:pos + 4]; size = struct.unpack_from('<I', data, pos + 4)[0]
        if sig == b'GRUP':
            label = struct.unpack_from('<I', data, pos + 8)[0]; gt = struct.unpack_from('<i', data, pos + 12)[0]
            stack.append((gt, label))
            walk(data, pos + 24, pos + size, out, stack)
            stack.pop()
            pos += size
        else:
            flags = struct.unpack_from('<I', data, pos + 8)[0]; fid = struct.unpack_from('<I', data, pos + 12)[0]
            body = data[pos + 24:pos + 24 + size]
            if flags & 0x40000:
                try: body = zlib.decompress(body[4:])
                except Exception: pass
            out.append((sig.decode(), fid, list(stack), body))
            pos += 24 + size

def main():
    path = sys.argv[1]; target = int(sys.argv[2], 16)
    data = open(path, 'rb').read()
    hsize = struct.unpack_from('<I', data, 4)[0]
    recs = []
    walk(data, 24 + hsize, len(data), recs, [])
    tb = struct.pack('<I', target)
    children = [(s, f) for s, f, st, b in recs if any(gt in (6, 8, 9, 10) and lab == target for gt, lab in st)]
    print('children of %08X: %d' % (target, len(children)))
    for s, f in children[:30]: print('  ', s, '%08X' % f)
    refs = [(s, f) for s, f, st, b in recs if tb in b and f != target]
    print('records mentioning %08X: %d' % (target, len(refs)))
    for s, f in refs[:30]: print('  ', s, '%08X' % f)

main()
