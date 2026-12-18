import json, os, sys, urllib.request
from pathlib import Path
_REPO_ROOT = str(Path(__file__).resolve().parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)
from config.libnasty_paths import get_path
_KEY_PATH = Path(os.environ.get('LIBNASTY_NEXUS_API_KEY_FILE') or (get_path('workspace_root', '.') / 'secrets' / 'nexus-api-key.txt'))
KEY = _KEY_PATH.read_text().strip()
Q = '''query($filter: ModsFilter, $count: Int, $offset: Int) { mods(filter: $filter, count: $count, offset: $offset) { totalCount nodes { modId name author uploader { name memberId } version updatedAt createdAt status summary } } }'''

def run(flt, offset):
    body = {'query': Q, 'variables': {'count': 50, 'offset': offset, 'filter': flt}}
    r = urllib.request.Request('https://api.nexusmods.com/v2/graphql', data=json.dumps(body).encode(), headers={'apikey': KEY, 'Content-Type': 'application/json', 'Application-Name': 'kcissicknasty-claude', 'Application-Version': '1.0', 'User-Agent': 'kcissicknasty-claude/1.0', 'Accept': 'application/json'})
    try:
        d = json.load(urllib.request.urlopen(r, timeout=60))
    except urllib.error.HTTPError as e:
        return None, '%s %s' % (e.code, e.read()[:300].decode('utf-8', 'replace'))
    if 'errors' in d:
        return None, d['errors'][0].get('message')
    return d['data']['mods'], None

name = sys.argv[1]; out = sys.argv[2]
tries = [
    {'gameDomainName': [{'value': 'fallout4', 'op': 'EQUALS'}], 'uploader': [{'value': name, 'op': 'EQUALS'}]},
    {'gameDomainName': [{'value': 'fallout4', 'op': 'EQUALS'}], 'author': [{'value': name, 'op': 'EQUALS'}]},
]
for flt in tries:
    allm = []; off = 0; err = None
    while True:
        res, err = run(flt, off)
        if err: break
        allm += res['nodes']; off += 50
        if off >= res['totalCount']: break
    if err:
        print('filter', list(flt)[1], 'ERR', err); continue
    print('filter', list(flt)[1], 'total', len(allm))
    if allm:
        json.dump(allm, open(out, 'w', encoding='utf-8'), indent=1)
        for m in sorted(allm, key=lambda x: x['modId']):
            print('%6d | %-55s | %-10s | %s | %s' % (m['modId'], m['name'][:55], m['version'], (m['updatedAt'] or '')[:10], m['status']))
        break
