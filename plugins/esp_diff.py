import sys, os, struct, zlib, difflib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from release_audit import parse_plugin, sub_iter

def load(p):
    info, recs = parse_plugin(open(p, 'rb').read())
    d = {}
    for sig, fid, flags, body in recs:
        subs = list(sub_iter(body))
        ed = next((v.rstrip(b'\0').decode('cp1252', 'replace') for s, v in subs if s == 'EDID'), '')
        d[fid] = (sig, ed, subs, flags)
    return info, d

def txt(v):
    if len(v) > 2 and all(32 <= c < 127 or c in (9, 10, 13) for c in v.rstrip(b'\0')):
        return repr(v.rstrip(b'\0').decode('cp1252'))
    return v.hex() if len(v) <= 48 else v[:48].hex() + '...(%d)' % len(v)

def main():
  a_info, a = load(sys.argv[1]); b_info, b = load(sys.argv[2])
  if a_info['masters'] != b_info['masters']: print('MASTERS', a_info['masters'], '->', b_info['masters'])
  if a_info['flags'] != b_info['flags']: print('HEADER FLAGS %X -> %X' % (a_info['flags'], b_info['flags']))
  for fid in sorted(set(a) | set(b)):
      if fid not in a: print('+ %08X %s %s' % (fid, b[fid][0], b[fid][1])); continue
      if fid not in b: print('- %08X %s %s' % (fid, a[fid][0], a[fid][1])); continue
      if a[fid][2] == b[fid][2] and a[fid][3] == b[fid][3]: continue
      print('~ %08X %s %s' % (fid, a[fid][0], a[fid][1]))
      la = ['%s %s' % (s, txt(v)) for s, v in a[fid][2]]; lb = ['%s %s' % (s, txt(v)) for s, v in b[fid][2]]
      for l in difflib.unified_diff(la, lb, lineterm='', n=0):
          if l.startswith(('---', '+++', '@@')): continue
          print('     ' + l[:300])

if __name__ == '__main__':
    main()
