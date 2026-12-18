import sys, os, json, hashlib, zipfile
sys.path.insert(0, os.environ.get('LIBNASTY_MERGENASTY_SRC') or os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'MERGEnasty', 'src')))
from mergenasty.ba2.archive import Ba2File, write_archive_gnrl, patch_archive_version, read_archive, archive_type_and_version


def add(zip_path, member, out_path, additions):
    z = zipfile.ZipFile(zip_path)
    name = next(i.filename for i in z.infolist() if i.filename.replace('\\', '/').lower() == member.replace('\\', '/').lower())
    old = z.read(name)
    z.close()
    entries = [Ba2File(f.name.replace('/', '\\'), f.data) for f in read_archive(old)]
    have = {e.name.lower() for e in entries}
    for arc, data in additions.items():
        assert arc.lower() not in have, arc
        entries.append(Ba2File(arc, data))
    new = patch_archive_version(write_archive_gnrl(entries, compress=True), 8)
    a = {f.name.replace('/', '\\').lower(): f.data for f in read_archive(old)}
    b = {f.name.replace('/', '\\').lower(): f.data for f in read_archive(new)}
    assert all(b[k] == v for k, v in a.items())
    assert sorted(set(b) - set(a)) == sorted(k.lower() for k in additions)
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    open(out_path, 'wb').write(new)
    return dict(member=name.replace('\\', '/'), tv=archive_type_and_version(new)[:2], files=len(b), added=sorted(additions), sha256=hashlib.sha256(new).hexdigest())


if __name__ == '__main__':
    zp, member, out = sys.argv[1:4]
    adds = {}
    for a in sys.argv[4:]:
        arc, src = a.split('=', 1)
        adds[arc] = bytes.fromhex(src[4:]) if src.startswith('hex:') else open(src, 'rb').read()
    print(json.dumps(add(zp, member, out, adds)))
