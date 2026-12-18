import json, sys
from pathlib import Path
_REPO_ROOT = str(Path(__file__).resolve().parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)
from config.libnasty_paths import get_path
with open(get_path('script_library', '.') / 'catalog.json', 'r', encoding='utf-8') as f:
    catalog = json.load(f)
print(f'Total entries: {len(catalog["entries"])}')
for e in catalog['entries'][-5:]:
    print(f'  - {e["id"]}: {e["name"]} ({e["license"]})')