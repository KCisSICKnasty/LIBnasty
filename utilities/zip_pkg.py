import sys, os, shutil, subprocess
SZ = os.environ.get('LIBNASTY_7ZIP') or shutil.which('7z.exe') or next((p for p in [os.path.join(os.environ.get(k, ''), '7-Zip', '7z.exe') for k in ('ProgramFiles', 'ProgramFiles(x86)') if os.environ.get(k)] if os.path.isfile(p)), '')
if not SZ:
    sys.exit('Set LIBNASTY_7ZIP or install 7-Zip on PATH')
pkg, out = sys.argv[1], sys.argv[2]
if os.path.exists(out):
    os.remove(out)
def run(args):
    r = subprocess.run(args, cwd=pkg, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
run([SZ, 'a', '-tzip', '-mx=9', '-mm=Deflate', '-mfb=258', '-mpass=15', '-r', out, '*', '-x!*.ba2', '-x!*.dds', '-xr!*.ba2', '-xr!*.dds'])
stored = [os.path.relpath(os.path.join(dp, f), pkg) for dp, dn, fn in os.walk(pkg) for f in fn if f.lower().endswith(('.ba2', '.dds'))]
if stored:
    lst = out + '.list.txt'
    open(lst, 'w', encoding='utf-8').write('\n'.join(stored))
    run([SZ, 'a', '-tzip', '-mx=0', out, '@' + lst])
    os.remove(lst)
run([SZ, 't', out])
print('ok', out, os.path.getsize(out), 'stored', len(stored))
