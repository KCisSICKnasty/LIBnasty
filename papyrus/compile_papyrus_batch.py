import argparse
import csv
import datetime
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
import duckdb

_REPO_ROOT = str(Path(__file__).resolve().parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)
from config.libnasty_paths import get_path


def compute_sha256(file_path: Path) -> str:
    digest = hashlib.sha256()
    with file_path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1048576), b""):
            digest.update(chunk)
    return digest.hexdigest().lower()


def append_cleanup_log(log_path: Path, timestamp: str, project: str, target_path: Path, backup_path: str) -> None:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    write_header = not log_path.exists()
    with log_path.open("a", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        if write_header:
            writer.writerow(["timestamp", "action", "item_id", "name", "target_path", "package"])
        writer.writerow([timestamp, "papyrus_compile", 0, project, str(target_path), backup_path])


def find_compiler() -> Path:
    explicit = os.environ.get("LIBNASTY_PAPYRUS_COMPILER", "").strip()
    if explicit:
        exe = Path(explicit)
        if exe.is_file():
            return exe
    configured = get_path("papyrus_compiler", "")
    if str(configured) and configured.is_file():
        return configured
    candidate_dirs = [get_path("tools_root", ".")]
    fo4_root = get_path("fo4_root", "")
    if str(fo4_root):
        candidate_dirs.append(fo4_root / "Papyrus Compiler")
    for env_key in ("ProgramFiles(x86)", "ProgramFiles"):
        pf = os.environ.get(env_key, "")
        if pf:
            candidate_dirs.append(Path(pf) / "Steam" / "steamapps" / "common" / "Fallout 4" / "Papyrus Compiler")
    for d in candidate_dirs:
        exe = d / "PapyrusCompiler.exe"
        if exe.is_file():
            return exe
    which_exe = shutil.which("PapyrusCompiler.exe")
    if which_exe:
        return Path(which_exe)
    raise FileNotFoundError("PapyrusCompiler.exe not found; set LIBNASTY_PAPYRUS_COMPILER or configure papyrus_compiler")


def find_vanilla_script_paths() -> list[Path]:
    base_paths = []
    fo4_root = get_path("fo4_root", "")
    if str(fo4_root):
        base_paths.append(fo4_root / "Data" / "Scripts" / "Source")
    for env_key in ("ProgramFiles(x86)", "ProgramFiles"):
        pf = os.environ.get(env_key, "")
        if pf:
            base_paths.append(Path(pf) / "Steam" / "steamapps" / "common" / "Fallout 4" / "Data" / "Scripts" / "Source")
    return [p for p in base_paths if p.is_dir()]


def load_papyrus_imports(imports_path: Path) -> list[Path]:
    if not imports_path.is_file():
        return []
    raw = json.loads(imports_path.read_text(encoding="utf-8-sig"))
    paths = raw.get("import_paths", [])
    result = []
    for p_str in paths:
        p = Path(p_str)
        if p.is_dir():
            result.append(p)
    return result


def init_papyrus_db(db_path: Path) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(db_path))
    con.execute(
        """
        CREATE TABLE IF NOT EXISTS papyrus_compilations (
            compilation_id VARCHAR PRIMARY KEY,
            project_name VARCHAR,
            source_dir VARCHAR,
            output_dir VARCHAR,
            compiler_path VARCHAR,
            flags VARCHAR,
            import_paths VARCHAR,
            file_count INTEGER,
            success_count INTEGER,
            failure_count INTEGER,
            duration_sec DOUBLE,
            manifest_sha256 VARCHAR,
            executed_utc VARCHAR
        )
        """
    )
    con.close()


def log_compilation(db_path: Path, record: dict) -> None:
    con = duckdb.connect(str(db_path))
    con.execute(
        "INSERT OR REPLACE INTO papyrus_compilations VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        [
            record["compilation_id"],
            record["project_name"],
            record["source_dir"],
            record["output_dir"],
            record["compiler_path"],
            record["flags"],
            record["import_paths"],
            record["file_count"],
            record["success_count"],
            record["failure_count"],
            record["duration_sec"],
            record["manifest_sha256"],
            record["executed_utc"],
        ],
    )
    con.close()


def compile_papyrus_batch(
    project: str,
    source_dir: Path,
    output_dir: Path,
    compiler_path: Path,
    flags_file: str,
    import_paths: list[Path],
    cleanup_log: Path,
    db_path: Path,
) -> dict:
    utc_start = datetime.datetime.now(datetime.timezone.utc)
    output_dir.mkdir(parents=True, exist_ok=True)

    psc_files = list(source_dir.rglob("*.psc"))
    if not psc_files:
        return {
            "compilation_id": f"{project}_{utc_start.strftime('%Y%m%dT%H%M%SZ')}",
            "project_name": project,
            "source_dir": str(source_dir),
            "output_dir": str(output_dir),
            "compiler_path": str(compiler_path),
            "flags": flags_file,
            "import_paths": ";".join(str(p) for p in import_paths),
            "file_count": 0,
            "success_count": 0,
            "failure_count": 0,
            "duration_sec": 0.0,
            "manifest_sha256": "",
            "executed_utc": utc_start.isoformat(),
        }

    unique_imports = []
    seen = set()
    project_import = source_dir.parent.parent / "Scripts" / "Source" / "User"
    if project_import.is_dir():
        unique_imports.append(project_import)
        seen.add(str(project_import))

    vanilla_paths = find_vanilla_script_paths()
    for vp in vanilla_paths:
        if str(vp) not in seen:
            unique_imports.append(vp)
            seen.add(str(vp))

    for ip in import_paths:
        if str(ip) not in seen:
            unique_imports.append(ip)
            seen.add(str(ip))

    import_str = ";".join(str(p) for p in unique_imports)

    all_output_pex = []
    success = 0
    failure = 0

    for psc in psc_files:
        rel = psc.relative_to(source_dir)
        out_pex = output_dir / rel.with_suffix(".pex")
        out_pex.parent.mkdir(parents=True, exist_ok=True)

        cmd = [
            str(compiler_path),
            f"-i={import_str}",
            f"-o={out_pex}",
            f"-f={flags_file}",
            str(psc),
        ]

        proc = subprocess.run(cmd, capture_output=True, text=True)
        if proc.returncode == 0 and out_pex.is_file():
            all_output_pex.append({"file": str(out_pex), "sha256": compute_sha256(out_pex)})
            success += 1
        else:
            failure += 1

    utc_end = datetime.datetime.now(datetime.timezone.utc)
    duration = round((utc_end - utc_start).total_seconds(), 4)

    payload = {
        "schema_version": "1.0.0",
        "compilation_id": f"{project}_{utc_start.strftime('%Y%m%dT%H%M%SZ')}",
        "generated_utc": utc_end.isoformat(),
        "project_name": project,
        "source_dir": str(source_dir),
        "output_dir": str(output_dir),
        "compiler_path": str(compiler_path),
        "flags_file": flags_file,
        "import_paths": import_str,
        "file_count": len(psc_files),
        "success_count": success,
        "failure_count": failure,
        "duration_sec": duration,
        "outputs": all_output_pex,
    }
    manifest_sha256 = hashlib.sha256(json.dumps(payload, indent=2, sort_keys=True).encode("utf-8")).hexdigest().lower()
    envelope = {"manifest_sha256": manifest_sha256, "payload": payload}

    manifest_file = output_dir.parent / f"papyrus_build_{project}_{utc_start.strftime('%Y%m%dT%H%M%SZ')}.json"
    manifest_file.write_text(json.dumps(envelope, indent=2), encoding="utf-8")

    record = {
        "compilation_id": payload["compilation_id"],
        "project_name": project,
        "source_dir": str(source_dir),
        "output_dir": str(output_dir),
        "compiler_path": str(compiler_path),
        "flags": flags_file,
        "import_paths": import_str,
        "file_count": len(psc_files),
        "success_count": success,
        "failure_count": failure,
        "duration_sec": duration,
        "manifest_sha256": manifest_sha256,
        "executed_utc": utc_start.isoformat(),
    }
    log_compilation(db_path, record)

    return envelope


def main() -> None:
    parser = argparse.ArgumentParser(description="Batch compile Papyrus .psc files using PapyrusCompiler.exe with imports from papyrus_imports.json.")
    parser.add_argument("--project", required=True)
    parser.add_argument("--source-dir", required=True)
    parser.add_argument("--output-dir", default="")
    parser.add_argument("--compiler", default="")
    parser.add_argument("--flags", default=r"Institute_Papyrus_Flags.flg")
    parser.add_argument("--cleanup-log", default=str(get_path("tools_root", ".") / "_cleanup-log.csv"))
    parser.add_argument("--db", default=str(get_path("duckdb_path", "suite-index.duckdb")))
    args = parser.parse_args()

    source_dir = Path(args.source_dir)
    if not source_dir.is_dir():
        raise FileNotFoundError(f"Source directory not found: {source_dir}")

    if args.output_dir:
        output_dir = Path(args.output_dir)
    else:
        output_dir = get_path("outputs_root", ".") / "Staging" / f"MO2_{args.project}" / "Scripts"

    if args.compiler:
        compiler_path = Path(args.compiler)
    else:
        compiler_path = find_compiler()

    flags_file = args.flags
    if not Path(flags_file).is_file():
        candidate = get_path("tools_root", ".") / flags_file
        if candidate.is_file():
            flags_file = str(candidate)

    cleanup_log = Path(args.cleanup_log)
    db_path = Path(args.db)
    init_papyrus_db(db_path)

    imports_path = get_path("script_lib", ".") / "papyrus_imports.json"
    import_paths = load_papyrus_imports(imports_path)

    envelope = compile_papyrus_batch(
        project=args.project,
        source_dir=source_dir,
        output_dir=output_dir,
        compiler_path=compiler_path,
        flags_file=flags_file,
        import_paths=import_paths,
        cleanup_log=cleanup_log,
        db_path=db_path,
    )

    payload = envelope["payload"]
    print(f"Papyrus compilation {payload['compilation_id']}: {payload['success_count']}/{payload['file_count']} succeeded -> {payload['output_dir']}")
    print(f"Manifest SHA-256: {envelope['manifest_sha256']}")
    if payload["failure_count"] > 0:
        sys.exit(1)


if __name__ == "__main__":
    main()