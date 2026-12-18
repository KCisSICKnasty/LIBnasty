import sys
from pathlib import Path
_REPO_ROOT = str(Path(__file__).resolve().parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)
from config.libnasty_paths import get_path
T = str(get_path("script_library", ".") / "Agent Work Scripts" / "Project Working Assets Tools")
sys.path.insert(0, T)
from nexus_dl import key, api

k = key()
for spec in sys.argv[1:]:
    game, _, mod = spec.rpartition(":")
    game = game or "fallout4"
    info = api("games/%s/mods/%d.json" % (game, int(mod)), k)
    print(mod, info.get("name"), "version", info.get("version"), "updated", info.get("updated_time"))
    for f in api("games/%s/mods/%d/files.json" % (game, int(mod)), k)["files"]:
        print(" ", f["file_id"], f.get("category_name"), f.get("name"), f.get("version"), f.get("size_in_bytes"), f.get("uploaded_time"))
