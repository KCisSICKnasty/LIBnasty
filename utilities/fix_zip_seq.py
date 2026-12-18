import sys, os, struct, zipfile, json, argparse, subprocess, shutil, hashlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from release_audit import parse_plugin, sub_iter
import ba2_seq_patch as P

SZ = os.environ.get('LIBNASTY_7ZIP') or shutil.which('7z.exe') or next((p for p in [os.path.join(os.environ.get(k, ''), '7-Zip', '7z.exe') for k in ('ProgramFiles', 'ProgramFiles(x86)') if os.environ.get(k)] if os.path.isfile(p)), '')
if not SZ:
    sys.exit('Set LIBNASTY_7ZIP or install 7-Zip on PATH')


def plugins_sge(z):
    res = []
    for i in z.infolist():
        n = i.filename.replace('\\', '/')
        if not n.lower().endswith(('.esp', '.esm', '.esl')):
            continue
        info, recs = parse_plugin(z.read(i))
        own = len(info['masters'])
        light = info['esl'] or info['esm'] or n.lower().endswith(('.esm', '.esl'))
        allrec = {}
        sge = []
        for sig, fid, fl, body in recs:
            allrec[fid] = sig
            if sig == 'QUST':
                dn = next((v for s, v in sub_iter(body) if s == 'DNAM'), b'')
                if dn and struct.unpack_from('<H', dn)[0] & 1:
                    sge.append(fid)
        if sge and light:
            res.append({'path': n, 'own': own, 'sge': sorted(sge), 'masters': info['masters'], 'records': allrec})
    return res


def seq_locations(z):
    loc = {}
    for i in z.infolist():
        n = i.filename.replace('\\', '/')
        nl = n.lower()
        if nl.endswith('.ba2') and 'textures' not in nl:
            try:
                files = P.read_files(z.read(i))
            except Exception:
                continue
            for k, v in files.items():
                if k.startswith('seq/'):
                    loc.setdefault(os.path.basename(k), {})[('ba2', n, k)] = v
        elif nl.endswith('.seq'):
            loc.setdefault(os.path.basename(nl), {})[('loose', n, None)] = z.read(i)
    return loc


def target_for(v, s, cur, ba2s, maps):
    hits = []
    for prefix, b in maps:
        if v['path'].lower().startswith(prefix.lower()):
            if b.lower().endswith('.ba2'):
                hits.append(('ba2', b, 'seq/' + s))
            else:
                hits.append(('loose', b.rstrip('/') + '/seq/' + s, None))
    if hits:
        return hits
    d = os.path.dirname(v['path']).lower()
    for t in cur:
        if t[0] == 'ba2' and os.path.dirname(t[1]).lower() == d:
            return [t]
        if t[0] == 'loose' and os.path.dirname(os.path.dirname(t[1])).lower() == d:
            return [t]
    if len(cur) == 1:
        return [next(iter(cur))]
    stem = os.path.splitext(s)[0]
    for b in ba2s:
        if os.path.dirname(b).lower() == d and os.path.basename(b).lower().startswith(stem):
            return [('ba2', b, 'seq/' + s)]
    return None


def plan_zip(path, maps):
    z = zipfile.ZipFile(path)
    pl = plugins_sge(z)
    loc = seq_locations(z)
    ba2s = [i.filename.replace('\\', '/') for i in z.infolist() if i.filename.lower().endswith('.ba2') and 'textures' not in i.filename.lower()]
    names = {}
    for p in pl:
        s = os.path.splitext(os.path.basename(p['path']))[0].lower() + '.seq'
        names.setdefault(s, []).append(p)
    plan = []
    for s, vs in sorted(names.items()):
        cur = loc.get(s, {})
        groups = {}
        unmapped = []
        for v in vs:
            t = target_for(v, s, cur, ba2s, maps)
            if t is None:
                unmapped.append(v['path'])
            else:
                for tt in t:
                    groups.setdefault(tt, []).append(v)
        for t, g in groups.items():
            union = sorted({f for v in g for f in v['sge']})
            risky = []
            for v in g:
                for f in union:
                    if f in v['sge']:
                        continue
                    sig = v['records'].get(f)
                    if sig == 'QUST':
                        risky.append('%s: %08X is a non-SGE QUST here' % (v['path'], f))
                    elif (f >> 24) < v['own'] and sig is None:
                        risky.append('%s: %08X points into master %s' % (v['path'], f, v['masters'][f >> 24]))
            data = b''.join(struct.pack('<I', f) for f in union)
            old = cur.get(t)
            plan.append({'seq': s, 'target': list(t), 'ok': old == data, 'ids': ['%08X' % f for f in union],
                         'old': ['%08X' % x for x in struct.unpack('<%dI' % (len(old) // 4), old)] if old else None,
                         'variants': [v['path'] for v in g], 'risky': risky})
        if unmapped:
            plan.append({'seq': s, 'target': None, 'ok': False, 'ids': [], 'old': None, 'variants': unmapped, 'risky': ['NO TARGET']})
    return plan


def apply(path, plan, out_zip, stage):
    z = zipfile.ZipFile(path)
    by_ba2 = {}
    loose = {}
    for p in plan:
        if p['ok']:
            continue
        if p['risky']:
            raise SystemExit('refusing %s -> %s: %s' % (p['seq'], p['target'], p['risky']))
        data = b''.join(struct.pack('<I', int(x, 16)) for x in p['ids'])
        kind, where, key = p['target']
        if kind == 'ba2':
            by_ba2.setdefault(where, {})[key] = data
        else:
            loose[where] = data
    if os.path.exists(stage):
        shutil.rmtree(stage)
    os.makedirs(stage)
    for b, rep in by_ba2.items():
        orig = z.read(b)
        new = P.patch(orig, rep)
        before = P.read_files(orig)
        before.update({k.lower(): v for k, v in rep.items()})
        assert P.read_files(new) == before
        dst = os.path.join(stage, b.replace('/', os.sep))
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        open(dst, 'wb').write(new)
    for l, data in loose.items():
        dst = os.path.join(stage, l.replace('/', os.sep))
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        open(dst, 'wb').write(data)
    names = [i.filename for i in z.infolist()]
    z.close()
    shutil.copy2(path, out_zip)
    changed = list(by_ba2) + list(loose)
    for c in changed:
        real = next(n for n in names if n.replace('\\', '/') == c)
        r = subprocess.run([SZ, 'd', out_zip, real], capture_output=True, text=True)
        assert r.returncode == 0, r.stdout + r.stderr
    for c in changed:
        rel = c.replace('/', '\\')
        args = [SZ, 'a', '-tzip'] + (['-mx=0'] if c.lower().endswith('.ba2') else ['-mx=9', '-mm=Deflate', '-mfb=258', '-mpass=15']) + [out_zip, rel]
        r = subprocess.run(args, cwd=stage, capture_output=True, text=True)
        assert r.returncode == 0, r.stdout + r.stderr
    return changed


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('zip')
    ap.add_argument('--map', action='append', default=[], help='plugin path prefix=ba2 path in zip')
    ap.add_argument('--apply')
    ap.add_argument('--stage')
    ap.add_argument('--report')
    a = ap.parse_args()
    maps = [tuple(x.split('=', 1)) for x in a.map]
    plan = plan_zip(a.zip, maps)
    for p in plan:
        if not p['ok']:
            print('FIX %s -> %s\n    new %s\n    old %s\n    variants %d risky %s' % (p['seq'], p['target'][1] if p['target'] else None, ' '.join(p['ids']), ' '.join(p['old']) if p['old'] else None, len(p['variants']), p['risky']))
    print('to fix:', sum(1 for p in plan if not p['ok']), 'of', len(plan))
    if a.report:
        json.dump(plan, open(a.report, 'w'), indent=1)
    if a.apply:
        ch = apply(a.zip, plan, a.apply, a.stage)
        print('changed', ch)
        print('sha256', hashlib.sha256(open(a.apply, 'rb').read()).hexdigest())
