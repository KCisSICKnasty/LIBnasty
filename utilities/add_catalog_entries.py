import json, sys
from pathlib import Path
_REPO_ROOT = str(Path(__file__).resolve().parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)
from config.libnasty_paths import get_path
CATALOG_PATH = get_path('script_library', '.') / 'catalog.json'

with open(CATALOG_PATH, 'r', encoding='utf-8') as f:
    catalog = json.load(f)

new_entries = [
    {
        "id": "gpt-engineer-antonosika",
        "status": "reference-only",
        "name": "gpt-engineer",
        "category": "AI coding agent / code generation CLI",
        "language": "Python",
        "author": "Anton Osika",
        "license": "MIT",
        "permission_basis": "GitHub repo LICENSE MIT verified; public repo archived April 2026.",
        "upstream_repository": "https://github.com/AntonOsika/gpt-engineer",
        "upstream_commit": "main",
        "description": "gpt-engineer - AI coding agent / code generation CLI (Python) by Anton Osika, MIT (archived)",
        "use_for": "reuse as AI coding agent / code generation CLI in Suite mods (status reference-only, follow its license)"
    },
    {
        "id": "smol-ai-developer",
        "status": "reference-only",
        "name": "smol developer",
        "category": "AI junior developer agent library",
        "language": "Python",
        "author": "smol-ai (swyxio)",
        "license": "MIT",
        "permission_basis": "GitHub repo LICENSE MIT verified; public repo.",
        "upstream_repository": "https://github.com/smol-ai/developer",
        "upstream_commit": "main",
        "description": "smol developer - AI junior developer agent library (Python) by smol-ai, MIT",
        "use_for": "reuse as AI junior developer agent library in Suite mods (status reference-only, follow its license)"
    },
    {
        "id": "sweepai-sweep",
        "status": "reference-only",
        "name": "Sweep",
        "category": "AI coding assistant for GitHub / JetBrains",
        "language": "Python / TypeScript",
        "author": "sweepai (Kevin Lu, William Zeng, Martin Ye)",
        "license": "Other (see LICENSE file)",
        "permission_basis": "GitHub repo LICENSE file present; public repo.",
        "upstream_repository": "https://github.com/sweepai/sweep",
        "upstream_commit": "main",
        "description": "Sweep - AI coding assistant for GitHub / JetBrains (Python / TypeScript) by sweepai, Other license",
        "use_for": "reuse as AI coding assistant in Suite mods (status reference-only, follow its license)"
    },
    {
        "id": "pr-agent-the-pr-agent",
        "status": "reference-only",
        "name": "PR-Agent",
        "category": "AI code review agent / PR reviewer",
        "language": "Python",
        "author": "The-PR-Agent (community, originally Qodo)",
        "license": "MIT (transitioning to Apache-2.0)",
        "permission_basis": "GitHub repo LICENSE MIT/Apache-2.0 verified; public repo, community-owned.",
        "upstream_repository": "https://github.com/The-PR-Agent/pr-agent",
        "upstream_commit": "main",
        "description": "PR-Agent - AI code review agent / PR reviewer (Python) by The-PR-Agent, MIT/Apache-2.0",
        "use_for": "reuse as AI code review agent in Suite mods (status reference-only, follow its license)"
    },
    {
        "id": "voideditor-void",
        "status": "reference-only",
        "name": "Void",
        "category": "Open-source AI code editor (VS Code fork)",
        "language": "TypeScript",
        "author": "voideditor (andrewpareles)",
        "license": "Apache-2.0",
        "permission_basis": "GitHub repo LICENSE Apache-2.0 verified; public repo archived June 2026.",
        "upstream_repository": "https://github.com/voideditor/void",
        "upstream_commit": "main",
        "description": "Void - Open-source AI code editor (VS Code fork) (TypeScript) by voideditor, Apache-2.0 (archived)",
        "use_for": "reuse as AI code editor reference in Suite mods (status reference-only, follow its license)"
    },
    {
        "id": "trypear-pearai-app",
        "status": "reference-only",
        "name": "PearAI",
        "category": "Open-source AI code editor (VS Code fork)",
        "language": "TypeScript",
        "author": "trypear (PearAI team)",
        "license": "MIT",
        "permission_basis": "GitHub repo LICENSE MIT verified; public repo, fork of VS Code.",
        "upstream_repository": "https://github.com/trypear/pearai-app",
        "upstream_commit": "main",
        "description": "PearAI - Open-source AI code editor (VS Code fork) (TypeScript) by trypear, MIT",
        "use_for": "reuse as AI code editor reference in Suite mods (status reference-only, follow its license)"
    },
    {
        "id": "meltylabs-melty",
        "status": "reference-only",
        "name": "Melty",
        "category": "AI code editor (chat-first, git-commit per message)",
        "language": "TypeScript",
        "author": "meltylabs (Charlie, Jackson)",
        "license": "MIT",
        "permission_basis": "GitHub repo LICENSE MIT verified; public repo.",
        "upstream_repository": "https://github.com/meltylabs/melty",
        "upstream_commit": "main",
        "description": "Melty - AI code editor (chat-first, git-commit per message) (TypeScript) by meltylabs, MIT",
        "use_for": "reuse as AI code editor reference in Suite mods (status reference-only, follow its license)"
    }
]

catalog["entries"].extend(new_entries)

with open(CATALOG_PATH, 'w', encoding='utf-8') as f:
    json.dump(catalog, f, indent=4, ensure_ascii=False)

print(f"Added {len(new_entries)} new entries. Total entries: {len(catalog['entries'])}")