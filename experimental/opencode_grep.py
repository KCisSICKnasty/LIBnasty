import sqlite3, sys, re, json, shutil, os
src = os.environ.get("OPENCODE_DB") or os.path.join(os.path.expanduser("~"), ".local", "share", "opencode", "opencode.db")
tmp = os.path.join(sys.argv[2], 'opencode-copy.db')
for ext in ('', '-wal', '-shm'):
    if os.path.exists(src + ext): shutil.copy2(src + ext, tmp + ext)
PAT = re.compile(sys.argv[1], re.I)
KEY = re.compile(r'(sk-[A-Za-z0-9_\-]{12,}|[A-Za-z0-9+/=_\-]{40,})')
con = sqlite3.connect(tmp)
tabs = [r[0] for r in con.execute("select name from sqlite_master where type='table'")]
print('tables', tabs)
out = []
for t in tabs:
    cols = [c[1] for c in con.execute('pragma table_info("%s")' % t)]
    for row in con.execute('select * from "%s"' % t):
        d = dict(zip(cols, row))
        s = ' '.join(str(v) for v in row if isinstance(v, str))
        if not PAT.search(s): continue
        role = ''
        for v in row:
            if isinstance(v, str) and v.startswith('{'):
                try:
                    j = json.loads(v)
                    role = j.get('role', role) if isinstance(j, dict) else role
                except Exception: pass
        out.append((t, role, d.get('time_created') or d.get('created') or '', KEY.sub('[redacted]', s)[:1200]))
user = [o for o in out if o[1] == 'user']
print('matches', len(out), 'user', len(user))
with open(os.path.join(sys.argv[2], 'opencode-fyi.txt'), 'w', encoding='utf-8') as f:
    for o in (user or out)[:200]:
        f.write('[%s %s %s]\n%s\n\n' % o)
con.close()
for ext in ('', '-wal', '-shm'):
    if os.path.exists(tmp + ext): os.remove(tmp + ext)
