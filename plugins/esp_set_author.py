import sys, struct
p, author = sys.argv[1], sys.argv[2]
d = bytearray(open(p, 'rb').read())
hs = struct.unpack_from('<I', d, 4)[0]
head = d[24:24 + hs]
out = b''
q = 0
while q < len(head):
    s = bytes(head[q:q + 4]); l = struct.unpack_from('<H', head, q + 4)[0]
    v = bytes(head[q + 6:q + 6 + l])
    if s == b'CNAM':
        v = author.encode('cp1252') + b'\0'
    out += s + struct.pack('<H', len(v)) + v
    q += 6 + l
nd = d[:4] + struct.pack('<I', len(out)) + d[8:24] + out + d[24 + hs:]
open(p, 'wb').write(nd)
print(p, 'author ->', author)
