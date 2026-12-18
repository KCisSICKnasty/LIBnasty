import json, os, sys, time
from pathlib import Path

_REPO_ROOT = str(Path(__file__).resolve().parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)
from config.libnasty_paths import get_path

_WORK = get_path("workspace_root", ".")
sys.path.insert(0, os.environ.get("LIBNASTY_HEADLESS_HARNESS_RUNNER") or str(_WORK / "headlessharness" / "HeadlessHarness-0.3.0" / "runner"))
MAN = _WORK / "_Tools" / "smoketest" / "smoketest-manifest.json"
REPORT = _WORK / "SMOKETEST_REPORT.md"


def main():
    only = [a.lower() for a in sys.argv[1:]]
    man = json.loads(MAN.read_text(encoding="utf-8"))
    import fo4test as ft
    h = ft.Harness.connect(timeout=30)
    rows = []
    for step in man["global_steps"]:
        try:
            r = h.call("harness.status") if step["op"] == "status" else h.call("console.run", command=step["command"])
            rows.append(("(global)", step["op"], "PASS", str(r)[:120]))
        except Exception as e:
            rows.append(("(global)", step["op"], "FAIL", repr(e)[:120]))
    for name, m in man["mods"].items():
        if only and name.lower() not in only:
            continue
        if not m["steps"]:
            rows.append((name, "-", "SKIP", m.get("skip", "")))
            continue
        for s in m["steps"]:
            try:
                r = h.call("world.find", spec=s["spec"])
                ok = bool(r) and not (isinstance(r, dict) and (r.get("error") or r.get("found") is False))
                rows.append((name, f"find {s['spec']}", "PASS" if ok else "FAIL", str(r)[:120]))
            except Exception as e:
                rows.append((name, f"find {s['spec']}", "FAIL", repr(e)[:120]))
    out = [f"# Smoke test report ({time.strftime('%Y-%m-%d %H:%M')})", "", "| Mod | Step | Result | Detail |", "|---|---|---|---|"]
    out += [f"| {a} | {b} | {c} | {d.replace('|', '/')} |" for a, b, c, d in rows]
    fails = sum(1 for r in rows if r[2] == "FAIL")
    out += ["", f"FAIL: {fails}  PASS: {sum(1 for r in rows if r[2] == 'PASS')}  SKIP: {sum(1 for r in rows if r[2] == 'SKIP')}"]
    REPORT.write_text("\n".join(out) + "\n", encoding="utf-8")
    print(REPORT, "fails", fails)
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
