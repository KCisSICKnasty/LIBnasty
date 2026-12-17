import sys, os, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from esm_lookup import iter_records, subs
rx = re.compile(sys.argv[2], re.I)
data = open(sys.argv[1], 'rb').read()
for sig, fid, fl, body in iter_records(data, {b'PERK'}):
    if body is None:
        continue
    d = {}
    for s, v in subs(body):
        if s in ('EDID', 'FNAM', 'ICON') and s not in d:
            d[s] = v.rstrip(b'\0').decode('latin-1', 'replace')
    if rx.search(d.get('EDID', '')):
        print('%08X %s swf=%s' % (fid, d.get('EDID'), d.get('FNAM', '')))
