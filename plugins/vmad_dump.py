import os, sys, struct
sys.path.insert(0, os.environ.get("LIBNASTY_MERGENASTY_SRC") or os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "MERGEnasty", "src")))
from mergenasty.esp.binary import load_plugin

p = load_plugin(open(sys.argv[1], "rb").read(), "x")
want = {int(x, 16) & 0xFFFFFF for x in sys.argv[2:]}
masters = p.masters + [sys.argv[1].split("\\")[-1]]


def ws(d, o):
    n = struct.unpack_from("<H", d, o)[0]
    return d[o + 2:o + 2 + n].decode("latin-1"), o + 2 + n


def val(d, o, t):
    if t == 1:
        fid = struct.unpack_from("<I", d, o + 4)[0]
        return "%s:%06X" % (masters[fid >> 24] if (fid >> 24) < len(masters) else "?", fid & 0xFFFFFF), o + 8
    if t == 2:
        return ws(d, o)
    if t == 3:
        return struct.unpack_from("<i", d, o)[0], o + 4
    if t == 4:
        return round(struct.unpack_from("<f", d, o)[0], 3), o + 4
    if t == 5:
        return bool(d[o]), o + 1
    if t in (11, 12, 13, 14, 15):
        n = struct.unpack_from("<I", d, o)[0]
        o += 4
        out = []
        for i in range(n):
            v, o = val(d, o, t - 10)
            out.append(v)
        return out, o
    if t == 6:
        return "<var>", o
    raise ValueError("type %d" % t)


for r in p.iter_records():
    if (r.form_id & 0xFFFFFF) not in want:
        continue
    d = r.find(b"VMAD")
    print("== %08X %s" % (r.form_id, (r.find(b"EDID") or b"").rstrip(b"\0").decode()))
    if not d:
        print("  no VMAD")
        continue
    ver, fmt, n = struct.unpack_from("<hhH", d, 0)
    o = 6
    for i in range(n):
        name, o = ws(d, o)
        flags = d[o]
        o += 1
        pc = struct.unpack_from("<H", d, o)[0]
        o += 2
        print("  script", name, "props", pc)
        for j in range(pc):
            pn, o = ws(d, o)
            t = d[o]
            o += 2
            try:
                v, o = val(d, o, t)
            except ValueError as e:
                print("    stop:", e)
                break
            s = str(v)
            print("    %-32s %s" % (pn, s[:300] + ("..." if len(s) > 300 else "")))
