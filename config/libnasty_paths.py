import json
import os
from pathlib import Path

ENV_MAP = {
    "fo4_root": "LIBNASTY_FO4_ROOT",
    "mo2_root": "LIBNASTY_MO2_ROOT",
    "tools_root": "LIBNASTY_TOOLS_ROOT",
    "script_library": "LIBNASTY_SCRIPT_LIBRARY",
    "outputs_root": "LIBNASTY_OUTPUTS_ROOT",
    "duckdb_path": "LIBNASTY_DUCKDB",
    "papyrus_compiler": "LIBNASTY_PAPYRUS_COMPILER",
    "xedit_exe": "LIBNASTY_XEDIT",
}

CONFIG_DIR = Path(__file__).resolve().parent
LOCAL_CONFIG = CONFIG_DIR / "paths.json"
EXAMPLE_CONFIG = CONFIG_DIR / "paths.example.json"


def load_defaults() -> dict[str, str]:
    for candidate in (LOCAL_CONFIG, EXAMPLE_CONFIG):
        if candidate.is_file():
            data = json.loads(candidate.read_text(encoding="utf-8"))
            defaults = data.get("defaults", {})
            if isinstance(defaults, dict):
                return {str(k): str(v) for k, v in defaults.items()}
    return {}


def get_path(key: str, fallback: str = "") -> Path:
    env_name = ENV_MAP.get(key)
    if env_name:
        env_val = os.environ.get(env_name, "").strip()
        if env_val:
            return Path(env_val)
    defaults = load_defaults()
    cfg_val = defaults.get(key, "").strip()
    if cfg_val:
        return Path(cfg_val)
    if fallback:
        return Path(fallback)
    raise KeyError(f"Missing LIBnasty path setting for '{key}'. Set {env_name or key} or config/paths.json.")
