import sys, struct, zlib
def read_png(path):
    d = open(path, 'rb').read()
    assert d[:8] == b'\x89PNG\r\n\x1a\n'
    p = 8
    idat = b''
    while p < len(d):
        l, t = struct.unpack('>I4s', d[p:p+8])
        c = d[p+8:p+8+l]
        p += 12 + l
        if t == b'IHDR':
            w, h, bd, ct, _, _, il = struct.unpack('>IIBBBBB', c)
        elif t == b'IDAT':
            idat += c
    assert bd == 8 and il == 0 and ct in (2, 6)
    bpp = 4 if ct == 6 else 3
    raw = zlib.decompress(idat)
    stride = w * bpp
    out = bytearray(h * stride)
    prev = bytearray(stride)
    q = 0
    for y in range(h):
        f = raw[q]; q += 1
        line = bytearray(raw[q:q+stride]); q += stride
        if f == 1:
            for i in range(bpp, stride): line[i] = (line[i] + line[i-bpp]) & 255
        elif f == 2:
            for i in range(stride): line[i] = (line[i] + prev[i]) & 255
        elif f == 3:
            for i in range(stride): line[i] = (line[i] + ((line[i-bpp] if i >= bpp else 0) + prev[i]) // 2) & 255
        elif f == 4:
            for i in range(stride):
                a = line[i-bpp] if i >= bpp else 0; b = prev[i]; c = prev[i-bpp] if i >= bpp else 0
                pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
                line[i] = (line[i] + (a if pa <= pb and pa <= pc else (b if pb <= pc else c))) & 255
        out[y*stride:(y+1)*stride] = line
        prev = line
    return w, h, bpp, out
class Bits:
    def __init__(s): s.v = 0; s.n = 0; s.b = bytearray()
    def put(s, val, n):
        for i in range(n - 1, -1, -1):
            s.v = (s.v << 1) | ((val >> i) & 1); s.n += 1
            if s.n == 8: s.b.append(s.v); s.v = 0; s.n = 0
    def flush(s):
        if s.n: s.b.append(s.v << (8 - s.n)); s.v = 0; s.n = 0
        return bytes(s.b)
def sbits(vals):
    m = max(abs(v) for v in vals) if vals else 0
    n = 1
    while not (-(1 << (n - 1)) <= min(vals) and max(vals) < (1 << (n - 1))): n += 1
    return n
def fbits_val(f): return int(round(f * 65536))
def matrix(sx=1.0, sy=1.0, tx=0, ty=0):
    b = Bits()
    if sx != 1.0 or sy != 1.0:
        a, c = fbits_val(sx), fbits_val(sy)
        n = sbits([a, c]); b.put(1, 1); b.put(n, 5); b.put(a & ((1 << n) - 1), n); b.put(c & ((1 << n) - 1), n)
    else:
        b.put(0, 1)
    b.put(0, 1)
    n = sbits([tx, ty]) if (tx or ty) else 0
    b.put(n, 5)
    if n: b.put(tx & ((1 << n) - 1), n); b.put(ty & ((1 << n) - 1), n)
    return b.flush()
def rect(x0, x1, y0, y1):
    b = Bits(); n = sbits([x0, x1, y0, y1]); b.put(n, 5)
    for v in (x0, x1, y0, y1): b.put(v & ((1 << n) - 1), n)
    return b.flush()
def tag(code, data):
    if len(data) < 63: return struct.pack('<H', (code << 6) | len(data)) + data
    return struct.pack('<HI', (code << 6) | 63, len(data)) + data
def build(png, out, origin, units, stage=(550, 400), rate=24.0, anchor=None, frames_per=3):
    w, h, bpp, px = read_png(png)
    argb = bytearray(w * h * 4)
    for i in range(w * h):
        if bpp == 4:
            r, g, bl, a = px[i*4:i*4+4]
        else:
            r, g, bl = px[i*3:i*3+3]; a = 255
        argb[i*4:i*4+4] = bytes((a, r * a // 255, g * a // 255, bl * a // 255))
    body = b''
    body += tag(69, struct.pack('<I', 0x08))
    body += tag(9, bytes((0x33, 0x33, 0x33)))
    body += tag(36, struct.pack('<HBHH', 1, 5, w, h) + zlib.compress(bytes(argb), 9))
    W, H = w * 20, h * 20
    shp = struct.pack('<H', 2) + rect(0, W, 0, H)
    shp += bytes((1, 0x41)) + struct.pack('<H', 1) + matrix(20.0, 20.0)
    shp += bytes((0,))
    b = Bits(); b.put(1, 4); b.put(0, 4)
    b.put(0, 1); b.put(0, 1); b.put(0, 1); b.put(0, 1); b.put(1, 1); b.put(1, 1)
    n = sbits([0, 0]) ; b.put(1, 5); b.put(0, 1); b.put(0, 1)
    b.put(1, 1)
    def line(dx, dy):
        nb = max(sbits([dx, dy]), 2)
        b.put(1, 1); b.put(1, 1); b.put(nb - 2, 4)
        if dx == 0: b.put(0, 1); b.put(1, 1); b.put(dy & ((1 << nb) - 1), nb)
        elif dy == 0: b.put(0, 1); b.put(0, 1); b.put(dx & ((1 << nb) - 1), nb)
        else: b.put(1, 1); b.put(dx & ((1 << nb) - 1), nb); b.put(dy & ((1 << nb) - 1), nb)
    line(W, 0); line(0, H); line(-W, 0); line(0, -H)
    b.put(0, 6)
    shp += b.flush()
    body += tag(2, shp)
    scale = units / float(w)
    ox, oy = origin
    ax, ay = anchor if anchor else (ox + units / 2, oy + units)
    bob = [(1.0, 1.0), (1.003, 0.99), (1.006, 0.98), (1.008, 0.975), (1.006, 0.98), (1.003, 0.99)]
    first = True
    for bx, by in bob:
        sx, sy = scale * bx, scale * by
        tx = ax + (ox - ax) * bx
        ty = ay + (oy - ay) * by
        m = matrix(sx, sy, int(round(tx * 20)), int(round(ty * 20)))
        if first:
            body += tag(26, bytes((0x06,)) + struct.pack('<HH', 1, 2) + m); first = False
        else:
            body += tag(26, bytes((0x05,)) + struct.pack('<H', 1) + m)
        for k in range(frames_per): body += tag(1, b'')
    body += tag(0, b'')
    hdr = rect(0, stage[0] * 20, 0, stage[1] * 20) + struct.pack('<HH', int(rate * 256), len(bob) * frames_per)
    full = hdr + body
    data = b'CWS' + bytes((17,)) + struct.pack('<I', 8 + len(full)) + zlib.compress(full, 9)
    open(out, 'wb').write(data)
    print(out, len(data), w, h)
if __name__ == '__main__':
    png, out, ox, oy, units = sys.argv[1], sys.argv[2], float(sys.argv[3]), float(sys.argv[4]), float(sys.argv[5])
    rate = float(sys.argv[6]) if len(sys.argv) > 6 else 24.0
    build(png, out, (ox, oy), units, rate=rate, anchor=(285.0, 312.0))
