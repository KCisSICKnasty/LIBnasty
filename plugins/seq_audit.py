import sys, os, struct, zipfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.environ.get('LIBNASTY_MERGENASTY_SRC') or os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'MERGEnasty', 'src')))
from release_audit import parse_plugin, sub_iter
from mergenasty.ba2.archive import read_archive

MAXBA2 = 900 * 1024 * 1024


def audit_zip(path, out):
    z = zipfile.ZipFile(path)
    seqs = {}
    skipped = []
    for i in z.infolist():
        n = i.filename.replace('\\', '/').lower()
        if n.endswith('.ba2') and 'textures' not in n:
            if i.file_size > MAXBA2:
                skipped.append(n)
                continue
            try:
                for x in read_archive(z.read(i)):
                    if x.name.lower().replace('\\', '/').startswith('seq/'):
                        seqs.setdefault(os.path.basename(x.name).lower(), []).append(x.data)
            except Exception as e:
                out.append('  BA2 read fail %s %s' % (n, e))
        elif n.endswith('.seq'):
            seqs.setdefault(os.path.basename(n), []).append(z.read(i))
    bad = 0
    for i in z.infolist():
        n = i.filename.replace('\\', '/')
        if not n.lower().endswith(('.esp', '.esm', '.esl')) or i.file_size > 400 * 1024 * 1024:
            continue
        try:
            info, recs = parse_plugin(z.read(i))
        except Exception as e:
            out.append('  parse fail %s %s' % (n, e))
            continue
        own = len(info['masters'])
        light = info['esl'] or info['esm'] or n.lower().endswith(('.esm', '.esl'))
        sge = []
        for sig, fid, fl, body in recs:
            if sig == 'QUST' and fid >> 24 == own:
                dn = next((v for s, v in sub_iter(body) if s == 'DNAM'), b'')
                if dn and struct.unpack_from('<H', dn)[0] & 1:
                    sge.append(fid)
        if not sge or not light:
            continue
        sname = os.path.splitext(os.path.basename(n))[0].lower() + '.seq'
        ids = set()
        for d in seqs.get(sname, []):
            ids |= set(struct.unpack('<%dI' % (len(d) // 4), d))
        missing = [f for f in sge if f not in ids]
        if missing:
            bad += 1
            out.append('  %s sge=%d %s missing %s' % ('NO SEQ' if sname not in seqs else 'PARTIAL', len(sge), n, ' '.join('%08X' % f for f in missing[:6])))
    if skipped:
        out.append('  skipped big BA2s: %s' % skipped)
    return bad


if __name__ == '__main__':
    root = sys.argv[1]
    report = sys.argv[2]
    lines = []
    total = 0
    for dp, dn, fn in os.walk(root):
        if '_staging' in dp or '_superseded' in dp:
            continue
        for f in sorted(fn):
            if not f.lower().endswith('.zip'):
                continue
            p = os.path.join(dp, f)
            out = []
            try:
                b = audit_zip(p, out)
            except Exception as e:
                out.append('  zip fail %s' % e)
                b = -1
            total += max(b, 0)
            lines.append('%s %s' % ('OK  ' if b == 0 else 'BAD ', os.path.relpath(p, root)))
            lines.extend(out)
            open(report, 'w', encoding='utf-8').write('\n'.join(lines) + '\n')
    lines.append('TOTAL problem plugins %d' % total)
    open(report, 'w', encoding='utf-8').write('\n'.join(lines) + '\n')
