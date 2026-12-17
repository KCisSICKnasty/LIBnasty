import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from release_audit import parse_plugin, sub_iter
from esp_diff import txt
info, recs = parse_plugin(open(sys.argv[1], 'rb').read())
full = '--full' in sys.argv
print('masters', info['masters'])
for sig, fid, fl, body in recs:
    edid = ''
    for s, v in sub_iter(body):
        if s == 'EDID':
            edid = v.rstrip(b'\0').decode('latin-1')
            break
    print('%s %08X %X %s' % (sig, fid, fl, edid))
    if full:
        for s, v in sub_iter(body):
            t = txt(v)
            if len(t) > 220:
                t = t[:220] + '...'
            print('   %s %s' % (s, t))
