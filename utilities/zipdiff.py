import sys, zipfile

a, b = zipfile.ZipFile(sys.argv[1]), zipfile.ZipFile(sys.argv[2])


def idx(z):
    return {i.filename.replace("\\", "/").lower(): i for i in z.infolist() if not i.is_dir()}


A, B = idx(a), idx(b)
for n in sorted(set(A) | set(B)):
    x, y = A.get(n), B.get(n)
    if x and not y:
        print("ONLY OLD  %10d  %s" % (x.file_size, n))
    elif y and not x:
        print("NEW       %10d  %s" % (y.file_size, n))
    elif x.CRC != y.CRC or x.file_size != y.file_size:
        print("CHANGED   %10d -> %10d  %s" % (x.file_size, y.file_size, n))
print("old %d files, new %d files" % (len(A), len(B)))
