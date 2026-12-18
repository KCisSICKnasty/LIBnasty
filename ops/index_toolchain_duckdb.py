import argparse
import datetime
import hashlib
import json
from pathlib import Path
import duckdb


def compute_sha256(file_path: Path) -> str:
    digest = hashlib.sha256()
    with file_path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1048576), b""):
            digest.update(chunk)
    return digest.hexdigest().lower()


def load_manifest(path: Path) -> tuple[str, dict]:
    raw_text = path.read_text(encoding="utf-8-sig")
    data = json.loads(raw_text)
    if "payload" in data and "manifest_sha256" in data:
        return data["manifest_sha256"], data["payload"]
    digest = hashlib.sha256(raw_text.encode("utf-8")).hexdigest().lower()
    return digest, data


def init_schema(con: duckdb.DuckDBPyConnection) -> None:
    con.execute(
        """
        CREATE TABLE IF NOT EXISTS manifest_audits (
            manifest_name VARCHAR PRIMARY KEY,
            manifest_sha256 VARCHAR,
            generated_utc VARCHAR,
            source_path VARCHAR,
            indexed_utc VARCHAR
        )
        """
    )
    con.execute(
        """
        CREATE TABLE IF NOT EXISTS toolchain_bindings (
            binding_id VARCHAR PRIMARY KEY,
            ecosystem VARCHAR,
            name VARCHAR,
            target_path VARCHAR,
            has_cmake BOOLEAN,
            has_xmake BOOLEAN,
            expected_sha256 VARCHAR,
            actual_sha256 VARCHAR,
            verified BOOLEAN,
            fork_url VARCHAR,
            pinned_commit_sha VARCHAR,
            indexed_utc VARCHAR
        )
        """
    )
    cols = {row[0] for row in con.execute("DESCRIBE toolchain_bindings").fetchall()}
    if "fork_url" not in cols:
        con.execute("ALTER TABLE toolchain_bindings ADD COLUMN fork_url VARCHAR DEFAULT ''")
    if "pinned_commit_sha" not in cols:
        con.execute("ALTER TABLE toolchain_bindings ADD COLUMN pinned_commit_sha VARCHAR DEFAULT ''")


def load_fork_lookup(con: duckdb.DuckDBPyConnection) -> dict[str, dict]:
    exists = con.execute(
        "SELECT COUNT(*) FROM information_schema.tables WHERE table_name = 'github_forks'"
    ).fetchone()[0]
    if not exists:
        return {}
    rows = con.execute(
        "SELECT repo_name, local_path, fork_url, head_commit_sha FROM github_forks"
    ).fetchall()
    lookup: dict[str, dict] = {}
    for repo_name, local_path, fork_url, commit_sha in rows:
        meta = {"fork_url": fork_url or "", "pinned_commit_sha": commit_sha or ""}
        lookup[repo_name.lower()] = meta
        lookup[str(Path(local_path).resolve()).lower()] = meta
    return lookup


def match_fork_meta(name: str, target_path: str, fork_lookup: dict[str, dict]) -> tuple[str, str]:
    if not target_path:
        return "", ""
    resolved_key = str(Path(target_path).resolve()).lower()
    if resolved_key in fork_lookup:
        m = fork_lookup[resolved_key]
        return m["fork_url"], m["pinned_commit_sha"]
    if name.lower() in fork_lookup:
        m = fork_lookup[name.lower()]
        return m["fork_url"], m["pinned_commit_sha"]
    for key_path, meta in fork_lookup.items():
        if resolved_key.startswith(key_path + "\\"):
            return meta["fork_url"], meta["pinned_commit_sha"]
    return "", ""


def ingest_toolchain_manifest(db_path: Path, setup_manifest_path: Path) -> dict:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(db_path))
    init_schema(con)
    fork_lookup = load_fork_lookup(con)
    indexed_utc = datetime.datetime.now(datetime.timezone.utc).isoformat()

    manifest_sha, payload = load_manifest(setup_manifest_path)
    con.execute(
        "INSERT OR REPLACE INTO manifest_audits VALUES (?, ?, ?, ?, ?)",
        [
            "toolchain_setup_manifest",
            manifest_sha,
            payload.get("generated_utc", ""),
            str(setup_manifest_path),
            indexed_utc,
        ],
    )

    artifacts_sha = payload.get("artifacts_sha256", {})
    core_artifacts = [
        ("core_cmake_toolchain", "cmake", "sicknasty_toolchain.cmake", payload.get("cmake_toolchain", ""), artifacts_sha.get("cmake_toolchain", "")),
        ("core_vs_props", "msbuild", "SICKnasty_ScriptLibrary.props", payload.get("vs_props_file", ""), artifacts_sha.get("vs_props_file", "")),
        ("core_papyrus_manifest", "papyrus", "papyrus_imports.json", payload.get("papyrus_manifest", ""), artifacts_sha.get("papyrus_manifest", "")),
        ("core_python_pth", "python", "sicknasty_script_library.pth", payload.get("python_pth_file", ""), ""),
        ("core_xmake_repo", "xmake", "sicknasty-local", payload.get("xmake_local_repo", ""), ""),
    ]

    upserted = 0
    verified_count = 0
    mismatch_count = 0
    fork_linked_count = 0

    for bid, eco, name, tpath, exp_sha in core_artifacts:
        if not tpath:
            continue
        p_obj = Path(tpath)
        if p_obj.is_file():
            act_sha = compute_sha256(p_obj)
            is_ok = (not exp_sha) or (act_sha == exp_sha.lower())
        elif p_obj.is_dir():
            act_sha = "directory"
            is_ok = True
        else:
            act_sha = "missing"
            is_ok = False

        fork_url, commit_sha = match_fork_meta(name, tpath, fork_lookup)
        if fork_url:
            fork_linked_count += 1
        if is_ok:
            verified_count += 1
        else:
            mismatch_count += 1

        con.execute(
            "INSERT OR REPLACE INTO toolchain_bindings VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [bid, eco, name, tpath, eco == "cmake", eco == "xmake", exp_sha, act_sha, is_ok, fork_url, commit_sha, indexed_utc],
        )
        upserted += 1

    for repo in payload.get("cpp_repositories", []):
        r_name = repo["name"]
        r_path = repo["path"]
        bid = f"cpp_{r_name.lower()}"
        exists = Path(r_path).is_dir()
        fork_url, commit_sha = match_fork_meta(r_name, r_path, fork_lookup)
        if fork_url:
            fork_linked_count += 1
        con.execute(
            "INSERT OR REPLACE INTO toolchain_bindings VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [
                bid,
                "cpp_library",
                r_name,
                r_path,
                bool(repo.get("has_cmake", False)),
                bool(repo.get("has_xmake", False)),
                "",
                "directory" if exists else "missing",
                exists,
                fork_url,
                commit_sha,
                indexed_utc,
            ],
        )
        upserted += 1
        if exists:
            verified_count += 1
        else:
            mismatch_count += 1

    for py_path in payload.get("python_repositories", []):
        p_obj = Path(py_path)
        bid = f"py_{p_obj.name.lower()}"
        exists = p_obj.is_dir()
        fork_url, commit_sha = match_fork_meta(p_obj.name, py_path, fork_lookup)
        if fork_url:
            fork_linked_count += 1
        con.execute(
            "INSERT OR REPLACE INTO toolchain_bindings VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [
                bid,
                "python_library",
                p_obj.name,
                py_path,
                False,
                False,
                "",
                "directory" if exists else "missing",
                exists,
                fork_url,
                commit_sha,
                indexed_utc,
            ],
        )
        upserted += 1
        if exists:
            verified_count += 1
        else:
            mismatch_count += 1

    for pap_path in payload.get("papyrus_directories", []):
        p_obj = Path(pap_path)
        digest_key = hashlib.sha256(pap_path.lower().encode("utf-8")).hexdigest()[:12]
        bid = f"papyrus_{digest_key}"
        exists = p_obj.is_dir()
        fork_url, commit_sha = match_fork_meta(p_obj.name, pap_path, fork_lookup)
        if fork_url:
            fork_linked_count += 1
        con.execute(
            "INSERT OR REPLACE INTO toolchain_bindings VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [
                bid,
                "papyrus_source",
                p_obj.name,
                pap_path,
                False,
                False,
                "",
                "directory" if exists else "missing",
                exists,
                fork_url,
                commit_sha,
                indexed_utc,
            ],
        )
        upserted += 1
        if exists:
            verified_count += 1
        else:
            mismatch_count += 1

    con.close()
    return {
        "db_path": str(db_path),
        "manifest_sha256": manifest_sha,
        "upserted_bindings": upserted,
        "verified_count": verified_count,
        "mismatch_count": mismatch_count,
        "fork_linked_count": fork_linked_count,
    }


def main() -> None:
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from config.libnasty_paths import get_path

    default_db = str(get_path("duckdb_path", "suite-index.duckdb"))
    default_manifest = str(get_path("script_library", ".") / "toolchain_setup_manifest.json")

    parser = argparse.ArgumentParser(description="Ingest toolchain_setup_manifest.json into suite-index.duckdb and cross-link github_forks.")
    parser.add_argument("--db", default=default_db)
    parser.add_argument("--manifest", default=default_manifest)
    args = parser.parse_args()

    stats = ingest_toolchain_manifest(
        db_path=Path(args.db),
        setup_manifest_path=Path(args.manifest),
    )
    print(f"Indexed {stats['upserted_bindings']} bindings (verified={stats['verified_count']}, fork_linked={stats['fork_linked_count']}, mismatches={stats['mismatch_count']}) -> {stats['db_path']}")
    print(f"Manifest SHA-256: {stats['manifest_sha256']}")


if __name__ == "__main__":
    main()