import sys, os
from pathlib import Path
_REPO_ROOT = str(Path(__file__).resolve().parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)
from config.libnasty_paths import get_path
sys.path.insert(0, os.environ.get("LIBNASTY_MERGENASTY_SRC") or os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "MERGEnasty", "src")))
from mergenasty.ba2.archive import read_archive
S = str(get_path("sources_root", ".") / "Imported Donor Mods" / "S.P.E.C.I.A.L. 105682 1.17" / "scripts" / "Fragments" / "Perks") + os.sep
for f in read_archive(open(str(get_path("workspace_root", ".") / "ambitious" / "build" / "ambitious - main.ba2"), "rb").read()):
    b = f.name.replace("\\", "/").split("/")[-1]
    if b.lower().startswith(("prkf_hacker", "prkf_locksmith")):
        s = open(S + b, "rb").read()
        print(b, "same" if s == f.data else "DIFF", len(f.data), len(s))
