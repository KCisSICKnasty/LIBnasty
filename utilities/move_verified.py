import os, sys, shutil, hashlib, csv, datetime

src, dst, note = sys.argv[1], sys.argv[2], sys.argv[3]


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 22), b''):
            h.update(b)
    return h.hexdigest().upper()


assert os.path.isdir(src) and not os.path.exists(dst)
rows = []
for dp, _, fn in os.walk(src):
    for f in fn:
        s = os.path.join(dp, f)
        d = os.path.join(dst, os.path.relpath(s, src))
        os.makedirs(os.path.dirname(d), exist_ok=True)
        shutil.copy2(s, d)
        h = sha(s)
        assert sha(d) == h, s
        rows.append((s, d, h))
now = datetime.datetime.now().isoformat(timespec='seconds')
with open(r'D:\Claude\_cleanup-log.csv', 'a', newline='', encoding='utf-8') as f:
    w = csv.writer(f)
    for s, d, h in rows:
        w.writerow([now, 'move', s, d, h, note])
shutil.rmtree(src)
print(len(rows), 'files moved')
