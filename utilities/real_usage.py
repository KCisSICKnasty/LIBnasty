import os, sys, collections

ROOT = sys.argv[1] if len(sys.argv) > 1 else r"D:\Claude"
DEPTH = int(sys.argv[2]) if len(sys.argv) > 2 else 2
real = collections.Counter()
latest = {}


def is_link(p):
    try:
        st = os.stat(p, follow_symlinks=False)
        return os.path.islink(p) or bool(st.st_file_attributes & 0x400)
    except OSError:
        return True


for r, dirs, files in os.walk(ROOT):
    dirs[:] = [d for d in dirs if not is_link(os.path.join(r, d))]
    rel = os.path.relpath(r, ROOT)
    parts = [] if rel == "." else rel.split(os.sep)
    key = os.sep.join(parts[:DEPTH]) if parts else "(root files)"
    for f in files:
        p = os.path.join(r, f)
        try:
            st = os.stat(p, follow_symlinks=False)
        except OSError:
            continue
        if st.st_nlink == 1:
            real[key] += st.st_size
            latest[key] = max(latest.get(key, 0), st.st_mtime)
import datetime
for k, v in real.most_common(40):
    print("%7.2f GB  %s  %s" % (v / 1e9, datetime.date.fromtimestamp(latest[k]), k))
print("total unique %.2f GB" % (sum(real.values()) / 1e9))
