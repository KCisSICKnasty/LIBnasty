import sys, os, shutil, zipfile, hashlib, subprocess, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fix_zip_seq as F
import ba2_seq_patch as P

SZ = os.environ.get('LIBNASTY_7ZIP') or shutil.which('7z.exe') or next((p for p in [os.path.join(os.environ.get(k, ''), '7-Zip', '7z.exe') for k in ('ProgramFiles', 'ProgramFiles(x86)') if os.environ.get(k)] if os.path.isfile(p)), '')
if not SZ:
    sys.exit('Set LIBNASTY_7ZIP or install 7-Zip on PATH')


def entries(z):
    out = {}
    for i in z.infolist():
        if i.is_dir():
            continue
        out[i.filename.replace('\\', '/')] = (i.CRC, i.file_size, i.compress_type)
    return out


def main(old, new):
    zo, zn = zipfile.ZipFile(old), zipfile.ZipFile(new)
    eo, en = entries(zo), entries(zn)
    changed = [k for k in eo if k in en and eo[k][:2] != en[k][:2]]
    missing = [k for k in eo if k not in en]
    added = [k for k in en if k not in eo]
    bad = [k for k in changed if not k.lower().endswith('.ba2')]
    comp = [k for k in changed if en[k][2] != 0]
    nonseq = []
    for k in changed:
        a = P.read_files(zo.read(k))
        b = P.read_files(zn.read(k))
        for n in set(a) | set(b):
            if a.get(n) != b.get(n) and not n.startswith('seq/'):
                nonseq.append((k, n))
    t = subprocess.run([SZ, 't', new], capture_output=True, text=True)
    plan = F.plan_zip(new, [])
    res = {'changed': changed, 'missing': missing, 'added': added, 'non_ba2_changed': bad, 'ba2_not_stored': comp,
           'non_seq_ba2_changes': nonseq, '7z_test': 'Everything is Ok' in t.stdout,
           'sha256': hashlib.sha256(open(new, 'rb').read()).hexdigest(), 'size': os.path.getsize(new)}
    print(json.dumps(res, indent=1))
    return res


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
