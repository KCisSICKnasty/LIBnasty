import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
_REPO_ROOT = str(Path(__file__).resolve().parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)
from config.libnasty_paths import get_path

SERVER = os.environ.get("LIBNASTY_MOSSY_SERVER") or str(get_path("workspace_root", ".") / "Mossy Universal" / "resources" / "tools" / "mossy-mcp" / "server.mjs")
NODE = os.environ.get("LIBNASTY_NODE") or shutil.which("node.exe") or "node"


def session(calls, timeout=600):
    p = subprocess.Popen([NODE, SERVER], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8")
    msgs = [{"jsonrpc": "2.0", "id": 0, "method": "initialize", "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "claude-code-shell", "version": "1"}}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"}]
    for i, (m, params) in enumerate(calls, 1):
        msgs.append({"jsonrpc": "2.0", "id": i, "method": m, "params": params})
    out = {}
    for m in msgs:
        p.stdin.write(json.dumps(m) + "\n")
        p.stdin.flush()
        if "id" not in m:
            continue
        while True:
            line = p.stdout.readline()
            if not line:
                break
            r = json.loads(line)
            if r.get("id") == m["id"]:
                out[m["id"]] = r
                break
    p.stdin.close()
    p.wait(timeout=30)
    return out


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "list":
        r = session([("tools/list", {})])[1]
        for t in r["result"]["tools"]:
            print(f"{t['name']}: {t.get('description', '')[:230]}")
    else:
        args = json.loads(sys.argv[2]) if len(sys.argv) > 2 else {}
        r = session([("tools/call", {"name": cmd, "arguments": args})])[1]
        res = r.get("result") or r.get("error")
        if isinstance(res, dict) and "content" in res:
            for c in res["content"]:
                print(c.get("text", c))
        else:
            print(json.dumps(res, indent=1)[:20000])
