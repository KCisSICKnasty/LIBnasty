import sys, os, hashlib
sys.path.insert(0, r"D:\Claude\tools")
from replace_zip_members import replace, sha

zp, stage, mod, reason = sys.argv[1:5]
members = []
for dp, dn, fn in os.walk(stage):
    for f in fn:
        members.append(os.path.relpath(os.path.join(dp, f), stage).replace("\\", "/"))
old = sha(zp)
bk = r"F:\Claude\backup\%s\superseded 2026-12-01 %s (%s)" % (mod, reason, old[:8])
tmp = os.path.join(os.path.dirname(zp), "_rebuild.tmp.zip")
o, n = replace(zp, stage, sorted(members), bk, tmp)
sf = os.path.join(os.path.dirname(zp), "SHA256.txt")
if os.path.exists(sf):
    t = open(sf, encoding="utf-8").read()
    if o.lower() in t.lower():
        import re
        t = re.sub(o, n, t, flags=re.I)
    else:
        t = t.rstrip("\n") + "\n%s  %s\n" % (n, os.path.basename(zp))
    open(sf, "w", encoding="utf-8").write(t)
else:
    open(sf, "w", encoding="utf-8").write("%s  %s\n" % (n, os.path.basename(zp)))
print(mod, o[:8], "->", n, len(members), "members")
