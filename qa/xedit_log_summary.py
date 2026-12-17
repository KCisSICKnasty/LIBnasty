import re, collections, sys

p = r"D:\xEdit 4.1.5q\FO4Edit_log.txt"
with open(p, "rb") as f:
    t = f.read().decode("utf-8", "replace")
lines = t.splitlines()
start = max(i for i, l in enumerate(lines) if "starting session" in l)
cur = None
per = collections.OrderedDict()
kinds = collections.defaultdict(collections.Counter)
examples = collections.defaultdict(list)
for l in lines[start:]:
    m = re.match(r"\[\d\d:\d\d\] Checking for Errors in \[[^\]]+\] (.+)$", l)
    if m:
        cur = m.group(1)
        continue
    if cur is None or "Warning: Unused data" in l:
        continue
    m = re.match(r"\[\d\d:\d\d\]\s{4,}(.*)$", l)
    if not m:
        continue
    body = m.group(1)
    per[cur] = per.get(cur, 0) + 1
    k = re.sub(r"\[[0-9A-F]{8}\]|\[[A-Z_]{4}:[0-9A-F]{8}\]|\"[^\"]*\"|\d+(\.\d+)?", "#", body)
    k = k[k.find("->"):] if "->" in k else k
    kinds[cur][k[:150]] += 1
    if len(examples[cur]) < 3:
        examples[cur].append(body[:260])
out = []
for f, n in sorted(per.items(), key=lambda x: -x[1]):
    out.append("%5d  %s" % (n, f))
    for k, c in kinds[f].most_common(4):
        out.append("        %4d x %s" % (c, k))
    for e in examples[f][:2]:
        out.append("          e.g. " + e)
open(r"D:\Claude\kc-xedit-fixes-2026-12-01\full-check-2026-12-02.txt", "w", encoding="utf-8").write("\n".join(out))
print("\n".join(out[:160]))
