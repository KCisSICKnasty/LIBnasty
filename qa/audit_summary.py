import json, sys, glob, os, collections, re
d = sys.argv[1]
for f in sorted(glob.glob(os.path.join(d, '* - audit.json'))):
    r = json.load(open(f, encoding='utf-8'))
    c = collections.Counter()
    ex = collections.defaultdict(list)
    for p in r['problems']:
        key = (p['sev'], p['area'], re.sub(r'[^:]*: ', '', p['msg'].split(' ')[1] if p['area'] in ('assets', 'scripts') else '') if False else p['area'])
        msg = p['msg']
        kind = re.sub(r'\S*/\S*', '<path>', msg); kind = re.sub(r'\S+\.(esp|esm|esl)\b', '<plugin>', kind); kind = re.sub(r'\d+', 'N', kind)
        kind = re.sub(r'(missing asset|missing script|master not in game/MO2/KC zips \(not installed here\):|duplicate EDID|no mipmaps:|not stored:|source missing:|cheat/debug record:|test-named record:|uncompressed:|>4K:).*', r'\1', kind)
        c[(p['sev'], p['area'], kind)] += 1
        if len(ex[(p['sev'], p['area'], kind)]) < int(sys.argv[2] if len(sys.argv) > 2 else 3):
            ex[(p['sev'], p['area'], kind)].append(msg)
    print('=' * 8, os.path.basename(f).replace(' - audit.json', ''), r.get('fomod', {}))
    for k, n in sorted(c.items()):
        print('  %4d %s' % (n, ' | '.join(k)))
        for m in ex[k]:
            print('        ' + m[:230])
