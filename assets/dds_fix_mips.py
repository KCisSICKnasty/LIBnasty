import sys, os, struct, subprocess, glob, shutil
TC = os.environ.get('LIBNASTY_TEXCONV') or shutil.which('texconv.exe') or r'F:\Claude\Sources\Tools\D root intake 2026-10-23\Amazing Packer\tools\texconv.exe'
DX = {87: 'RAW', 88: 'RAW', 91: 'RAW', 28: 'RAW', 29: 'RAW', 98: 'BC7_UNORM', 99: 'BC7_UNORM_SRGB', 71: 'BC1_UNORM', 72: 'BC1_UNORM_SRGB', 74: 'BC2_UNORM', 77: 'BC3_UNORM', 78: 'BC3_UNORM_SRGB', 80: 'BC4_UNORM', 83: 'BC5_UNORM', 84: 'BC5_SNORM', 95: 'BC6H_UF16'}
FOURCC = {b'DXT1': 'BC1_UNORM', b'DXT3': 'BC2_UNORM', b'DXT5': 'BC3_UNORM', b'ATI2': 'BC5_UNORM', b'BC5U': 'BC5_UNORM', b'ATI1': 'BC4_UNORM'}
def info(p):
    d = open(p, 'rb').read(148)
    h, w = struct.unpack_from('<II', d, 12)
    mips = struct.unpack_from('<I', d, 28)[0]
    four = d[84:88]
    if four == b'DX10':
        f = DX.get(struct.unpack_from('<I', d, 128)[0])
    elif four in FOURCC:
        f = FOURCC[four]
    else:
        f = 'RAW'
    return w, h, max(mips, 1), f
root = sys.argv[1]
COMPRESS = '--compress-raw' in sys.argv
tmp = os.path.join(root, '_mipfix_tmp')
os.makedirs(tmp, exist_ok=True)
done = []
for p in sorted(set(glob.glob(os.path.join(root, '**', '*.[dD][dD][sS]'), recursive=True))):
    if '_mipfix_tmp' in p or p in [x[0] for x in done]:
        continue
    w, h, mips, f = info(p)
    if mips > 1 and (f != 'RAW' or not COMPRESS):
        continue
    if f == 'RAW' and w <= 64:
        continue
    if f == 'RAW':
        f = 'BC7_UNORM_SRGB' if struct.unpack_from('<I', open(p, 'rb').read(132), 128)[0] in (29, 91) and open(p, 'rb').read(88)[84:88] == b'DX10' else 'BC7_UNORM'
    if f is None:
        print('SKIP unknown', p); continue
    for x in os.listdir(tmp):
        os.remove(os.path.join(tmp, x))
    r = subprocess.run([TC, '-nologo', '-y', '-m', '0', '-f', f, '-o', tmp, p], capture_output=True, text=True)
    outs = os.listdir(tmp)
    if r.returncode != 0 or len(outs) != 1:
        print('FAIL', p, r.stdout[-300:], r.stderr[-300:]); continue
    shutil.move(os.path.join(tmp, outs[0]), p)
    nw, nh, nm, nf = info(p)
    done.append((p, f, nm))
    print('%-16s %dx%d mips %d  %s' % (f, nw, nh, nm, os.path.relpath(p, root)))
os.rmdir(tmp)
print(len(done), 'fixed')
