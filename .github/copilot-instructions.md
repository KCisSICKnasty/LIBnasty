# LIBnasty Copilot Instructions

## Author & Code Standards
- Author credit: `kcissicknasty`
- Enforce a strict zero-comment standard in all authored source files (`.py`, `.ps1`, `.psc`, `.pas`, `.ini`, `.cs`, `.cpp`, `.h`). Do not add inline or block comments (`#`, `;`, `//`, `/* */`, `<# #>`, `{ }`).
- Preserve line-1 shebangs (`#!/usr/bin/env pwsh`, `#!/usr/bin/env python3`), `#requires` directives, and string/here-string literals.

## License Boundaries
- Root and non-`gpl/` folders: **MIT License** (`LICENSE`).
- `gpl/`: **GPL-3.0-only** isolated boundary (xEdit Pascal scripts and Mutagen-linked tools). Do not move GPL-bound code outside `gpl/`.

## Hygiene & Integrity
- Parameterize hardcoded drive paths (`C:\`, `D:\`, `E:\`, `F:\`) via CLI args or environment variables when refactoring scripts.
- Never commit logs, `.pid`, `.bak`, temp files, or `pipeline_live_snapshot.json`.
- Regenerate `MANIFEST.sha256` after adding, removing, or modifying scripts.
- Keep `D:\SICKnasty Suite`, Steam, and MO2 strictly read-only.
