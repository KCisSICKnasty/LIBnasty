import sys, re
s = open(sys.argv[1], encoding='utf-8').read()
d = re.search(r' d="([^"]+)"', s).group(1)
parts = [p for p in re.split(r'(?=M)', d) if p.strip()]
for i, p in enumerate(parts):
    nums = list(map(float, re.findall(r'-?\d+\.?\d*', p)))
    xs, ys = nums[0::2], nums[1::2]
    print(i, 'x %.0f-%.0f y %.0f-%.0f n %d' % (min(xs), max(xs), min(ys), max(ys), len(xs)))
