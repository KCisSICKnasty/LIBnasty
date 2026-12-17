import sys, os, struct, glob
FMT = {28: 'RGBA8', 29: 'RGBA8_SRGB', 87: 'BGRA8', 71: 'BC1', 72: 'BC1_SRGB', 77: 'BC3', 83: 'BC5', 98: 'BC7', 99: 'BC7_SRGB', 80: 'BC4'}
for p in sorted(glob.glob(os.path.join(sys.argv[1], '**', '*.dds'), recursive=True)):
    d = open(p, 'rb').read(148)
    h, w = struct.unpack_from('<II', d, 12)
    mips = struct.unpack_from('<I', d, 28)[0]
    four = d[84:88]
    if four == b'DX10':
        f = FMT.get(struct.unpack_from('<I', d, 128)[0], str(struct.unpack_from('<I', d, 128)[0]))
    elif four == b'\0\0\0\0':
        f = 'RGB%d' % struct.unpack_from('<I', d, 88)[0]
    else:
        f = four.decode('latin-1')
    print('%-10s %4dx%-4d mips %2d %9d %s' % (f, w, h, mips, os.path.getsize(p), os.path.basename(p)))
