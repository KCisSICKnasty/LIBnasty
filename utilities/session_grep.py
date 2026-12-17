import sys, os, json, re, glob, sqlite3

PAT = re.compile(sys.argv[1], re.I)
OUT = sys.argv[2]
roots = sys.argv[3:]
KEY = re.compile(r'(sk-[A-Za-z0-9_\-]{12,}|[A-Za-z0-9+/=_\-]{40,})')

def texts(obj):
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for v in obj.values(): yield from texts(v)
    elif isinstance(obj, list):
        for v in obj: yield from texts(v)

def role_of(o):
    for k in ('role', 'type'):
        v = o.get(k) if isinstance(o, dict) else None
        if v in ('user', 'human'): return 'user'
    if isinstance(o, dict):
        m = o.get('message') or o.get('payload') or {}
        if isinstance(m, dict) and m.get('role') == 'user': return 'user'
        if isinstance(m, dict) and m.get('type') == 'message' and m.get('role') == 'user': return 'user'
    return None

hits = []
for r in roots:
    for p in glob.glob(os.path.join(r, '**', '*.jsonl'), recursive=True):
        try:
            for ln, line in enumerate(open(p, encoding='utf-8', errors='replace')):
                if not PAT.search(line): continue
                try: o = json.loads(line)
                except Exception: continue
                if role_of(o) != 'user': continue
                ts = o.get('timestamp', '') if isinstance(o, dict) else ''
                m = o.get('message') or o.get('payload') or {}
                c = m.get('content') if isinstance(m, dict) else None
                cand = []
                if isinstance(c, str): cand = [c]
                elif isinstance(c, list):
                    cand = [x.get('text', '') for x in c if isinstance(x, dict) and x.get('type') in ('text', 'input_text')]
                if o.get('isMeta') or o.get('toolUseResult') is not None: cand = []
                for t in cand:
                    if PAT.search(t) and len(t) > 3 and not t.startswith('<system-reminder>') and 'tool_result' not in t[:40]:
                        s = KEY.sub('[redacted]', t.strip())
                        hits.append((ts, os.path.basename(p), s[:1500]))
                        break
        except Exception as e:
            print('skip', p, e)
    for p in glob.glob(os.path.join(r, '**', '*.db'), recursive=True):
        try:
            con = sqlite3.connect('file:' + p + '?mode=ro', uri=True)
            for (tn,) in con.execute("select name from sqlite_master where type='table'"):
                cols = [c[1] for c in con.execute('pragma table_info("%s")' % tn)]
                for row in con.execute('select * from "%s"' % tn):
                    s = ' | '.join(str(x) for x in row if isinstance(x, (str, bytes)))
                    if PAT.search(s) and ('"role":"user"' in s or "'role': 'user'" in s or 'user' in str(row[:3])):
                        hits.append(('', os.path.basename(p) + ':' + tn, KEY.sub('[redacted]', s)[:1500]))
        except Exception as e:
            print('skip db', p, e)
seen = set(); uniq = []
for h in sorted(hits):
    k = h[2][:300]
    if k in seen: continue
    seen.add(k); uniq.append(h)
with open(OUT, 'w', encoding='utf-8') as f:
    for ts, fn, s in uniq:
        f.write('[%s %s]\n%s\n\n' % (ts, fn, s))
print(len(uniq), 'unique user messages ->', OUT)
