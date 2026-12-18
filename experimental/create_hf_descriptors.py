import json
from pathlib import Path

REPOS = [
    {"item_id": 1, "name": "AgentCreationKit", "repo_id": "AgentCreationKit/ack", "category": "bethesda"},
    {"item_id": 2, "name": "Mantella", "repo_id": "Mantella/mantella", "category": "bethesda"},
    {"item_id": 3, "name": "ModdersOmni", "repo_id": "ModdersOmni/modders-omni", "category": "bethesda"},
    {"item_id": 4, "name": "xVASynth v3", "repo_id": "xVASynth/xvasynth-v3", "category": "bethesda"},
    {"item_id": 5, "name": "Blender MCP", "repo_id": "kijai/ComfyUI-BlenderMCP", "category": "bethesda"},
    {"item_id": 6, "name": "DuckDB MCP", "repo_id": "mcp-server/mcp-server-duckdb", "category": "bethesda"},
    {"item_id": 7, "name": "Filesystem Watcher MCP", "repo_id": "mcp-server/fs-watcher-mcp", "category": "bethesda"},

    {"item_id": 8, "name": "OpenCode", "repo_id": "opencode/opencode", "category": "cli_agents"},
    {"item_id": 9, "name": "Gemini CLI", "repo_id": "google/gemini-cli", "category": "cli_agents"},
    {"item_id": 10, "name": "Aider", "repo_id": "Aider-AI/aider", "category": "cli_agents"},
    {"item_id": 11, "name": "Cline", "repo_id": "cline/cline", "category": "cli_agents"},
    {"item_id": 12, "name": "OpenHands", "repo_id": "All-Hands-AI/OpenHands", "category": "cli_agents"},
    {"item_id": 13, "name": "Kilo Code", "repo_id": "Kilo-Org/kilocode", "category": "cli_agents"},
    {"item_id": 14, "name": "Crush", "repo_id": "charmbracelet/crush", "category": "cli_agents"},
    {"item_id": 15, "name": "pi", "repo_id": "pi-org/pi", "category": "cli_agents"},
    {"item_id": 16, "name": "Freebuff CLI", "repo_id": "freebuff/freebuff-cli", "category": "cli_agents"},
    {"item_id": 17, "name": "Goose", "repo_id": "block/goose", "category": "cli_agents"},
    {"item_id": 18, "name": "T3 Code", "repo_id": "t3-code/t3", "category": "cli_agents"},
    {"item_id": 19, "name": "Roo Code", "repo_id": "RooCode/roo-code", "category": "cli_agents"},
    {"item_id": 20, "name": "Plandex", "repo_id": "plandex-ai/plandex", "category": "cli_agents"},
    {"item_id": 21, "name": "Sweep AI", "repo_id": "sweepai/sweep", "category": "cli_agents"},
    {"item_id": 22, "name": "Continue.dev", "repo_id": "continuedev/continue", "category": "cli_agents"},
    {"item_id": 23, "name": "Devon", "repo_id": "entropix/devon", "category": "cli_agents"},
    {"item_id": 24, "name": "Mentat", "repo_id": "mentat-ai/mentat", "category": "cli_agents"},
    {"item_id": 25, "name": "GPTme", "repo_id": "ErikBjare/gptme", "category": "cli_agents"},
    {"item_id": 26, "name": "Smolagents", "repo_id": "huggingface/smolagents", "category": "cli_agents"},
    {"item_id": 27, "name": "PydanticAI", "repo_id": "pydantic/pydantic-ai", "category": "cli_agents"},
    {"item_id": 28, "name": "Browser-Use", "repo_id": "browser-use/browser-use", "category": "cli_agents"},

    {"item_id": 29, "name": "Qwen3-Coder 30B", "repo_id": "Qwen/Qwen3-Coder-30B", "category": "llms"},
    {"item_id": 30, "name": "Devstral 24B", "repo_id": "MistralAI/Devstral-24B", "category": "llms"},
    {"item_id": 31, "name": "DeepSeek V4.1 Flash", "repo_id": "deepseek-ai/DeepSeek-V4.1-Flash", "category": "llms"},
    {"item_id": 32, "name": "GLM-4.7-Flash", "repo_id": "THUDM/GLM-4.7-Flash", "category": "llms"},
    {"item_id": 33, "name": "Qwen3.8 27B", "repo_id": "Qwen/Qwen3.8-27B", "category": "llms"},
    {"item_id": 34, "name": "Gemma 4 31B", "repo_id": "google/gemma-4-31b", "category": "llms"},
    {"item_id": 35, "name": "GPT-OSS 20B", "repo_id": "openai/gpt-oss-20b", "category": "llms"},
    {"item_id": 36, "name": "Llama 3.3 70B", "repo_id": "meta-llama/Llama-3.3-70B", "category": "llms"},
    {"item_id": 37, "name": "Nomic Embed Text", "repo_id": "nomic-ai/nomic-embed-text-v1.5", "category": "llms"},
    {"item_id": 38, "name": "Mistral Small 3.1 24B", "repo_id": "MistralAI/Mistral-Small-3.1-24B", "category": "llms"},
    {"item_id": 39, "name": "Codestral 22B", "repo_id": "MistralAI/Codestral-22B", "category": "llms"},
    {"item_id": 40, "name": "Phi-4 14B", "repo_id": "microsoft/phi-4", "category": "llms"},
    {"item_id": 41, "name": "StarCoder2 15B", "repo_id": "bigcode/starcoder2-15b", "category": "llms"},
    {"item_id": 42, "name": "Qwen2.5-Coder 32B", "repo_id": "Qwen/Qwen2.5-Coder-32B", "category": "llms"},
    {"item_id": 43, "name": "Command R 35B", "repo_id": "CohereForAI/c4ai-command-r-35b", "category": "llms"},
    {"item_id": 44, "name": "InternLM3 8B", "repo_id": "internlm/internlm3-8b", "category": "llms"},
    {"item_id": 45, "name": "OLMo 2 32B", "repo_id": "allenai/OLMo-2-32B", "category": "llms"},
    {"item_id": 46, "name": "Solar Pro 22B", "repo_id": "upstage/SOLAR-PRO-22B", "category": "llms"},
    {"item_id": 47, "name": "BGE-M3", "repo_id": "BAAI/bge-m3", "category": "llms"},

    {"item_id": 48, "name": "Hunyuan3D 2.1", "repo_id": "tencent/Hunyuan3D-2.1", "category": "3d_mesh"},
    {"item_id": 49, "name": "TRELLIS 2", "repo_id": "microsoft/TRELLIS-2", "category": "3d_mesh"},
    {"item_id": 50, "name": "TripoSR", "repo_id": "VAST-AI/TripoSR", "category": "3d_mesh"},
    {"item_id": 51, "name": "Stable Fast 3D", "repo_id": "stabilityai/stable-fast-3d", "category": "3d_mesh"},
    {"item_id": 52, "name": "InstantMesh", "repo_id": "sparse-view/instantmesh", "category": "3d_mesh"},
    {"item_id": 53, "name": "SPAR3D", "repo_id": "stabilityai/spar3d", "category": "3d_mesh"},
    {"item_id": 54, "name": "CraftsMan3D", "repo_id": "CraftsMan3D/craftsman3d", "category": "3d_mesh"},
    {"item_id": 55, "name": "TripoSG", "repo_id": "VAST-AI/TripoSG", "category": "3d_mesh"},
    {"item_id": 56, "name": "PartCrafter", "repo_id": "PartCrafter/partcrafter", "category": "3d_mesh"},
    {"item_id": 57, "name": "MeshAnything V2", "repo_id": "MeshAnything/meshanything-v2", "category": "3d_mesh"},
    {"item_id": 58, "name": "Unique3D", "repo_id": "Unique3D/unique3d", "category": "3d_mesh"},
    {"item_id": 59, "name": "Wonder3D", "repo_id": "Wonder3D/wonder3d", "category": "3d_mesh"},
    {"item_id": 60, "name": "Era3D", "repo_id": "Era3D/era3d", "category": "3d_mesh"},
    {"item_id": 61, "name": "UniRig", "repo_id": "VAST-AI/UniRig", "category": "3d_mesh"},
    {"item_id": 62, "name": "RigNet", "repo_id": "rig-net/rignet", "category": "3d_mesh"},

    {"item_id": 63, "name": "FLUX.2 [klein]", "repo_id": "black-forest-labs/FLUX.2-klein", "category": "image_texture"},
    {"item_id": 64, "name": "FLUX.1 [dev]", "repo_id": "black-forest-labs/FLUX.1-dev", "category": "image_texture"},
    {"item_id": 65, "name": "Qwen-Image 20B", "repo_id": "Qwen/Qwen-Image", "category": "image_texture"},
    {"item_id": 66, "name": "Z-Image Turbo 6B", "repo_id": "Z-Image/Z-Image-Turbo", "category": "image_texture"},
    {"item_id": 67, "name": "SDXL", "repo_id": "stabilityai/stable-diffusion-xl-base-1.0", "category": "image_texture"},
    {"item_id": 68, "name": "Material Maker", "repo_id": "material-maker/material-maker", "category": "image_texture"},
    {"item_id": 69, "name": "HiDream-I1 17B", "repo_id": "HiDream-I1/HiDream-I1-17B", "category": "image_texture"},
    {"item_id": 70, "name": "Lumina-Image-2.0", "repo_id": "Alpha-VLLM/Lumina-Image-2.0", "category": "image_texture"},
    {"item_id": 71, "name": "AuraFlow v0.3", "repo_id": "fal/AuraFlow-v0.3", "category": "image_texture"},
    {"item_id": 72, "name": "PixArt-Sigma", "repo_id": "PixArt-alpha/PixArt-Sigma", "category": "image_texture"},
    {"item_id": 73, "name": "Kolors", "repo_id": "Kwai-Kolors/Kolors", "category": "image_texture"},
    {"item_id": 74, "name": "ControlNet++ Union", "repo_id": "kijai/ControlNet-Union-SDXL", "category": "image_texture"},
    {"item_id": 75, "name": "IC-Light", "repo_id": "lllyasviel/IC-Light", "category": "image_texture"},
    {"item_id": 76, "name": "Real-ESRGAN", "repo_id": "xinntao/Real-ESRGAN", "category": "image_texture"},
    {"item_id": 77, "name": "Marigold", "repo_id": "prs-eth/marigold", "category": "image_texture"},
    {"item_id": 78, "name": "Chord StableMaterial", "repo_id": "chord/stablematerial", "category": "image_texture"},
    {"item_id": 79, "name": "Materialize", "repo_id": "boundingboxsoftware/materialize", "category": "image_texture"},

    {"item_id": 80, "name": "Qwen3-TTS", "repo_id": "Qwen/Qwen3-TTS", "category": "voice_tts"},
    {"item_id": 81, "name": "Kokoro-82M", "repo_id": "hexgrad/kokoro-82m", "category": "voice_tts"},
    {"item_id": 82, "name": "Chatterbox", "repo_id": "ResembleAI/Chatterbox", "category": "voice_tts"},
    {"item_id": 83, "name": "Orpheus 3B", "repo_id": "CanopyAI/Orpheus-3B", "category": "voice_tts"},
    {"item_id": 84, "name": "Dia 1.6B", "repo_id": "nari-labs/Dia-1.6B", "category": "voice_tts"},
    {"item_id": 85, "name": "Piper TTS", "repo_id": "rhasspy/piper", "category": "voice_tts"},
    {"item_id": 86, "name": "F5-TTS", "repo_id": "SWivid/F5-TTS", "category": "voice_tts"},
    {"item_id": 87, "name": "NVIDIA Audio2Face", "repo_id": "NVIDIA/Audio2Face", "category": "voice_tts"},
    {"item_id": 88, "name": "Whisper", "repo_id": "openai/whisper-large-v3", "category": "voice_tts"},
    {"item_id": 89, "name": "CosyVoice 2", "repo_id": "FunAudioLLM/CosyVoice2", "category": "voice_tts"},
    {"item_id": 90, "name": "Fish Speech 1.5", "repo_id": "fishaudio/fish-speech-1.5", "category": "voice_tts"},
    {"item_id": 91, "name": "GPT-SoVITS v3", "repo_id": "RVC-Boss/GPT-SoVITS", "category": "voice_tts"},
    {"item_id": 92, "name": "MeloTTS", "repo_id": "myshell-ai/MeloTTS", "category": "voice_tts"},
    {"item_id": 93, "name": "StyleTTS 2", "repo_id": "yl4579/StyleTTS2", "category": "voice_tts"},
    {"item_id": 94, "name": "Bark", "repo_id": "suno/bark", "category": "voice_tts"},
    {"item_id": 95, "name": "WhisperX", "repo_id": "m-bain/whisperx", "category": "voice_tts"},
    {"item_id": 96, "name": "UVR5 MDX-Net", "repo_id": "UVR5/UVR5", "category": "voice_tts"},
    {"item_id": 97, "name": "AudioSR", "repo_id": "haoheliu/AudioSR", "category": "voice_tts"},

    {"item_id": 98, "name": "AudioCraft MusicGen", "repo_id": "facebook/audiocraft", "category": "audio_sfx"},
    {"item_id": 99, "name": "Stable Audio Open", "repo_id": "stabilityai/stable-audio-open", "category": "audio_sfx"},
    {"item_id": 100, "name": "ACE-Step", "repo_id": "ace-step/ace-step", "category": "audio_sfx"},
]

def main():
    import sys
    _repo_root = str(Path(__file__).resolve().parent.parent)
    if _repo_root not in sys.path:
        sys.path.insert(0, _repo_root)
    from config.libnasty_paths import get_path
    base_dir = get_path("script_library") / "hf_repos"
    base_dir.mkdir(parents=True, exist_ok=True)

    for repo in REPOS:
        cat_dir = base_dir / repo["category"]
        cat_dir.mkdir(parents=True, exist_ok=True)
        repo_dir = cat_dir / f"{repo['item_id']:03d}_{repo['name'].lower().replace(' ', '-').replace('[', '').replace(']', '').replace('.', '')}"
        repo_dir.mkdir(parents=True, exist_ok=True)

        descriptor = {
            "item_id": repo["item_id"],
            "name": repo["name"],
            "repo_id": repo["repo_id"],
            "category": repo["category"],
            "version": "main"
        }
        desc_path = repo_dir / "hf_repo.json"
        desc_path.write_text(json.dumps(descriptor, indent=2), encoding="utf-8")
        print(f"Created: {desc_path}")

    print(f"\nTotal: {len(REPOS)} descriptors created in {base_dir}")

if __name__ == "__main__":
    main()