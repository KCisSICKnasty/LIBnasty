import sys, struct
def top_groups(d):
    hs = struct.unpack_from('<I', d, 4)[0]
    pos = 24 + hs
    out = []
    while pos < len(d):
        assert d[pos:pos + 4] == b'GRUP'
        size = struct.unpack_from('<I', d, pos + 4)[0]
        label = d[pos + 8:pos + 12]
        out.append((label, pos, size))
        pos += size
    return out
def records_in(d, pos, size):
    p = pos + 24
    res = []
    while p < pos + size:
        sig = d[p:p + 4]
        s = struct.unpack_from('<I', d, p + 4)[0]
        if sig == b'GRUP':
            p += s
            continue
        fid = struct.unpack_from('<I', d, p + 12)[0]
        res.append((sig, fid, d[p:p + 24 + s]))
        p += 24 + s
    return res
base = open(sys.argv[1], 'rb').read()
donor = open(sys.argv[2], 'rb').read()
ids = {int(x, 16) for x in sys.argv[4:]}
new = {}
for label, pos, size in top_groups(donor):
    for sig, fid, raw in records_in(donor, pos, size):
        if fid in ids:
            new.setdefault(label, []).append(raw)
found = sum(len(v) for v in new.values())
assert found == len(ids), (found, len(ids))
out = bytearray(base[:24 + struct.unpack_from('<I', base, 4)[0]])
groups = top_groups(base)
labels = [g[0] for g in groups]
ORDER = 'GMST KYWD LCRT AACT TRNS CMPO TXST GLOB DMGT CLAS FACT HDPT EYES RACE SOUN ASPC MGEF LTEX ENCH SPEL ACTI TACT ARMO BOOK CONT DOOR INGR LIGH MISC STAT SCOL MSTT GRAS TREE FLOR FURN WEAP AMMO NPC_ PLYR LVLN KEYM ALCH IDLM NOTE PROJ HAZD BNDS TERM LVLI WTHR CLMT SPGD RFCT REGN NAVI CELL WRLD QUST IDLE PACK CSTY LSCR LVSP ANIO WATR EFSH EXPL DEBR IMGS IMAD FLST PERK BPTD ADDN AVIF CAMS CPTH VTYP MATT IPCT IPDS ARMA ECZN LCTN MESG DOBJ DFOB LGTM MUSC FSTP FSTS SMBN SMQN SMEN DLBR MUST DLVW EQUP RELA SCEN ASTP OTFT ARTO MATO MOVT SNDR SNCT SOPM COLL CLFM REVB PKIN RFGP AMDL LAYR COBJ OMOD MSWP ZOOM INNR KSSM AECH SCCO AORU SCSN STAG NOCM LENS GDRY OVIS'.split()
rank = lambda l: ORDER.index(l.decode()) if l.decode() in ORDER else 999
def mkgroup(label, recs):
    body = b''.join(recs)
    return bytes(b'GRUP' + struct.pack('<I', 24 + len(body)) + label + struct.pack('<I', 0) + b'\0' * 8) + body
pending = sorted([l for l in new if l not in labels], key=rank)
for label, pos, size in groups:
    while pending and rank(pending[0]) < rank(label):
        l = pending.pop(0); out += mkgroup(l, new.pop(l))
    chunk = bytearray(base[pos:pos + size])
    if label in new:
        chunk += b''.join(new.pop(label))
        struct.pack_into('<I', chunk, 4, len(chunk))
    out += chunk
for l in pending:
    out += mkgroup(l, new.pop(l))
p = 24
hs = struct.unpack_from('<I', out, 4)[0]
while p < 24 + hs:
    s = bytes(out[p:p + 4]); l = struct.unpack_from('<H', out, p + 4)[0]
    if s == b'HEDR':
        n = struct.unpack_from('<I', out, p + 10)[0]
        struct.pack_into('<I', out, p + 10, n + len(ids))
        nxt = struct.unpack_from('<I', out, p + 14)[0]
        struct.pack_into('<I', out, p + 14, max(nxt, max(i & 0xFFFFFF for i in ids) + 1))
    p += 6 + l
open(sys.argv[3], 'wb').write(out)
print('spliced', len(ids), 'new groups', list(new.keys()))
