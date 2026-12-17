import sys, json, urllib.request, os, hashlib

H = {'User-Agent': 'kc-toolkit', 'Accept': 'application/vnd.github+json'}

def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=H), timeout=60) as r:
        return json.load(r)

def info(repo):
    d = get('https://api.github.com/repos/' + repo)
    return {
        'repo': repo, 'fork': d.get('fork'), 'parent': (d.get('parent') or {}).get('full_name'),
        'license': (d.get('license') or {}).get('spdx_id'), 'size_kb': d.get('size'),
        'branch': d.get('default_branch'), 'desc': d.get('description') or '', 'lang': d.get('language'),
        'pushed': d.get('pushed_at'), 'archived': d.get('archived'),
    }

def download(repo, branch, dest):
    os.makedirs(dest, exist_ok=True)
    url = 'https://codeload.github.com/%s/zip/refs/heads/%s' % (repo, branch)
    out = os.path.join(dest, '%s-%s.zip' % (repo.split('/')[1], branch))
    h = hashlib.sha256(); n = 0
    with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'kc-toolkit'}), timeout=600) as r, open(out, 'wb') as f:
        while True:
            b = r.read(1 << 20)
            if not b: break
            f.write(b); h.update(b); n += len(b)
    return out, n, h.hexdigest().upper()

if __name__ == '__main__':
    mode = sys.argv[1]
    if mode == 'info':
        res = [info(r) for r in sys.argv[3:]]
        json.dump(res, open(sys.argv[2], 'w'), indent=1)
        for x in res:
            print('%-30s fork=%-5s parent=%-28s lic=%-12s %8d KB  %s' % (x['repo'], x['fork'], x['parent'], x['license'], x['size_kb'], x['desc'][:70]))
    elif mode == 'dl':
        res = json.load(open(sys.argv[2]))
        root = sys.argv[3]; limit_kb = int(sys.argv[4])
        for x in res:
            name = x['repo'].split('/')[1] + '_' + (x['license'] or 'nolicense').lower().replace('-', '')
            if x['size_kb'] > limit_kb:
                x['downloaded'] = None; print('skip (size)', x['repo']); continue
            out, n, sha = download(x['repo'], x['branch'], os.path.join(root, name))
            x['downloaded'] = {'path': out, 'bytes': n, 'sha256': sha}
            print('ok', x['repo'], n, sha[:8])
        json.dump(res, open(sys.argv[2], 'w'), indent=1)
