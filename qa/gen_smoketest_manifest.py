import importlib.util, json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("audit", HERE / "Audit-SuiteIntegrity.py")
audit = importlib.util.module_from_spec(spec)
sys.modules["audit"] = audit
spec.loader.exec_module(audit)

PICK = ["QUST", "WEAP", "ARMO", "MISC", "ALCH", "NPC_", "BOOK", "KEYM", "AMMO", "ACTI", "SPEL", "PERK", "GLOB", "FLST", "KYWD"]
OUT = audit.WS / "_Tools" / "smoketest" / "smoketest-manifest.json"


def probes(p):
    out = []
    by = {}
    for lid, t in sorted(p.new.items()):
        by.setdefault(t, []).append(lid)
    for t in PICK:
        if t in by:
            out.append({"type": t, "spec": f"{p.name}|0x{by[t][0]:X}"})
        if len(out) >= 4:
            break
    return out


def main():
    plugins, _, _ = audit.load_plugins()
    mods = {}
    for cfg in sorted(audit.WS.glob("*/build.config.json")):
        c = json.loads(cfg.read_text(encoding="utf-8"))
        name = (c.get("PluginName") or "").lower()
        entry = {"mod": c["ModName"], "plugin": c.get("PluginName"), "steps": []}
        p = plugins.get(name)
        if p and not p.error:
            entry["steps"] = [{"op": "find_form", **x} for x in probes(p)]
            if any(s["type"] == "QUST" for s in entry["steps"]):
                entry["notes"] = "quest present: check its stage with sqv after load"
        else:
            entry["skip"] = "no shipped plugin found" if not name else f"{name} not found in outputs or PluginPath"
        mods[c["ModName"]] = entry
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"generated_by": "gen_smoketest_manifest.py", "harness": str(audit.WS / "headlessharness"), "global_steps": [{"op": "status"}, {"op": "console", "command": "GetGameSetting fJumpHeightMin"}], "mods": mods}, indent=1), encoding="utf-8")
    print(OUT, sum(1 for m in mods.values() if m["steps"]), "mods with probes,", sum(1 for m in mods.values() if not m["steps"]), "skipped")


if __name__ == "__main__":
    main()
