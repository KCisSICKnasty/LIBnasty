import sys, os, json, hashlib, zipfile, shutil
sys.path.insert(0, os.environ.get('LIBNASTY_MERGENASTY_SRC') or os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'MERGEnasty', 'src')))
from mergenasty.ba2.archive import Ba2File, write_archive_gnrl, patch_archive_version, read_archive, archive_type_and_version


def swap(zip_path, member, stage_root, repl_files):
    rel = member.replace('/', os.sep).replace('\\', os.sep)
    dst = os.path.join(stage_root, rel)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    z = zipfile.ZipFile(zip_path)
    name = next(i.filename for i in z.infolist() if i.filename.replace('\\', '/').lower() == member.replace('\\', '/').lower())
    old = z.read(name)
    z.close()
    repl = {k.lower(): open(v, 'rb').read() for k, v in repl_files.items()}
    entries, seen = [], set()
    for f in read_archive(old):
        k = f.name.replace('/', '\\').lower()
        if k in repl:
            seen.add(k)
        entries.append(Ba2File(f.name.replace('/', '\\'), repl.get(k, f.data)))
    assert seen == set(repl), (seen, set(repl))
    new = patch_archive_version(write_archive_gnrl(entries, compress=True), 8)
    a = {f.name.replace('/', '\\').lower(): f.data for f in read_archive(old)}
    b = {f.name.replace('/', '\\').lower(): f.data for f in read_archive(new)}
    assert set(a) == set(b)
    changed = sorted(k for k in b if a[k] != b[k])
    assert changed == sorted(repl), changed
    open(dst, 'wb').write(new)
    return dict(member=name.replace('\\', '/'), tv=archive_type_and_version(new)[:2], files=len(b), changed=changed, sha256=hashlib.sha256(new).hexdigest())


if __name__ == '__main__':
    zp, member, stage = sys.argv[1:4]
    pairs = dict(a.split('=', 1) for a in sys.argv[4:])
    print(json.dumps(swap(zp, member, stage, pairs)))
