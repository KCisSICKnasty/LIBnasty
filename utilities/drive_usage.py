import os, sys, ctypes

ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x4000)
ROOT = sys.argv[1] if len(sys.argv) > 1 else os.getcwd()
seen = set()
usage = {}


def is_link(p):
    try:
        st = os.stat(p, follow_symlinks=False)
        return os.path.islink(p) or bool(st.st_file_attributes & 0x400)
    except OSError:
        return True


for top in sorted(os.listdir(ROOT)):
    tp = os.path.join(ROOT, top)
    if not os.path.isdir(tp) or is_link(tp):
        try:
            usage[top] = os.path.getsize(tp) if os.path.isfile(tp) else 0
        except OSError:
            pass
        continue
    tot = 0
    for r, dirs, files in os.walk(tp):
        dirs[:] = [d for d in dirs if not is_link(os.path.join(r, d))]
        for f in files:
            try:
                st = os.stat(os.path.join(r, f), follow_symlinks=False)
            except OSError:
                continue
            k = (st.st_dev, st.st_ino)
            if k in seen:
                continue
            seen.add(k)
            tot += st.st_size
    usage[top] = tot
    print("%8.2f GB  %s" % (tot / 1e9, top), flush=True)
print("---")
for k, v in sorted(usage.items(), key=lambda x: -x[1])[:20]:
    print("%8.2f GB  %s" % (v / 1e9, k))
