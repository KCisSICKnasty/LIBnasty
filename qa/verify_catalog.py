import json
with open(r'F:\Claude\Script Library\catalog.json', 'r', encoding='utf-8') as f:
    catalog = json.load(f)
print(f'Total entries: {len(catalog["entries"])}')
for e in catalog['entries'][-5:]:
    print(f'  - {e["id"]}: {e["name"]} ({e["license"]})')