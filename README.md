# LIBnasty

Script library for Fallout 4 modding, asset pipelines, plugin/BA2 inspection, automated QA, and tooling ops by **kcissicknasty**.

## Layout

- `assets/` — DDS, NIF, BGSM, FUZ, SWF, and CC0 fetcher CLIs (16 scripts)
- `plugins/` — ESP/ESL/BA2/VMAD/SEQ/LSTRING utilities (45 scripts)
- `papyrus/` — Papyrus batch compiler, dialogue extraction, and remapping helpers (3 scripts)
- `qa/` — Suite integrity, xEdit checks, FOMOD validation, release audits, and lint tools (36 scripts)
- `native/` — CMake/MSBuild toolchain configs and native C++ helper scripts (2 scripts)
- `ops/` — DuckDB backup/index, GitHub fork sync/diff, and manifest verification (28 scripts)
- `utilities/` — General reusable helpers (70 scripts)
- `gpl/` — Isolated GPL-3.0-bound scripts (1 script initially; Mutagen-linked and xEdit Pascal scripts)
- `experimental/` — Reserved for prototypes and project-specific tools

## License & Standards

- Core library: **MIT** (`LICENSE`).
- `gpl/` directory: **GPL-3.0-only** isolated boundary.
- Author credit: `kcissicknasty`.
- Code standard: zero inline/block comments across authored scripts (see `LIBnasty-plan.json` for 19 Tier 1 scripts flagged for comment cleanup before first push).
- Integrity manifest: `MANIFEST.sha256` (201 staged Tier 1 scripts).
