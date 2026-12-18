import sys, os, zipfile, json, subprocess, hashlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from config.libnasty_paths import get_path

_OUTPUTS = get_path("outputs_root", ".")
_TOOLS_DIR = Path(os.environ.get("LIBNASTY_FO4_TOOLS_DIR", str(_OUTPUTS / "tools")))
_MERGENASTY_SRC = Path(os.environ.get("LIBNASTY_MERGENASTY_SRC", str(_OUTPUTS / "MERGEnasty" / "src")))
sys.path.insert(0, str(_MERGENASTY_SRC))
sys.path.insert(0, str(_TOOLS_DIR))
from mergenasty.esp.binary import load_plugin, save_plugin
import esp_delete as ED

spec = json.load(open(sys.argv[1], encoding="utf-8"))
zp, stage = spec["zip"], spec["stage"]
z = zipfile.ZipFile(zp)
names = {i.filename.replace("\\", "/").lower(): i.filename for i in z.infolist()}
rep = {}
for member, ops in spec["members"].items():
    data = z.read(names[member.lower()])
    log = []
    for op in ops:
        if op[0] == "itm":
            P = load_plugin(data, "x")
            mi = [str(m).lower() for m in P.masters].index(op[1].lower())
            fids = {(mi << 24) | int(x, 16) for x in op[2]}
            data, gone = ED.delete(data, fids)
            assert len(gone) == len(fids), (member, op, gone)
            log.append("itm removed %s" % sorted("%08X" % g for g in gone))
        elif op[0] == "snam":
            P = load_plugin(data, "x")
            b = len(P.header.subrecords)
            P.header.subrecords = [s for s in P.header.subrecords if s.code != b"SNAM"]
            assert len(P.header.subrecords) == b - 1, member
            data = save_plugin(P)
            log.append("snam removed")
        elif op[0] == "renumber":
            src = os.path.join(stage, "_tmp_renumber.esp")
            os.makedirs(stage, exist_ok=True)
            open(src, "wb").write(data)
            r = subprocess.run([sys.executable, str(_TOOLS_DIR / "esl_renumber_low.py"), src, src + ".out"], capture_output=True, text=True)
            assert r.returncode == 0, (member, r.stdout, r.stderr)
            data = open(src + ".out", "rb").read()
            os.remove(src)
            os.remove(src + ".out")
            log.append(r.stdout.strip().split(" ", 1)[1])
    p = os.path.join(stage, member.replace("/", os.sep))
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "wb").write(data)
    rep[member] = dict(ops=log, sha256=hashlib.sha256(data).hexdigest())
    print(member, log)
json.dump(rep, open(os.path.join(os.path.dirname(stage), "sweep-report.json"), "w"), indent=1)
