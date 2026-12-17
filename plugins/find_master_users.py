import os, sys, struct, glob
names = {os.path.basename(p).lower() for p in glob.glob("D:/Claude/_scratch_jaymach/*/*.es[pml]")}
roots = ["D:/SICKnasty Suite/mods", "D:/Claude"]
skip = ("previs81", "_scratch_jaymach", "_lightbox", "backup", "_xedit_data", "_scratch", "hub114", "zip")
hits = {}
for root in roots:
    for r, ds, fs in os.walk(root):
        ds[:] = [d for d in ds if not any(s in d for s in skip) and not os.path.isjunction(os.path.join(r, d)) and not os.path.islink(os.path.join(r, d))]
        for f in fs:
            if f.lower()[-4:] not in (".esp", ".esm", ".esl"):
                continue
            p = os.path.join(r, f)
            try:
                with open(p, "rb") as fh:
                    h = fh.read(24)
                    if h[:4] != b"TES4":
                        continue
                    size = struct.unpack_from("<I", h, 4)[0]
                    d = fh.read(size)
            except OSError:
                continue
            i = 0
            while i + 6 <= len(d):
                code = d[i:i+4]; ln = struct.unpack_from("<H", d, i+4)[0]
                if code == b"MAST":
                    m = d[i+6:i+6+ln].rstrip(b"\0").decode("cp1252").lower()
                    if m in names:
                        hits.setdefault(m, []).append(p)
                i += 6 + ln
for m in sorted(names):
    print(m, "->", len(hits.get(m, [])))
    for p in hits.get(m, []):
        print("     ", p)
