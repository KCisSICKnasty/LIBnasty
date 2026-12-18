import json, sys
from pathlib import Path
_REPO_ROOT = str(Path(__file__).resolve().parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)
from config.libnasty_paths import get_path
CATALOG_PATH = get_path('script_library', '.') / 'catalog.json'

with open(CATALOG_PATH, 'r', encoding='utf-8-sig') as f:
    data = json.load(f)

new_entries = [
    {
        "id": "robin-ai-code-review",
        "status": "reference-only",
        "name": "Robin AI Code Review Assistant",
        "category": "AI development tool",
        "language": "Python",
        "author": "tech-owl",
        "license": "MIT",
        "permission_basis": "GitHub repository https://github.com/tech-owl/robin with MIT license. Public open-source project.",
        "upstream_repository": "https://github.com/tech-owl/robin",
        "distribution_notes": "Reference only; not a Fallout 4 modding resource. MIT license permits reuse with attribution.",
        "description": "Robin AI Code Review Assistant - AI development tool (Python) by tech-owl, MIT",
        "use_for": "reference as AI code review tool (status reference-only, follow MIT license)"
    },
    {
        "id": "pockobots-android-bots",
        "status": "reference-only",
        "name": "PockoBots Android Automation",
        "category": "AI development tool",
        "language": "Kotlin",
        "author": "PockoBots",
        "license": "Apache-2.0",
        "permission_basis": "GitHub repository https://github.com/PockoBots/PockoBots with Apache-2.0 license. Public open-source project.",
        "upstream_repository": "https://github.com/PockoBots/PockoBots",
        "distribution_notes": "Reference only; not a Fallout 4 modding resource. Apache-2.0 license permits reuse with attribution.",
        "description": "PockoBots Android Automation - AI development tool (Kotlin) by PockoBots, Apache-2.0",
        "use_for": "reference as Android automation framework (status reference-only, follow Apache-2.0 license)"
    },
    {
        "id": "nib-terminal-agent",
        "status": "reference-only",
        "name": "Nib Terminal AI Agent",
        "category": "AI development tool",
        "language": "Go",
        "author": "askram",
        "license": "MIT",
        "permission_basis": "GitHub repository https://github.com/askram/nib with MIT license. Public open-source project.",
        "upstream_repository": "https://github.com/askram/nib",
        "distribution_notes": "Reference only; not a Fallout 4 modding resource. MIT license permits reuse with attribution.",
        "description": "Nib Terminal AI Agent - AI development tool (Go) by askram, MIT",
        "use_for": "reference as terminal-based AI agent (status reference-only, follow MIT license)"
    },
    {
        "id": "wavefunction-coding-agent",
        "status": "reference-only",
        "name": "Wavefunction Coding Agent",
        "category": "AI development tool",
        "language": "Rust/TypeScript/Python",
        "author": "stoyan-stoyanov",
        "license": "MIT",
        "permission_basis": "GitHub repository https://github.com/stoyan-stoyanov/wavefunction with MIT license. Public open-source project.",
        "upstream_repository": "https://github.com/stoyan-stoyanov/wavefunction",
        "distribution_notes": "Reference only; not a Fallout 4 modding resource. MIT license permits reuse with attribution.",
        "description": "Wavefunction Coding Agent - AI development tool (Rust/TypeScript/Python) by stoyan-stoyanov, MIT",
        "use_for": "reference as desktop coding agent with parallel work support (status reference-only, follow MIT license)"
    },
    {
        "id": "oxideterm-ssh-client",
        "status": "reference-only",
        "name": "OxideTerm SSH Client",
        "category": "AI development tool / Terminal",
        "language": "Rust",
        "author": "AnalyseDeCircuit",
        "license": "GPL-3.0-only",
        "permission_basis": "GitHub repository https://github.com/AnalyseDeCircuit/oxideterm with GPL-3.0-only license. Public open-source project.",
        "upstream_repository": "https://github.com/AnalyseDeCircuit/oxideterm",
        "distribution_notes": "Reference only; not a Fallout 4 modding resource. GPL-3.0 requires source distribution with any derivative works.",
        "description": "OxideTerm SSH Client - Native SSH/Mosh/SFTP/Docker/Serial/RDP terminal with built-in IDE & AI/MCP (Rust) by AnalyseDeCircuit, GPL-3.0",
        "use_for": "reference as AI-enabled terminal/SSH client with MCP support (status reference-only, follow GPL-3.0 license)"
    },
    {
        "id": "n8n-workflow-automation",
        "status": "reference-only",
        "name": "n8n Workflow Automation Platform",
        "category": "AI development tool / Workflow automation",
        "language": "TypeScript",
        "author": "n8n-io",
        "license": "Sustainable Use License (fair-code)",
        "permission_basis": "GitHub repository https://github.com/n8n-io/n8n with Sustainable Use License. Public open-source project with fair-code model.",
        "upstream_repository": "https://github.com/n8n-io/n8n",
        "distribution_notes": "Reference only; not a Fallout 4 modding resource. Fair-code license allows self-hosting and extension but restricts commercial SaaS use.",
        "description": "n8n Workflow Automation - Fair-code AI workflow platform with 1500+ integrations (TypeScript) by n8n-io, Sustainable Use License",
        "use_for": "reference as workflow automation platform with native AI/MCP support (status reference-only, follow Sustainable Use License)"
    },
    {
        "id": "loupe-ai-website-builder",
        "status": "reference-only",
        "name": "Loupe AI Website Builder",
        "category": "AI development tool / Web design",
        "language": "TypeScript/Electron",
        "author": "winchxyz",
        "license": "MIT",
        "permission_basis": "GitHub repository https://github.com/winchxyz/loupe with MIT license. Public open-source project.",
        "upstream_repository": "https://github.com/winchxyz/loupe",
        "distribution_notes": "Reference only; not a Fallout 4 modding resource. MIT license permits reuse with attribution.",
        "description": "Loupe AI Website Builder - Local Windows AI web design studio with live render verification (TypeScript/Electron) by winchxyz, MIT",
        "use_for": "reference as AI website builder with BYOK model support (status reference-only, follow MIT license)"
    }
]

data['entries'].extend(new_entries)

with open(CATALOG_PATH, 'w', encoding='utf-8') as f:
    json.dump(data, f, indent=4, ensure_ascii=False)

print('Done - added', len(new_entries), 'entries')