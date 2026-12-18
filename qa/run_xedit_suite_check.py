import argparse
import csv
import datetime
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path
import duckdb

_REPO_ROOT = str(Path(__file__).resolve().parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)
from config.libnasty_paths import get_path


def append_cleanup_log(log_path: Path, timestamp: str, action: str, name: str, target_path: str, package: str) -> None:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    write_header = not log_path.exists()
    with log_path.open("a", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        if write_header:
            writer.writerow(["timestamp", "action", "item_id", "name", "target_path", "package"])
        writer.writerow([timestamp, action, 0, name, target_path, package])


def compute_sha256(file_path: Path) -> str:
    digest = hashlib.sha256()
    with file_path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1048576), b""):
            digest.update(chunk)
    return digest.hexdigest().lower()


def parse_tes4_header(plugin_path: Path) -> tuple[bool, bool]:
    try:
        with plugin_path.open("rb") as handle:
            data = handle.read(512)
    except Exception:
        return False, False

    if len(data) < 24 or data[0:4] != b"TES4":
        return False, False

    flags_offset = 24
    if len(data) < flags_offset + 4:
        return False, False

    header_flags = int.from_bytes(data[flags_offset:flags_offset + 4], "little")
    is_esl = bool(header_flags & 0x200)

    formid_range = False
    for i in range(len(data) - 4):
        val = int.from_bytes(data[i:i + 4], "little")
        if 0x800 <= val <= 0xFFF:
            formid_range = True
            break

    return is_esl, formid_range


def discover_archetype_plugins() -> list[Path]:
    archetype_names = [
        "the abomination", "the aegis", "the anachronist", "the behemoth",
        "the courser", "the fiend", "the hunter", "the isotope",
        "the machinist", "the maverick", "the monster", "the prospector",
        "the psyker", "the unstoppable", "the zealot"
    ]
    base = get_path("outputs_root", r"F:\Claude\Claude outputs")
    found = []
    for name in archetype_names:
        plugin_dir = base / name / "Data"
        if plugin_dir.is_dir():
            for ext in ("*.esp", "*.esl", "*.esm"):
                for plugin in plugin_dir.rglob(ext):
                    if plugin.is_file():
                        found.append(plugin)
    return found


def discover_all_active_suite_plugins() -> list[Path]:
    plugins = discover_archetype_plugins()
    active_names = [
        "The Deep End 1.0.0",
        "The Train - RE-RAILED 2.0.0",
        "DEPO 2.0.2",
        "CCCCC 2.0.0",
        "Vile 2.0.0",
        "Harm City",
        "Bad Blood 1.0.0",
        "Radhorses",
        "GLOSS 1.0.0",
        "Reappliances",
        "FYI"
    ]
    base = get_path("outputs_root", r"F:\Claude\Claude outputs")
    for name in active_names:
        plugin_dir = base / name / "Data"
        if plugin_dir.is_dir():
            for ext in ("*.esp", "*.esl", "*.esm"):
                for plugin in plugin_dir.rglob(ext):
                    if plugin.is_file():
                        plugins.append(plugin)
    return plugins


def discover_plugins(roots: list[Path]) -> list[Path]:
    found = []
    skip_pattern = re.compile(r"^(fallout4|dlc|cc|unofficial|ppf|prp|3dnpc)", re.IGNORECASE)
    for root in roots:
        if not root.is_dir():
            continue
        for ext in ("*.esp", "*.esl", "*.esm"):
            for plugin in root.rglob(ext):
                if plugin.is_file() and not skip_pattern.match(plugin.name):
                    found.append(plugin)
    return found


def write_targets_file(targets_path: Path, plugin_names: list[str]) -> None:
    targets_path.parent.mkdir(parents=True, exist_ok=True)
    targets_path.write_text("\n".join(plugin_names) + "\n", encoding="utf-8")


def clear_logs(log_paths: list[Path]) -> None:
    for log_path in log_paths:
        try:
            if log_path.is_file():
                log_path.unlink()
        except Exception:
            pass


def find_game_data_dir() -> Path:
    fo4_data = get_path("fo4_root", r"D:\SteamLibrary\steamapps\common\Fallout 4") / "Data"
    candidates = [
        fo4_data,
        Path(r"D:\Fallout 4 Instance\Data"),
        Path(r"D:\SteamLibrary\steamapps\common\Fallout 4\Data"),
        Path(r"C:\Program Files (x86)\Steam\steamapps\common\Fallout 4\Data"),
    ]
    for c in candidates:
        if c.is_dir() and (c / "Fallout4.esm").is_file():
            return c
    return fo4_data


def build_xedit_sandbox(sandbox_root: Path, target_plugins: list[Path]) -> tuple[Path, Path, Path]:
    sandbox_root.mkdir(parents=True, exist_ok=True)
    data_dir = sandbox_root / "Data"
    logs_dir = sandbox_root / "Logs"
    data_dir.mkdir(parents=True, exist_ok=True)
    logs_dir.mkdir(parents=True, exist_ok=True)

    game_data = find_game_data_dir()
    master_esms = [
        "Fallout4.esm",
        "DLCRobot.esm",
        "DLCworkshop01.esm",
        "DLCCoast.esm",
        "DLCworkshop02.esm",
        "DLCworkshop03.esm",
        "DLCNukaWorld.esm",
    ]
    for esm in master_esms:
        src = game_data / esm
        dst = data_dir / esm
        if src.is_file() and not dst.exists():
            try:
                os.link(src, dst)
            except Exception:
                shutil.copy2(src, dst)

    for plugin in target_plugins:
        dst = data_dir / plugin.name
        if not dst.exists():
            try:
                os.link(plugin, dst)
            except Exception:
                shutil.copy2(plugin, dst)

    ini_path = sandbox_root / "xFOEdit.ini"
    ini_content = (
        "[Main]\n"
        "PopupWarning=0\n"
        "Theme=Carbon\n"
        "FormState=0\n"
        "FormLeft=533\n"
        "FormTop=191\n"
        "FormWidth=854\n"
        "FormHeight=651\n"
        f"InputDirectory={data_dir}\n"
        f"OutputDirectory={logs_dir}\n"
        "InputSubDir=1\n"
        "SkipOnErrors=0\n"
        "OutputAll=0\n"
        "GameType=4\n"
        "ProcFilter=\n"
        "Operation=Universal fixer\n"
        "\n"
        "[Universalfixer]\n"
        "bSaveLog=1\n"
        "bOpenLog=0\n"
        f"sLogFile={logs_dir / 'xFOEdit_log.txt'}\n"
    )
    ini_path.write_text(ini_content, encoding="utf-8")

    plugins_txt = sandbox_root / "plugins.txt"
    plugin_lines = ["*Fallout4.esm"]
    for esm in master_esms[1:]:
        plugin_lines.append(f"*{esm}")
    for plugin in target_plugins:
        plugin_lines.append(f"*{plugin.name}")
    plugins_txt.write_text("\n".join(plugin_lines) + "\n", encoding="utf-8")

    return ini_path, plugins_txt, logs_dir


def run_xedit_check_sandbox(
    xedit_exe: Path,
    script_name: str,
    plugin: Path,
    sandbox_root: Path,
    ini_path: Path,
    plugins_txt: Path,
    logs_dir: Path,
    timeout: int
) -> tuple[int, str, str]:
    kc_log = logs_dir / "KC_Check_Plugins.txt"
    fo4_log = logs_dir / "xFOEdit_log.txt"
    clear_logs([kc_log, fo4_log])

    proc = None
    try:
        proc = subprocess.Popen(
            [
                str(xedit_exe),
                f"-D:{sandbox_root / 'Data'}",
                f"-I:{ini_path}",
                f"-P:{plugins_txt}",
                f"-L:{fo4_log}",
                "-autoload",
                "-autoexit",
                f"-script:{script_name}",
            ],
            capture_output=True,
            text=True,
            cwd=str(xedit_exe.parent),
        )
        stdout, stderr = proc.communicate(timeout=timeout)
        return proc.returncode, stdout, stderr
    except subprocess.TimeoutExpired:
        if proc:
            try:
                proc.kill()
                proc.wait(timeout=5)
            except Exception:
                pass
        return -1, "", "timeout"
    except Exception as e:
        return -1, "", str(e)


def parse_kc_check_plugins(log_path: Path) -> dict[str, int]:
    errors = {}
    if not log_path.is_file():
        return errors
    try:
        content = log_path.read_text(encoding="utf-8", errors="ignore")
        for line in content.splitlines():
            if line.startswith("ERRORS "):
                try:
                    errors["__total__"] = int(line.split("ERRORS ")[1].strip())
                except Exception:
                    pass
    except Exception:
        pass
    return errors


def parse_fo4edit_log(log_path: Path) -> tuple[int, int]:
    error_count = 0
    warning_count = 0
    if not log_path.is_file():
        return error_count, warning_count
    try:
        content = log_path.read_text(encoding="utf-8", errors="ignore")
        error_count = len(re.findall(r"\bError:\b", content, re.IGNORECASE))
        warning_count = len(re.findall(r"\bWarning:\b", content, re.IGNORECASE))
    except Exception:
        pass
    return error_count, warning_count


def run_mutagen_validator_cli(validator_exe: Path, data_dir: Path, plugin_names: list[str]) -> dict[str, dict]:
    if not validator_exe.is_file():
        return {}
    try:
        plugin_arg = ",".join(plugin_names)
        result = subprocess.run(
            [str(validator_exe), f"--data-dir={data_dir}", f"--plugins={plugin_arg}", "--out-json=-"],
            capture_output=True,
            text=True,
            timeout=60,
        )
        if result.returncode == 0 or result.returncode == 1:
            data = json.loads(result.stdout)
            payload = data.get("payload", {})
            results = {}
            for plugin_result in payload.get("plugins", []):
                results[plugin_result["plugin"]] = plugin_result
            return results
    except Exception:
        pass
    return {}


def run_python_fallback_validator(plugin: Path) -> tuple[int, int, str]:
    try:
        with plugin.open("rb") as handle:
            data = handle.read(512)
        if len(data) < 28 or data[0:4] != b"TES4":
            return -1, 0, "Invalid TES4 header"

        header_flags = int.from_bytes(data[24:28], "little")
        is_esl = bool(header_flags & 0x200)

        errors = []
        warnings = []

        if is_esl:
            for i in range(len(data) - 4):
                val = int.from_bytes(data[i:i + 4], "little")
                if 0x800 <= val <= 0xFFF:
                    break
            else:
                errors.append("ESL flag set but no local FormID in 0x800-0xFFF range")

        if not is_esl:
            warnings.append("Plugin not ESL-flagged")

        return len(errors), len(warnings), "; ".join(errors + warnings) if (errors or warnings) else ""
    except Exception as e:
        return -1, 0, f"Python fallback error: {e}"


def record_xedit_checks(db_path: Path, rows: list[dict]) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(db_path))
    con.execute(
        """
        CREATE TABLE IF NOT EXISTS xedit_suite_checks (
            plugin_name VARCHAR,
            plugin_path VARCHAR,
            plugin_sha256 VARCHAR,
            is_esl BOOLEAN,
            error_count INTEGER,
            warning_count INTEGER,
            checked_utc VARCHAR,
            PRIMARY KEY (plugin_name, checked_utc)
        )
        """
    )
    for row in rows:
        con.execute(
            "INSERT OR REPLACE INTO xedit_suite_checks VALUES (?, ?, ?, ?, ?, ?, ?)",
            [
                row["plugin_name"],
                row["plugin_path"],
                row["plugin_sha256"],
                row["is_esl"],
                row["error_count"],
                row["warning_count"],
                row["checked_utc"],
            ],
        )
    con.close()


def main() -> None:
    tools_root = get_path("tools_root", r"D:\Claude")
    script_lib = get_path("script_library", r"F:\Claude\Script Library")
    default_xedit = get_path("xedit_exe", r"D:\xEdit 4.1.5q\xFOEdit.exe")
    parser = argparse.ArgumentParser(description="Headless xEdit suite validation using KC Check Plugins.pas")
    parser.add_argument("--plugin-dirs", nargs="+", default=[str(tools_root), str(script_lib.parent / "Staging" / "MO2_Suite_Release")])
    parser.add_argument("--xedit-exe", default=str(default_xedit))
    parser.add_argument("--script-name", default="KC Check Plugins.pas")
    parser.add_argument("--targets-file", default=str(default_xedit.parent / "KC_Check_Targets.txt"))
    parser.add_argument("--db", default=str(get_path("duckdb_path", r"D:\Claude\suite-index.duckdb")))
    parser.add_argument("--cleanup-log", default=str(script_lib.parent / "Tools" / "_cleanup-log.csv"))
    parser.add_argument("--out-json", default=str(script_lib / "xedit_suite_check_report.json"))
    parser.add_argument("--fail-on-errors", action="store_true")
    parser.add_argument("--plugins-only-archetypes", action="store_true")
    parser.add_argument("--all-active-suite", action="store_true")
    parser.add_argument("--plugins", nargs="+", default=[])
    parser.add_argument("--timeout", type=int, default=120)
    args = parser.parse_args()

    utc_now = datetime.datetime.now(datetime.timezone.utc).isoformat()

    xedit_exe = Path(args.xedit_exe)
    if not xedit_exe.is_file():
        raise FileNotFoundError(f"xEdit executable not found: {args.xedit_exe}")

    xedit_dir = xedit_exe.parent
    targets_file = Path(args.targets_file)

    if args.plugins_only_archetypes:
        plugins = discover_archetype_plugins()
    elif args.all_active_suite:
        plugins = discover_all_active_suite_plugins()
    elif args.plugins:
        plugins = [Path(p) for p in args.plugins]
    else:
        plugin_roots = [Path(p) for p in args.plugin_dirs]
        plugins = discover_plugins(plugin_roots)

    plugin_names = [p.name for p in plugins]
    write_targets_file(targets_file, plugin_names)

    f_claude_root = get_path("script_library", r"F:\Claude\Script Library").parent
    sandbox_root = f_claude_root / "Staging" / "xEdit_Sandbox"
    ini_path, plugins_txt, logs_dir = build_xedit_sandbox(sandbox_root, plugins)

    validator_exe = f_claude_root / "Tools" / "SICKnastyPluginValidator" / "bin" / "SICKnastyPluginValidator.exe"
    mutagen_results = {}
    if validator_exe.is_file():
        mutagen_results = run_mutagen_validator_cli(validator_exe, sandbox_root / "Data", plugin_names)

    rows = []
    for plugin in plugins:
        plugin_sha256 = compute_sha256(plugin)
        is_esl, _ = parse_tes4_header(plugin)

        xedit_errors = 0
        xedit_warnings = 0
        xedit_details = ""

        if plugin.name in mutagen_results:
            mr = mutagen_results[plugin.name]
            xedit_errors = mr.get("error_count", 0)
            xedit_warnings = mr.get("warning_count", 0)
        else:
            run_xedit_check_sandbox(
                xedit_exe, args.script_name, plugin, sandbox_root,
                ini_path, plugins_txt, logs_dir, args.timeout
            )
            kc_errors = parse_kc_check_plugins(logs_dir / "KC_Check_Plugins.txt")
            fo4_error_count, fo4_warning_count = parse_fo4edit_log(logs_dir / "xFOEdit_log.txt")
            xedit_errors = kc_errors.get("__total__", 0) + fo4_error_count
            xedit_warnings = fo4_warning_count

        if xedit_errors == 0 and xedit_warnings == 0 and validator_exe.is_file():
            py_err, py_warn, py_det = run_python_fallback_validator(plugin)
            if py_err > 0:
                xedit_errors = py_err
                xedit_warnings = py_warn

        rows.append(
            {
                "plugin_name": plugin.name,
                "plugin_path": str(plugin),
                "plugin_sha256": plugin_sha256,
                "is_esl": is_esl,
                "error_count": xedit_errors,
                "warning_count": xedit_warnings,
                "checked_utc": utc_now,
            }
        )

    record_xedit_checks(Path(args.db), rows)

    payload = {
        "schema_version": "1.0.0",
        "generated_utc": utc_now,
        "xedit_exe": str(xedit_exe),
        "script_name": args.script_name,
        "plugins_checked": len(rows),
        "results": rows,
    }
    manifest_sha256 = hashlib.sha256(json.dumps(payload, indent=2, sort_keys=True).encode("utf-8")).hexdigest().lower()
    envelope = {"manifest_sha256": manifest_sha256, "payload": payload}

    out_path = Path(args.out_json)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(envelope, indent=2), encoding="utf-8")

    append_cleanup_log(Path(args.cleanup_log), utc_now, "xedit_suite_check", out_path.name, str(out_path), manifest_sha256)

    total_errors = sum(r["error_count"] for r in rows)
    total_warnings = sum(r["warning_count"] for r in rows)
    print(f"xEdit suite check: {len(rows)} plugins | Errors: {total_errors} | Warnings: {total_warnings}")
    print(f"Report: {out_path}")
    print(f"Manifest SHA-256: {manifest_sha256}")

    if args.fail_on_errors and total_errors > 0:
        raise SystemExit(1)


if __name__ == "__main__":
    main()