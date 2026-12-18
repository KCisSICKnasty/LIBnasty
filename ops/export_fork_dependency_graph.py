import argparse
import csv
import datetime
import hashlib
import json
import subprocess
from pathlib import Path
import duckdb


def run_cmd(cmd: list[str], cwd: Path) -> tuple[int, str, str]:
    proc = subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True)
    return proc.returncode, proc.stdout.strip(), proc.stderr.strip()


def append_cleanup_log(log_path: Path, timestamp: str, report_path: Path, manifest_sha: str) -> None:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    write_header = not log_path.exists()
    with log_path.open("a", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        if write_header:
            writer.writerow(["timestamp", "action", "item_id", "name", "target_path", "package"])
        writer.writerow([timestamp, "fork_dependency_graph_export", 0, report_path.name, str(report_path), manifest_sha])


def parse_cmake_dependencies(cmake_path: Path) -> list[str]:
    deps = []
    if not cmake_path.is_file():
        return deps
    content = cmake_path.read_text(encoding="utf-8", errors="ignore")
    import re
    for line in content.splitlines():
        m = re.search(r'find_package\s*\(\s*([A-Za-z0-9_]+)', line, re.IGNORECASE)
        if m:
            deps.append(m.group(1))
        m = re.search(r'add_subdirectory\s*\(\s*([A-Za-z0-9_./-]+)', line, re.IGNORECASE)
        if m:
            deps.append(m.group(1))
    return deps


def parse_package_json_dependencies(pkg_path: Path) -> list[str]:
    deps = []
    if not pkg_path.is_file():
        return deps
    try:
        data = json.loads(pkg_path.read_text(encoding="utf-8"))
        for key in ("dependencies", "devDependencies", "peerDependencies", "optionalDependencies"):
            if key in data and isinstance(data[key], dict):
                deps.extend(data[key].keys())
    except Exception:
        pass
    return deps


def parse_csproj_dependencies(csproj_path: Path) -> list[str]:
    deps = []
    if not csproj_path.is_file():
        return deps
    content = csproj_path.read_text(encoding="utf-8", errors="ignore")
    import re
    for m in re.finditer(r'<PackageReference\s+Include="([^"]+)"', content):
        deps.append(m.group(1))
    return deps


def parse_requirements_txt(req_path: Path) -> list[str]:
    deps = []
    if not req_path.is_file():
        return deps
    for line in req_path.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        dep = line.split("==")[0].split(">=")[0].split("<=")[0].split("~=")[0].strip()
        if dep:
            deps.append(dep)
    return deps


def build_dependency_graph(
    db_path: Path,
    graph_path: Path,
    cleanup_log: Path,
) -> dict:
    utc_now = datetime.datetime.now(datetime.timezone.utc).isoformat()

    if not db_path.is_file():
        raise FileNotFoundError(f"DuckDB database not found: {db_path}")

    con = duckdb.connect(str(db_path))
    exists = con.execute(
        "SELECT COUNT(*) FROM information_schema.tables WHERE table_name = 'github_forks'"
    ).fetchone()[0]
    if not exists:
        con.close()
        raise RuntimeError("Table github_forks not found in suite-index.duckdb.")

    rows = con.execute(
        "SELECT repo_name, local_path, category, head_commit_sha FROM github_forks ORDER BY repo_name"
    ).fetchall()

    nodes: dict[str, dict] = {}
    edges: list[dict] = []

    for repo_name, local_path_str, category, head_sha in rows:
        repo_dir = Path(local_path_str)
        if not repo_dir.is_dir():
            nodes[repo_name] = {
                "repo_name": repo_name,
                "category": category,
                "head_commit_sha": head_sha,
                "local_path": local_path_str,
                "status": "missing_local_dir",
                "dependencies": [],
            }
            continue

        deps: set[str] = set()

        for cmake in repo_dir.rglob("CMakeLists.txt"):
            deps.update(parse_cmake_dependencies(cmake))

        for pkg_json in repo_dir.rglob("package.json"):
            deps.update(parse_package_json_dependencies(pkg_json))

        for csproj in repo_dir.rglob("*.csproj"):
            deps.update(parse_csproj_dependencies(csproj))

        for req in repo_dir.rglob("requirements*.txt"):
            deps.update(parse_requirements_txt(req))

        deps = {d for d in deps if d}

        nodes[repo_name] = {
            "repo_name": repo_name,
            "category": category,
            "head_commit_sha": head_sha,
            "local_path": local_path_str,
            "status": "ok",
            "dependencies": sorted(deps),
        }

    for repo_name, node in nodes.items():
        for dep in node.get("dependencies", []):
            target_key = None
            for other_name, other_node in nodes.items():
                if other_name.lower() == dep.lower() or other_node.get("category", "").lower() == dep.lower():
                    target_key = other_name
                    break
            if target_key:
                edges.append({"source": repo_name, "target": target_key, "type": "package_dependency"})
            else:
                edges.append({"source": repo_name, "target": dep, "type": "external_dependency"})

    payload = {
        "schema_version": "1.0.0",
        "generated_utc": utc_now,
        "node_count": len(nodes),
        "edge_count": len(edges),
        "nodes": list(nodes.values()),
        "edges": edges,
    }

    manifest_sha256 = hashlib.sha256(json.dumps(payload, indent=2, sort_keys=True).encode("utf-8")).hexdigest().lower()
    envelope = {"manifest_sha256": manifest_sha256, "payload": payload}

    graph_path.parent.mkdir(parents=True, exist_ok=True)
    graph_path.write_text(json.dumps(envelope, indent=2), encoding="utf-8")
    append_cleanup_log(cleanup_log, utc_now, graph_path, manifest_sha256)

    return envelope


def main() -> None:
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from config.libnasty_paths import get_path

    default_db = str(get_path("duckdb_path", "suite-index.duckdb"))
    default_graph = str(get_path("script_library", ".") / "fork_dependency_graph.json")
    default_log = str(get_path("tools_root", ".") / "_cleanup-log.csv")

    parser = argparse.ArgumentParser(description="Export KCisSICKnasty fork dependency graph from manifest files.")
    parser.add_argument("--db", default=default_db)
    parser.add_argument("--graph", default=default_graph)
    parser.add_argument("--cleanup-log", default=default_log)
    args = parser.parse_args()

    envelope = build_dependency_graph(
        db_path=Path(args.db),
        graph_path=Path(args.graph),
        cleanup_log=Path(args.cleanup_log),
    )
    payload = envelope["payload"]
    print(f"Exported dependency graph: {payload['node_count']} nodes, {payload['edge_count']} edges -> {args.graph}")
    print(f"Manifest SHA-256: {envelope['manifest_sha256']}")


if __name__ == "__main__":
    main()