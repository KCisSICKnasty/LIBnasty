import sys, os, zipfile, shutil, subprocess, hashlib, json, tempfile

SEVEN = os.environ.get('LIBNASTY_7ZIP') or shutil.which('7z.exe') or next((p for p in [os.path.join(os.environ.get(k, ''), '7-Zip', '7z.exe') for k in ('ProgramFiles', 'ProgramFiles(x86)') if os.environ.get(k)] if os.path.isfile(p)), '')
if not SEVEN:
    sys.exit('Set LIBNASTY_7ZIP or install 7-Zip on PATH')


def sha(p):
    return hashlib.sha256(open(p, 'rb').read()).hexdigest().upper()


def main(zip_path, swaps_json, backup_dir):
    swaps = json.load(open(swaps_json, encoding='utf-8'))
    old_hash = sha(zip_path)
    os.makedirs(backup_dir, exist_ok=True)
    bak = os.path.join(backup_dir, os.path.splitext(os.path.basename(zip_path))[0] + ' ' + old_hash[:8] + '.zip')
    shutil.copy2(zip_path, bak)
    assert sha(bak) == old_hash
    stage = tempfile.mkdtemp(prefix='rezip_', dir=os.path.dirname(swaps_json))
    zf = zipfile.ZipFile(zip_path)
    names = [n for n in zf.namelist() if not n.endswith('/')]
    zf.extractall(stage)
    zf.close()
    lower = {n.lower(): n for n in names}
    for rel, src in swaps.items():
        key = rel.replace('\\', '/').lower()
        assert key in lower, rel
        shutil.copy2(src, os.path.join(stage, *lower[key].split('/')))
    tmp = zip_path + '.new'
    if os.path.exists(tmp):
        os.remove(tmp)
    stored = [n for n in names if n.lower().endswith(('.ba2', '.dds'))]
    packed = [n for n in names if n not in stored]
    lst = os.path.join(stage, '..', 'rezip_list.txt')
    for group, args in ((packed, ['-mx=9', '-mm=Deflate', '-mfb=258', '-mpass=15']), (stored, ['-mx=0'])):
        if not group:
            continue
        open(lst, 'w', encoding='utf-8').write('\n'.join(group))
        subprocess.run([SEVEN, 'a', '-tzip', *args, '-scsUTF-8', tmp, '@' + os.path.abspath(lst)], cwd=stage, check=True, capture_output=True)
    os.remove(lst)
    z = zipfile.ZipFile(tmp)
    got = sorted(n for n in z.namelist() if not n.endswith('/'))
    assert sorted(names) == got, set(names) ^ set(got)
    for n in got:
        assert z.read(n) == open(os.path.join(stage, *n.split('/')), 'rb').read(), n
        info = z.getinfo(n)
        assert info.compress_type in (0, 8), n
        if n.lower().endswith(('.ba2', '.dds')):
            assert info.compress_type == 0, n
    z.close()
    shutil.rmtree(stage)
    os.replace(tmp, zip_path)
    new_hash = sha(zip_path)
    print('backup', bak)
    print('old', old_hash[:8], 'new', new_hash[:8], len(names), 'files', len(swaps), 'swapped')
    return new_hash


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2], sys.argv[3])
