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
        "id": "9router-decolua",
        "status": "reference-only",
        "name": "9Router",
        "category": "AI coding gateway / router",
        "language": "TypeScript / JavaScript",
        "author": "decolua",
        "upstream_repository": "https://github.com/decolua/9router",
        "license": "MIT",
        "permission_basis": "GitHub repo MIT license verified; public repo with 33.3k stars.",
        "description": "9Router - AI coding gateway / router (TypeScript / JavaScript) by decolua, MIT",
        "use_for": "reuse as AI coding gateway / router in Suite mods (status reference-only, follow its license)"
    },
    {
        "id": "cliproxyapi-router-for-me",
        "status": "reference-only",
        "name": "CLIProxyAPI",
        "category": "AI coding proxy / gateway",
        "language": "Go",
        "author": "router-for-me",
        "upstream_repository": "https://github.com/router-for-me/CLIProxyAPI",
        "license": "MIT",
        "permission_basis": "GitHub repo MIT license verified; public repo with 60k stars.",
        "description": "CLIProxyAPI - AI coding proxy / gateway (Go) by router-for-me, MIT",
        "use_for": "reuse as AI coding proxy / gateway in Suite mods (status reference-only, follow its license)"
    },
    {
        "id": "deepseek-reasonix-esengine",
        "status": "reference-only",
        "name": "DeepSeek Reasonix",
        "category": "AI coding agent",
        "language": "TypeScript / Go",
        "author": "esengine",
        "upstream_repository": "https://github.com/esengine/DeepSeek-Reasonix",
        "license": "MIT",
        "permission_basis": "GitHub repo MIT license verified; public repo, archived as of 2026-11-12.",
        "description": "DeepSeek Reasonix - AI coding agent (TypeScript / Go) by esengine, MIT (archived)",
        "use_for": "reuse as AI coding agent in Suite mods (status reference-only, follow its license)"
    },
    {
        "id": "pi-earendil-works",
        "status": "reference-only",
        "name": "Pi",
        "category": "AI agent toolkit / harness",
        "language": "TypeScript",
        "author": "earendil-works",
        "upstream_repository": "https://github.com/earendil-works/pi",
        "license": "MIT",
        "permission_basis": "GitHub repo MIT license verified; public repo with 126k stars.",
        "description": "Pi - AI agent toolkit / harness (TypeScript) by earendil-works, MIT",
        "use_for": "reuse as AI agent toolkit / harness in Suite mods (status reference-only, follow its license)"
    },
    {
        "id": "cline-cline",
        "status": "reference-only",
        "name": "Cline",
        "category": "AI coding agent / IDE extension",
        "language": "TypeScript",
        "author": "cline",
        "upstream_repository": "https://github.com/cline/cline",
        "license": "Apache-2.0",
        "permission_basis": "GitHub repo Apache-2.0 license verified; public repo with 72.1k stars.",
        "description": "Cline - AI coding agent / IDE extension (TypeScript) by cline, Apache-2.0",
        "use_for": "reuse as AI coding agent / IDE extension in Suite mods (status reference-only, follow its license)"
    },
    {
        "id": "opencode-opencode-ai",
        "status": "reference-only",
        "name": "OpenCode (archived)",
        "category": "AI coding agent / terminal",
        "language": "Go",
        "author": "opencode-ai",
        "upstream_repository": "https://github.com/opencode-ai/opencode",
        "license": "MIT",
        "permission_basis": "GitHub repo MIT license verified; public repo, archived Sep 2025, moved to Crush (charmbracelet/crush).",
        "description": "OpenCode - AI coding agent / terminal (Go) by opencode-ai, MIT (archived)",
        "use_for": "reuse as AI coding agent / terminal in Suite mods (status reference-only, follow its license)"
    },
    {
        "id": "codex-openai",
        "status": "reference-only",
        "name": "Codex CLI",
        "category": "AI coding agent / terminal",
        "language": "Rust / TypeScript",
        "author": "openai",
        "upstream_repository": "https://github.com/openai/codex",
        "license": "Apache-2.0",
        "permission_basis": "GitHub repo Apache-2.0 license verified; public repo with 138k stars.",
        "description": "Codex CLI - AI coding agent / terminal (Rust / TypeScript) by openai, Apache-2.0",
        "use_for": "reuse as AI coding agent / terminal in Suite mods (status reference-only, follow its license)"
    },
    {
        "id": "goose-aaif",
        "status": "reference-only",
        "name": "Goose",
        "category": "AI coding agent / extensible agent",
        "language": "Rust",
        "author": "aaif-goose",
        "upstream_repository": "https://github.com/aaif-goose/goose",
        "license": "Apache-2.0",
        "permission_basis": "GitHub repo Apache-2.0 license verified; public repo with 57.5k stars, part of Agentic AI Foundation (Linux Foundation).",
        "description": "Goose - AI coding agent / extensible agent (Rust) by aaif-goose, Apache-2.0",
        "use_for": "reuse as AI coding agent / extensible agent in Suite mods (status reference-only, follow its license)"
    },
    {
        "id": "codewhale-codewhale-hq",
        "status": "reference-only",
        "name": "CodeWhale",
        "category": "AI coding agent / terminal",
        "language": "Rust",
        "author": "codewhale-hq / Hmbown",
        "upstream_repository": "https://github.com/codewhale-hq/CodeWhale",
        "license": "MIT",
        "permission_basis": "GitHub repo MIT license verified; public repo, community-driven agent harness.",
        "description": "CodeWhale - AI coding agent / terminal (Rust) by codewhale-hq, MIT",
        "use_for": "reuse as AI coding agent / terminal in Suite mods (status reference-only, follow its license)"
    },
    {
        "id": "grok-build-xai",
        "status": "reference-only",
        "name": "Grok Build",
        "category": "AI coding agent / terminal",
        "language": "Rust / Kotlin / JavaScript",
        "author": "xai-org (SpaceXAI)",
        "upstream_repository": "https://github.com/xai-org/grok-build",
        "license": "Apache-2.0",
        "permission_basis": "GitHub repo Apache-2.0 license verified; public repo with 28.2k stars.",
        "description": "Grok Build - AI coding agent / terminal (Rust / Kotlin / JavaScript) by xai-org, Apache-2.0",
        "use_for": "reuse as AI coding agent / terminal in Suite mods (status reference-only, follow its license)"
    },
    {
        "id": "llamacpp-ggml",
        "status": "reference-only",
        "name": "llama.cpp",
        "category": "LLM inference engine",
        "language": "C / C++",
        "author": "ggml-org",
        "upstream_repository": "https://github.com/ggml-org/llama.cpp",
        "license": "MIT",
        "permission_basis": "GitHub repo MIT license verified; public repo with 138k stars.",
        "description": "llama.cpp - LLM inference engine (C / C++) by ggml-org, MIT",
        "use_for": "reuse as LLM inference engine in Suite mods (status reference-only, follow its license)"
    },
    {
        "id": "vllm-vllm-project",
        "status": "reference-only",
        "name": "vLLM",
        "category": "LLM inference / serving engine",
        "language": "Python / C++ / Rust",
        "author": "vllm-project",
        "upstream_repository": "https://github.com/vllm-project/vllm",
        "license": "Apache-2.0",
        "permission_basis": "GitHub repo Apache-2.0 license verified; public repo with 98.5k stars.",
        "description": "vLLM - LLM inference / serving engine (Python / C++ / Rust) by vllm-project, Apache-2.0",
        "use_for": "reuse as LLM inference / serving engine in Suite mods (status reference-only, follow its license)"
    },
    {
        "id": "smallcloudai-refact-org",
        "status": "reference-only",
        "name": "Refact.ai (organization)",
        "category": "AI coding agent / autonomous agent",
        "language": "Rust / TypeScript / Kotlin / C#",
        "author": "smallcloudai (Refact.ai)",
        "upstream_repository": "https://github.com/smallcloudai",
        "license": "BSD-3-Clause",
        "permission_basis": "GitHub organization BSD-3-Clause license verified; public repos, archived as of May 2026, development moved to JegernOUTT/refact.",
        "description": "Refact.ai organization - AI coding agent / autonomous agent (Rust / TypeScript / Kotlin / C#) by smallcloudai, BSD-3-Clause (archived)",
        "use_for": "reuse as AI coding agent / autonomous agent in Suite mods (status reference-only, follow its license)"
    },
    {
        "id": "zcode-zai-org",
        "status": "reference-only",
        "name": "ZCode",
        "category": "AI coding workspace / agent harness",
        "language": "TypeScript / Rust / Kotlin / C++",
        "author": "zai-org (Z.ai / Zhipu AI)",
        "upstream_repository": "https://github.com/zai-org/ZCode",
        "license": "Apache-2.0",
        "permission_basis": "GitHub repo Apache-2.0 license verified; public repo with 9.1k stars.",
        "description": "ZCode - AI coding workspace / agent harness (TypeScript / Rust / Kotlin / C++) by zai-org, Apache-2.0",
        "use_for": "reuse as AI coding workspace / agent harness in Suite mods (status reference-only, follow its license)"
    },
    {
        "id": "ocode-haasonsaas",
        "status": "reference-only",
        "name": "OCode",
        "category": "AI coding assistant / terminal",
        "language": "Python",
        "author": "haasonsaas",
        "upstream_repository": "https://github.com/haasonsaas/ocode",
        "license": "AGPL-3.0",
        "permission_basis": "GitHub repo AGPL-3.0 license verified; public repo.",
        "description": "OCode - AI coding assistant / terminal (Python) by haasonsaas, AGPL-3.0",
        "use_for": "reuse as AI coding assistant / terminal in Suite mods (status reference-only, follow its license)"
    },
    {
        "id": "mistral-vibe-mistralai",
        "status": "reference-only",
        "name": "Mistral Vibe",
        "category": "AI coding agent / CLI",
        "language": "Python / Rust",
        "author": "mistralai",
        "upstream_repository": "https://github.com/mistralai/mistral-vibe",
        "license": "Apache-2.0",
        "permission_basis": "GitHub repo Apache-2.0 license verified; public repo with 5.6k stars.",
        "description": "Mistral Vibe - AI coding agent / CLI (Python / Rust) by mistralai, Apache-2.0",
        "use_for": "reuse as AI coding agent / CLI in Suite mods (status reference-only, follow its license)"
    },
    {
        "id": "mcp-client-ollama-jonigl",
        "status": "reference-only",
        "name": "MCP Client for Ollama (ollmcp)",
        "category": "MCP client / TUI",
        "language": "Python",
        "author": "jonigl",
        "upstream_repository": "https://github.com/jonigl/mcp-client-for-ollama",
        "license": "MIT",
        "permission_basis": "GitHub repo MIT license verified; public repo with 841 stars.",
        "description": "MCP Client for Ollama - MCP client / TUI (Python) by jonigl, MIT",
        "use_for": "reuse as MCP client / TUI in Suite mods (status reference-only, follow its license)"
    },
    {
        "id": "ollama-agent-arrase",
        "status": "reference-only",
        "name": "Ollama Agent",
        "category": "AI agent / local-first",
        "language": "Python",
        "author": "arrase",
        "upstream_repository": "https://github.com/arrase/ollama-agent",
        "license": "MIT",
        "permission_basis": "GitHub repo MIT license verified; public repo with 31 stars.",
        "description": "Ollama Agent - AI agent / local-first (Python) by arrase, MIT",
        "use_for": "reuse as AI agent / local-first in Suite mods (status reference-only, follow its license)"
    },
    {
        "id": "multi-agents-bichengwang",
        "status": "reference-only",
        "name": "Multi-Agents",
        "category": "Multi-agent orchestration / benchmarking",
        "language": "Python",
        "author": "bichengwang",
        "upstream_repository": "https://github.com/bichengwang/multi-agents",
        "license": "MIT",
        "permission_basis": "GitHub repo MIT license verified; public repo.",
        "description": "Multi-Agents - Multi-agent orchestration / benchmarking (Python) by bichengwang, MIT",
        "use_for": "reuse as Multi-agent orchestration / benchmarking in Suite mods (status reference-only, follow its license)"
    },
    {
        "id": "refact-smallcloudai",
        "status": "reference-only",
        "name": "Refact (main repo)",
        "category": "AI coding assistant / autonomous agent",
        "language": "Rust / TypeScript / Kotlin / C#",
        "author": "smallcloudai",
        "upstream_repository": "https://github.com/smallcloudai/refact",
        "license": "BSD-3-Clause",
        "permission_basis": "GitHub repo BSD-3-Clause license verified; public repo, archived May 2026, development moved to JegernOUTT/refact.",
        "description": "Refact - AI coding assistant / autonomous agent (Rust / TypeScript / Kotlin / C#) by smallcloudai, BSD-3-Clause (archived)",
        "use_for": "reuse as AI coding assistant / autonomous agent in Suite mods (status reference-only, follow its license)"
    },
    {
        "id": "witsy-kochava-studios",
        "status": "reference-only",
        "name": "Witsy",
        "category": "Desktop AI assistant / MCP client",
        "language": "TypeScript / Vue / Electron",
        "author": "Kochava-Studios",
        "upstream_repository": "https://github.com/Kochava-Studios/witsy",
        "license": "AGPL-3.0-or-later",
        "permission_basis": "GitHub repo AGPL-3.0-or-later license verified; public repo.",
        "description": "Witsy - Desktop AI assistant / MCP client (TypeScript / Vue / Electron) by Kochava-Studios, AGPL-3.0-or-later",
        "use_for": "reuse as Desktop AI assistant / MCP client in Suite mods (status reference-only, follow its license)"
    }
]

catalog['entries'].extend(new_entries)

with open(CATALOG_PATH, 'w', encoding='utf-8') as f:
    json.dump(catalog, f, indent=4, ensure_ascii=False)

print(f'Added {len(new_entries)} entries. Total entries: {len(catalog["entries"])}')