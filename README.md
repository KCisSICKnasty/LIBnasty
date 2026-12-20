# LIBnasty

Script library for Fallout 4 modding, asset pipelines, plugin/BA2 inspection, automated QA, and tooling ops by **kcissicknasty**.

## Layout

- `assets/` — DDS, NIF, BGSM, FUZ, SWF, and CC0 fetcher CLIs
- `plugins/` — ESP/ESL/BA2/VMAD/SEQ/LSTRING utilities
- `papyrus/` — Papyrus batch compiler, dialogue extraction, and remapping helpers
- `qa/` — Suite integrity, xEdit checks, FOMOD validation, release audits, and lint tools
- `native/` — CMake/MSBuild toolchain configs and native C++ helper scripts
- `ops/` — DuckDB backup/index, GitHub fork sync/diff, and manifest verification
- `utilities/` — General reusable helpers
- `config/` — Shared path loader (`libnasty_paths.py`) and local override template (`paths.example.json`)
- `gpl/` — Isolated GPL-3.0-only boundary for Mutagen-linked and xEdit Pascal scripts
- `experimental/` — Project-specific utilities and prototypes

## Noteworthy Scripts

### Assets (`assets/`)
- `assets/cc0_to_fo4_dds.py` — Batch-converts Poly Haven & AmbientCG CC0 PBR textures into Fallout 4 `BC7_UNORM` `_d.dds` and `BC5_UNORM` `_n.dds` / `_s.dds` maps (auto-flips OpenGL normals to DirectX).
- `assets/fetch_cc0_assets.py` — Zero-dependency CLI searcher/downloader for Poly Haven & AmbientCG CC0 assets with automatic SHA-256 + `LICENSE_LEDGER.csv` logging.
- `assets/nif_path_audit.py` — Read-only `.nif` and `.bgsm`/`.bgem` auditor flagging hardcoded drives, forward slashes, `Data\` prefixes, missing targets, and missing `_n`/`_s` maps.
- `assets/dds_fix_mips.py` — Scans DDS trees and regenerates missing mipmaps via `texconv.exe` (configurable via `LIBNASTY_TEXCONV`).
- `assets/nif_parents.py` — Prints shape and node parent hierarchies in a `.nif` via PyNifly (configurable via `LIBNASTY_PYNIFLY`).

### Plugins & Archives (`plugins/`)
- `plugins/esl_formid_audit_agent.py` — Audits ESL plugin flags and FormID ranges for safe light-plugin compliance.
- `plugins/ba2_extract_dx10.py` & `plugins/ba2_seq_patch.py` — BA2 DX10 texture extraction and SEQ patching helpers (configurable via `LIBNASTY_MERGENASTY_SRC`).
- `plugins/esp_summary.py`, `plugins/master_usage.py`, `plugins/seq_audit.py`, `plugins/vmad_dump.py` — Plugin header/master summaries, SEQ audits, and VMAD script property inspection.

### Papyrus (`papyrus/`)
- `papyrus/CustomRemap.py` — Custom Papyrus/identifier remapping helper for Fallout 4 script workflows.

### QA & Validation (`qa/`)
- `qa/Audit-SuiteIntegrity.py` — Binary plugin integrity scanner checking masters, ESL headers, model/script references, and suite-wide consistency.
- `qa/run_xedit_suite_check.py` — Headless sandboxed xEdit validation runner wrapping `KC Check Plugins.pas` with optional DuckDB recording and Mutagen fallback.
- `qa/verify_all_manifests.py` — Verifies SHA-256 `manifest_sha256` envelopes across workspace roots and logs results to DuckDB.
- `qa/release_audit.py` & `qa/release_qc.py` — Automated release packaging and QC checks parameterized via `config/libnasty_paths.py`.
- `qa/Test-FO4Environment.ps1` & `qa/Invoke-SweepBatchAudit.ps1` — Environment health checks and batch sweep auditing.

### Ops, Native & Setup (`ops/`, `native/`, root)
- `ops/organize_f_claude_dirs.py` — Workspace directory organizer wired to `config/libnasty_paths.py`.
- `ops/Install-FO4AgentStack.ps1` & `ops/Install-FO4ExtendedStack100.ps1` — Automated toolchain setup scripts.
- `native/kc_collision.h` — Comment-free shared AE player/actor collision hook header for cross-DLL coordination (e.g., `Necessity` / `FCOMiC`).
- `parse_nexus_permissions.py` & `test_permissions_trigger.ps1` — Nexus permissions sweep parser producing `permissions_manifest.v1.json` plus its dry-run/live verification script.

## Configuration & Companion Repos

- Copy `config/paths.example.json` to `config/paths.json` (gitignored) or set `LIBNASTY_*` environment variables to override local tool/game paths.
- See [FORKS.md](FORKS.md) for cross-links to `CURATEnasty`, `STAGEnasty`, `MERGEnasty`, `Coyote-Tobacco-Chew`, and all 30 customized `core_edit` forks.

## License & Standards

- Core library: **MIT** (`LICENSE`).
- `gpl/` directory: **GPL-3.0-only** isolated boundary (`gpl/LICENSE`).
- Author credit: `kcissicknasty`.
- Code standard: zero inline/block comments across authored scripts (enforced by `.github/workflows/ci.yml`; shebangs, `#requires`, and here-string literals preserved).
- Integrity manifest: `MANIFEST.sha256` (221 tracked entries).
