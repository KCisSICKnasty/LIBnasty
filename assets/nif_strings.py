import sys, re
data = open(sys.argv[1], 'rb').read()
seen = []
for m in re.finditer(rb'[ -~]{5,}', data[:200000] if '--head' in sys.argv else data):
    s = m.group().decode('ascii')
    if s not in seen:
        seen.append(s)
for s in seen[:int(sys.argv[2]) if len(sys.argv) > 2 and sys.argv[2].isdigit() else 300]:
    print(s)
