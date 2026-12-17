import struct, zlib

def subs(body):
    out = []; p = 0; big = None
    while p + 6 <= len(body):
        s = body[p:p + 4].decode('latin1'); l = struct.unpack_from('<H', body, p + 4)[0]
        if s == 'XXXX':
            big = struct.unpack_from('<I', body, p + 6)[0]; p += 6 + l; continue
        if big is not None:
            l = big; big = None
        out.append([s, body[p + 6:p + 6 + l]]); p += 6 + l
    return out

def pack_subs(lst):
    out = b''
    for s, v in lst:
        if len(v) > 0xFFFF:
            out += b'XXXX' + struct.pack('<HI', 4, len(v)) + s.encode('latin1') + struct.pack('<H', 0) + v
        else:
            out += s.encode('latin1') + struct.pack('<H', len(v)) + v
    return out

def rewrite(data, edits):
    hsize = struct.unpack_from('<I', data, 4)[0]
    head = data[:24 + hsize]
    done = set()
    def walk(pos, end):
        out = b''
        while pos + 24 <= end:
            sig = data[pos:pos + 4]; size = struct.unpack_from('<I', data, pos + 4)[0]
            if sig == b'GRUP':
                inner = walk(pos + 24, pos + size)
                hdr = bytearray(data[pos:pos + 24]); struct.pack_into('<I', hdr, 4, 24 + len(inner))
                out += bytes(hdr) + inner; pos += size; continue
            flags, fid = struct.unpack_from('<II', data, pos + 8)
            raw = data[pos + 24:pos + 24 + size]
            if fid in edits:
                comp = bool(flags & 0x40000)
                body = zlib.decompress(raw[4:]) if comp else raw
                lst = subs(body)
                lst = edits[fid](lst)
                nb = pack_subs(lst)
                if comp:
                    nb = struct.pack('<I', len(nb)) + zlib.compress(nb, 9)
                hdr = bytearray(data[pos:pos + 24]); struct.pack_into('<I', hdr, 4, len(nb))
                out += bytes(hdr) + nb; done.add(fid)
            else:
                out += data[pos:pos + 24 + size]
            pos += 24 + size
        return out
    body = walk(24 + hsize, len(data))
    missing = set(edits) - done
    assert not missing, 'not found: %s' % ['%08X' % m for m in missing]
    return head + body
