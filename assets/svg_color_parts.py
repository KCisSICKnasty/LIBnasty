import sys, re
s = open(sys.argv[1], encoding='utf-8').read()
d = re.search(r' d="([^"]+)"', s).group(1)
tf = re.search(r'<g transform="([^"]+)"', s).group(1)
parts = [p for p in re.split(r'(?=M)', d) if p.strip()]
cols = ['#e6194b','#3cb44b','#ffe119','#4363d8','#f58231','#911eb4','#46f0f0','#f032e6','#bcf60c','#fabebe','#008080','#e6beff','#9a6324','#fffac8','#800000','#aaffc3','#808000','#ffd8b1','#000075','#808080']
out = ['<html><body style="background:#333;margin:0"><svg width="1100" height="1300" viewBox="190 30 200 290" style="background:#333">']
for i, p in enumerate(parts):
    out.append('<path d="%s" fill="%s" fill-rule="evenodd"/>' % (p, cols[i % len(cols)]))
    nums = list(map(float, re.findall(r'-?\d+\.?\d*', p)))
    out.append('<text x="%.1f" y="%.1f" font-size="5" fill="white">%d</text>' % (nums[0], nums[1], i))
out.append('</svg></body></html>')
open(sys.argv[2], 'w').write('\n'.join(out))
