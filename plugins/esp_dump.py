import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from release_audit import parse_plugin, sub_iter
from esp_diff import txt
info, recs = parse_plugin(open(sys.argv[1], 'rb').read())
want = {int(x, 16) for x in sys.argv[2:]}
print('masters', info['masters'])
for sig, fid, fl, body in recs:
    if fid in want:
        print('== %s %08X flags %X' % (sig, fid, fl))
        for s, v in sub_iter(body):
            print('   %s %s' % (s, txt(v)))
