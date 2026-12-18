import os, re, json, subprocess, urllib.request, urllib.error, time, shutil, hashlib, zipfile, io, datetime, sys, http.client
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from config.libnasty_paths import get_path

_SCRIPT_LIB = get_path('script_library', '.')
_TOOLS = get_path('tools_root', '.')
_CACHE = _TOOLS / 'cache'
_BASE = _SCRIPT_LIB.parent

REPOS = os.environ.get('LIBNASTY_SWEEP_REPOS', str(_CACHE / 'github_repos.txt'))
MAN = os.environ.get('LIBNASTY_SWEEP_MANIFEST', str(_CACHE / 'github_sweep.json'))
ROOT = os.environ.get('LIBNASTY_SWEEP_ROOT', str(_BASE / 'Sources' / 'GitHub'))
SCAN = [str(_BASE / 'Sources'), str(_SCRIPT_LIB), str(_BASE / 'backup' / 'Downloaded Archives')]
CAP = 150 * 1024 * 1024
REPO_CAP = 300 * 1024 * 1024
FLOOR = 45e9
UA = {'User-Agent': 'kc-toolkit-sweep'}
ASSET_OK = re.compile(r'\.(zip|7z|rar|exe|msi|dll)$', re.I)
ASSET_BAD = re.compile(r'(linux|macos|darwin|osx|\.dmg|aarch64|arm64|ppc|\.deb|\.rpm|appimage|source code|symbols|debug|pdb)', re.I)

def free(): return shutil.disk_usage(Path(ROOT).anchor or '.').free

def get(url, method='GET', limit=None, follow=True):
    req = urllib.request.Request(url, headers=UA, method=method)
    if not follow:
        class NR(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, *a, **k): return None
        op = urllib.request.build_opener(NR)
        try:
            r = op.open(req, timeout=60); return r.status, r.headers, b''
        except urllib.error.HTTPError as e:
            return e.code, e.headers, b''
    r = urllib.request.urlopen(req, timeout=120)
    return r.status, r.headers, r

def stream(url, dst, cap):
    st, hd, r = get(url)
    n = 0; h = hashlib.sha256(); tmp = dst + '.part'
    with open(tmp, 'wb') as f:
        while True:
            b = r.read(1 << 20)
            if not b: break
            n += len(b)
            if n > cap:
                f.close(); os.remove(tmp); return None
            f.write(b); h.update(b)
    os.replace(tmp, dst)
    return n, h.hexdigest().upper()

def index_local():
    names = []
    for root in SCAN:
        if not os.path.isdir(root): continue
        for dp, dn, fn in os.walk(root):
            depth = dp[len(root):].count(os.sep)
            if depth > 3: dn[:] = []; continue
            for n in dn + fn:
                names.append((n.lower(), os.path.join(dp, n)))
    return names

def guess_license(zbytes_path):
    try:
        z = zipfile.ZipFile(zbytes_path)
        cand = [i for i in z.namelist() if re.search(r'/(licen[cs]e|copying)(\.[a-z]+)?$', i, re.I) and i.count('/') == 1]
        if not cand: return 'none-found'
        t = z.read(cand[0])[:3000].decode('utf-8', 'replace')
        for k, v in [('MIT License', 'MIT'), ('Apache License', 'Apache-2.0'), ('GNU GENERAL PUBLIC LICENSE', 'GPL'), ('GNU LESSER', 'LGPL'), ('Mozilla Public License', 'MPL-2.0'), ('BSD', 'BSD'), ('Unlicense', 'Unlicense'), ('Creative Commons', 'CC'), ('ISC License', 'ISC'), ('WTFPL', 'WTFPL'), ('zlib', 'Zlib')]:
            if k.lower() in t.lower(): return v
        return 'other'
    except Exception:
        return 'unreadable'

def main():
    repos = [l.strip() for l in open(REPOS) if l.strip()]
    man = json.load(open(MAN)) if os.path.exists(MAN) else {}
    local = index_local()
    os.makedirs(ROOT, exist_ok=True)
    for i, full in enumerate(repos):
        key = full.lower()
        if key in man and man[key].get('status') in ('current', 'downloaded', 'gone', 'too-big', 'updated'): continue
        if free() < FLOOR:
            print('STOP free space', round(free() / 1e9, 1)); break
        o, r = full.split('/')
        rec = {'repo': full, 'checked': datetime.datetime.now().isoformat(timespec='seconds')}
        try:
            p = subprocess.run(['git', 'ls-remote', 'https://github.com/%s/%s' % (o, r), 'HEAD'], capture_output=True, text=True, timeout=45,
                               env=dict(os.environ, GIT_TERMINAL_PROMPT='0'), creationflags=0x00004000)
            if p.returncode != 0 or not p.stdout.strip():
                rec['status'] = 'gone'; man[key] = rec; json.dump(man, open(MAN, 'w'), indent=1); print(i, full, 'gone'); continue
            sha = p.stdout.split()[0]; rec['sha'] = sha
            st, hd, body = get('https://github.com/%s/%s/commits.atom' % (o, r))
            feed = body.read(20000).decode('utf-8', 'replace')
            m = re.search(r'<updated>([^<]+)</updated>', feed)
            cdate = m.group(1)[:10] if m else None
            rec['last_commit'] = cdate
            rn = r.lower()
            hits = [p_ for n, p_ in local if rn in n and len(rn) >= 4]
            rec['local'] = hits[:5]
            newest = max((os.path.getmtime(h) for h in hits), default=0)
            ldate = datetime.datetime.fromtimestamp(newest).strftime('%Y-%m-%d') if newest else None
            rec['local_date'] = ldate
            dest = os.path.join(ROOT, '%s__%s' % (o, r))
            if hits and cdate and ldate and ldate >= cdate:
                rec['status'] = 'current'
            else:
                os.makedirs(dest, exist_ok=True)
                zname = '%s-%s-%s.zip' % (r, cdate or 'unknown', sha[:7])
                zp = os.path.join(dest, zname)
                res = stream('https://codeload.github.com/%s/%s/zip/%s' % (o, r, sha), zp, CAP) if not os.path.exists(zp) else (os.path.getsize(zp), 'kept')
                if res is None:
                    rec['status'] = 'too-big'
                else:
                    rec['source_zip'] = zp; rec['source_bytes'] = res[0]; rec['source_sha256'] = res[1]
                    rec['license'] = guess_license(zp)
                    total = res[0]
                    st, hd, _ = get('https://github.com/%s/%s/releases/latest' % (o, r), follow=False)
                    loc = hd.get('Location') if hd else None
                    if loc and '/tag/' in loc:
                        tag = loc.rsplit('/tag/', 1)[1]; rec['release'] = tag
                        st, hd2, b2 = get('https://github.com/%s/%s/releases/expanded_assets/%s' % (o, r, tag))
                        html = b2.read(400000).decode('utf-8', 'replace')
                        assets = sorted(set(re.findall(r'href="(/%s/%s/releases/download/[^"]+)"' % (re.escape(o), re.escape(r)), html, re.I)))
                        got = []
                        for a in assets:
                            nm = a.rsplit('/', 1)[1]
                            if not ASSET_OK.search(nm) or ASSET_BAD.search(nm): continue
                            ad = os.path.join(dest, 'release-' + re.sub(r'[^A-Za-z0-9_.-]', '_', tag)); os.makedirs(ad, exist_ok=True)
                            ap = os.path.join(ad, urllib.request.unquote(nm))
                            if os.path.exists(ap): got.append(nm); continue
                            if total > REPO_CAP: break
                            rr = stream('https://github.com' + a, ap, CAP)
                            if rr: got.append(nm); total += rr[0]
                        rec['release_assets'] = got
                    rec['status'] = 'updated' if hits else 'downloaded'
            man[key] = rec
            print(i, full, rec['status'], rec.get('license', ''), rec.get('release', ''), flush=True)
        except Exception as e:
            rec['status'] = 'error'; rec['error'] = str(e)[:200]; man[key] = rec; print(i, full, 'error', e, flush=True)
        json.dump(man, open(MAN, 'w'), indent=1)
        time.sleep(1.0)
    from collections import Counter
    print(Counter(v.get('status') for v in man.values()))

if __name__ == '__main__':
    main()
