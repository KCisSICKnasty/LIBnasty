import sys, os, subprocess, shutil, hashlib, zipfile, csv, datetime

SZ = r'C:\Program Files\7-Zip\7z.exe'

def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 22), b''):
            h.update(b)
    return h.hexdigest().upper()

def run(args, cwd=None):
    r = subprocess.run(args, cwd=cwd, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr

def replace(zip_path, stage_root, members, backup_dir, out_tmp):
    old = sha(zip_path)
    os.makedirs(backup_dir, exist_ok=True)
    bk = os.path.join(backup_dir, os.path.basename(zip_path))
    shutil.copy2(zip_path, bk)
    assert sha(bk) == old
    shutil.copy2(zip_path, out_tmp)
    names = {i.filename.replace('\\', '/'): i.filename for i in zipfile.ZipFile(zip_path).infolist()}
    for m in members:
        if m in names:
            run([SZ, 'd', out_tmp, names[m]])
    for m in members:
        rel = m.replace('/', '\\')
        flags = ['-mx=0'] if m.lower().endswith(('.ba2', '.dds')) else ['-mx=9', '-mm=Deflate', '-mfb=258', '-mpass=15']
        run([SZ, 'a', '-tzip'] + flags + [out_tmp, rel], cwd=stage_root)
    run([SZ, 't', out_tmp])
    zo, zn = zipfile.ZipFile(zip_path), zipfile.ZipFile(out_tmp)
    a = {i.filename.replace('\\', '/'): i.CRC for i in zo.infolist() if not i.is_dir()}
    b = {i.filename.replace('\\', '/'): i.CRC for i in zn.infolist() if not i.is_dir()}
    zo.close(); zn.close()
    diff = sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))
    assert diff == sorted(members), diff
    shutil.move(out_tmp, zip_path)
    new = sha(zip_path)
    with open(r'D:\Claude\_cleanup-log.csv', 'a', newline='', encoding='utf-8') as f:
        csv.writer(f).writerow([datetime.datetime.now().isoformat(timespec='seconds'), 'copy+verify', zip_path, bk, old, 'superseded by %s' % new[:8]])
    return old, new

if __name__ == '__main__':
    zp, stage, bkdir, tmp = sys.argv[1:5]
    members = sys.argv[5:]
    o, n = replace(zp, stage, members, bkdir, tmp)
    print(o[:8], '->', n, os.path.getsize(zp))
