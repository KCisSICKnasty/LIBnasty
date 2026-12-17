import json, re, sys, collections
plan = json.load(open(sys.argv[1], encoding='utf-8'))
by = collections.defaultdict(list)
for p in plan: by[p['mod']].append(p)
RES = re.compile(r'(?<![0-9])([124])\s*k(?![a-z])', re.I)
pick = []
for m, fs in by.items():
    have2k = any(f['have'] and RES.search(f['name']) and RES.search(f['name']).group(1) == '2' for f in fs)
    any2k = any(RES.search(f['name']) and RES.search(f['name']).group(1) == '2' for f in fs)
    for f in fs:
        if f['have']: continue
        r = RES.search(f['name'])
        if r:
            res = r.group(1)
            if res in ('1', '4'):
                if any2k or have2k: continue
                if res == '4' and any(RES.search(x['name']) and RES.search(x['name']).group(1) == '1' for x in fs):
                    continue
            if res == '2':
                loose = 'loose' in f['name'].lower()
                twin = [x for x in fs if x is not f and RES.search(x['name']) and RES.search(x['name']).group(1) == '2']
                if any(x['have'] for x in twin): continue
                if not loose and any('loose' in x['name'].lower() for x in twin): continue
        pick.append(f)
json.dump(pick, open(sys.argv[2], 'w', encoding='utf-8'), indent=1)
for f in pick: print('%6d %9d %-12s %-8s %8.1f MB %s' % (f['mod'], f['file_id'], f['cat'], f['version'], f['size'] / 1e6, f['name']))
print('pick', len(pick), 'MB', round(sum(f['size'] for f in pick) / 1e6, 1))
