import argparse
import csv
import datetime
import hashlib
import json
import os
import re
import subprocess
import time
from pathlib import Path

REPOS = [
    ("ProxyNew/XEP", "tools", "fo4"),
    ("ProxyNew/MultithreadedPhysicsNG", "tools", "fo4"),
    ("ProxyNew/LeanCrashHelperNG", "tools", "fo4"),
    ("1001Bits/Faster-Lighting", "tools", "fo4_engine"),
    ("1001Bits/Faster-Papyrus", "tools", "fo4_papyrus"),
    ("Nightfallstorm/OpenPapyrus", "tools", "fo4_papyrus"),
    ("ProxyNew/ScriptLatencyFixNG", "tools", "fo4_papyrus"),
    ("sayngwyn/modlist-companion", "tools", "modding_tool"),
    ("sayngwyn/orcrespec", "scripts", "bethesda_mod"),
    ("sayngwyn/terminal-colors-unlocked", "tools", "dev_ui"),
    ("sayngwyn/dont-say-it-again", "scripts", "bethesda_mod"),
    ("sayngwyn/im-using-this-now", "scripts", "bethesda_mod"),
    ("sayngwyn/what-am-i-looking-at", "scripts", "bethesda_mod"),
    ("sayngwyn/followers-follow", "scripts", "bethesda_mod"),
    ("sayngwyn/who-was-this-from-again", "scripts", "bethesda_mod"),
    ("sayngwyn/i-barely-knew-them", "scripts", "bethesda_mod"),
    ("sayngwyn/honorable-honorhall", "scripts", "bethesda_mod"),
    ("sayngwyn/refresh-switch", "tools", "system_utility"),
    ("sayngwyn/sayngwyn-theme", "tools", "dev_ui"),
    ("sayngwyn/creations-browser", "tools", "modding_tool"),
    ("sayngwyn/hide-buttons", "tools", "bethesda_ui"),
    ("sayngwyn/hdr-switch", "tools", "system_utility"),
    ("sayngwyn/GTNH-Relay", "tools", "other_game"),
    ("AbyssDragonModding/Bethesda-Archive-Manager", "tools", "fo4_archive"),
    ("AbyssDragonModding/KytyPS5", "tools", "other_emu"),
    ("AbyssDragonModding/Raven", "tools", "dev_tool"),
    ("AbyssDragonModding/maya-workflow-kit-for-blender", "tools", "blender_3d"),
    ("AbyssDragonModding/c3-zed", "tools", "dev_editor"),
    ("AbyssDragonModding/vscode-c3", "tools", "dev_editor"),
    ("AbyssDragonModding/AbyssDragonModding", "scripts", "profile_meta"),
    ("AbyssDragonModding/capy", "tools", "dev_tool"),
    ("AbyssDragonModding/ideahelix", "tools", "dev_tool"),
    ("AbyssDragonModding/Elden-Ring-Stabalizer", "tools", "other_game"),
    ("AbyssDragonModding/QModernWidgets", "tools", "dev_ui"),
    ("AbyssDragonModding/MathVectors", "scripts", "math_lib"),
    ("AbyssDragonModding/CPP_ImGui_Vulkan_Template", "tools", "dev_template"),
    ("AbyssDragonModding/Imgui-C-Sharp-App-Template", "tools", "dev_template"),
    ("AbyssDragonModding/D4-Nightmare-Dungeon-Calculator", "tools", "other_game"),
    ("AbyssDragonModding/AbyssDragonModding.github.io", "scripts", "web_docs"),
    ("AbyssDragonModding/D4GlyphNodeCalculator", "tools", "other_game"),
    ("carrotciallo/kagami", "tools", "dev_tool"),
    ("carrotciallo/pi-live-compact", "tools", "dev_tool"),
    ("carrotciallo/f4sr", "tools", "fo4_tool"),
    ("carrotciallo/dms-peripheral-battery", "tools", "system_utility"),
    ("carrotciallo/pi-monitor", "tools", "system_utility"),
    ("carrotciallo/discimagestudio-linux", "tools", "system_utility"),
    ("carrotciallo/9nine-ep1-chs", "scripts", "localization"),
    ("carrotciallo/noesis-01-hd-chs", "scripts", "localization"),
    ("carrotciallo/poki-for-linux", "tools", "other_game"),
    ("Zzyxz/Fallout-4-High-Poly-Dismemberment-Fix", "tools", "fo4_f4se"),
    ("Zzyxz/CommonLibF4RD", "tools", "fo4_commonlib"),
    ("Zzyxz/GiddyUp2", "tools", "fo4_f4se"),
    ("Zzyxz/CommonLibF4RD-ExamplePlugin", "tools", "fo4_commonlib"),
    ("Zzyxz/Fallout4CoreFixes", "tools", "fo4_f4se"),
    ("Zzyxz/CommonLibF4AE", "tools", "fo4_commonlib"),
    ("Zzyxz/CommonLibF4OG", "tools", "fo4_commonlib"),
    ("Zzyxz/RobCo-Patcher", "tools", "fo4_f4se"),
    ("Zzyxz/Regeneration-Overhaul", "tools", "fo4_f4se"),
    ("Zzyxz/WadeInWaterRedux", "tools", "fo4_f4se"),
    ("Zzyxz/MaxsuPoise", "tools", "fo4_f4se"),
    ("Zzyxz/PerformanceTuner", "tools", "fo4_f4se"),
    ("Zzyxz/inkscape-silhouette", "tools", "graphics_tool"),
    ("RainBoatwrightBladex/fallout4-sole-survivor-trainer", "tools", "fo4_tool"),
    ("SulfurNitride/Fallout4-Main-Menu-Video-Player", "tools", "fo4_tool"),
    ("hreynold38/fallout-4-mod", "scripts", "fo4_mod"),
    ("AozoraCynthiAStudio/Fallout4-AozoraLightGameplayTweaks", "scripts", "fo4_mod"),
    ("AozoraCynthiAStudio/Fallout4-SimpleAimAssist", "scripts", "fo4_mod"),
    ("ReidenXerx/fo4-silhouette", "tools", "fo4_tool"),
    ("0utKast/fallout4-lucy-ai-companion", "scripts", "fo4_ai"),
    ("tiltedphoques/TiltedEvolution", "tools", "bethesda_multiplayer"),
    ("parsiad/nexus-autodl", "tools", "modding_tool"),
    ("AlexxEG/BSA_Browser", "tools", "fo4_archive"),
    ("zerratar/PapyrusDotNet", "tools", "fo4_papyrus"),
    ("fireundubh/pyro", "tools", "fo4_papyrus"),
    ("SlothyKernel1314/pip_boy_ok_200", "scripts", "fo4_mod"),
    ("ModdingLinked/The-Midnight-Ride", "scripts", "fo4_guide"),
    ("grantsanders32/fallout-4-hack-2026-wasteland-build-toolkit", "scripts", "fo4_mod"),
    ("blu3mania/npp-papyrus", "tools", "fo4_papyrus"),
    ("fireundubh/fallout4", "scripts", "fo4_mod"),
    ("openai/plugins", "scripts", "ai_agents"),
    ("shanraisshan/claude-code-best-practice", "scripts", "ai_agents"),
    ("mattpocock/skills", "scripts", "ai_agents"),
    ("jamwithai/production-agentic-rag-course", "scripts", "ai_agents"),
    ("lostfnm/hotd0g", "tools", "dev_tool"),
    ("danieldaeschle/rusty-teams", "tools", "dev_tool"),
    ("heygen-com/hyperframes", "tools", "media_tool"),
    ("Zaneris/passenger", "tools", "dev_tool"),
    ("alandtse/FidelityFX-SDK-DX11", "tools", "graphics_sdk"),
    ("LucaDotGit/CommonLibF4", "tools", "fo4_commonlib"),
    ("NVIDIA-RTX/Streamline", "tools", "graphics_sdk"),
    ("intel/xess", "tools", "graphics_sdk"),
    ("doodlum/fo4test", "tools", "fo4_f4se"),
    ("doodlum/Vortex", "tools", "modding_tool"),
    ("doodlum/vortex-doodlebot", "scripts", "modding_tool"),
    ("doodlum/neural-graphics-sdk-for-game-engines", "tools", "graphics_sdk"),
    ("doodlum/Streamline_Sample", "tools", "graphics_sdk"),
    ("doodlum/aether-vfs", "tools", "modding_tool"),
    ("doodlum/fomod-installer", "tools", "modding_tool"),
    ("doodlum/vscode", "tools", "dev_editor"),
    ("doodlum/ScrambledUpdates", "tools", "bethesda_f4se"),
    ("doodlum/dxvk-remix", "tools", "graphics_sdk"),
    ("doodlum/NexusMods.App", "tools", "modding_tool"),
    ("doodlum/FO4LightingFixes", "tools", "fo4_f4se"),
    ("doodlum/VulkanHDRFrameGen", "tools", "graphics_sdk"),
    ("doodlum/DXVK-Sarek", "tools", "graphics_sdk"),
    ("doodlum/OnHitAnimationsFramework-NG", "tools", "fo4_f4se"),
    ("doodlum/BethesdaGhidraScripts", "scripts", "reverse_engineering"),
    ("doodlum/GhidraImportScripts", "scripts", "reverse_engineering"),
    ("doodlum/RTXNTC", "tools", "graphics_sdk"),
    ("doodlum/ccls-re", "tools", "reverse_engineering"),
    ("doodlum/doodlum", "scripts", "profile_meta"),
    ("doodlum/fallout4-backported-archive2-support", "tools", "fo4_archive"),
    ("doodlum/BaseObjectSwapperF4", "tools", "fo4_f4se"),
    ("doodlum/FidelityFX-FSR2", "tools", "graphics_sdk"),
    ("doodlum/ShadersRevised", "tools", "graphics_sdk"),
    ("doodlum/KickstartRT", "tools", "graphics_sdk"),
    ("doodlum/Buffout4", "tools", "fo4_f4se"),
    ("doodlum/dlssg-to-fsr3", "tools", "graphics_sdk"),
    ("doodlum/fo4-dpi-fix", "tools", "fo4_f4se"),
    ("doodlum/enb-ui-color", "tools", "graphics_tool"),
    ("doodlum/fo4-reshade-helper", "tools", "fo4_f4se"),
    ("doodlum/enb-helper-alt", "tools", "graphics_tool"),
    ("cipherunits/fusion-framework", "scripts", "dev_lib"),
    ("fusion-stack/framework", "scripts", "dev_lib"),
    ("nuigroup/fusion", "tools", "dev_tool"),
    ("macripps/fo4-gamebridge", "tools", "fo4_tool"),
    ("SulfurNitride/Rust-BSA-BA2-Handler", "tools", "fo4_archive"),
    ("jturnley/BA2Manager", "tools", "fo4_archive"),
    ("F4CF/Creation-Framework", "tools", "fo4_f4se"),
    ("Dear-Modding-FO4/Addictol", "tools", "fo4_f4se"),
    ("alandtse/Buffout4", "tools", "fo4_f4se"),
    ("GuidanceOfGrace/CLASSIC-Fallout4", "tools", "fo4_tool"),
    ("reg2k/f4mcm", "tools", "fo4_f4se"),
    ("DCCStudios/F4SEMenuFramework", "tools", "fo4_f4se"),
    ("F4CF/Interface", "scripts", "fo4_ui"),
    ("expired6978/F4SEPlugins", "tools", "fo4_f4se"),
    ("Ez0n3/F4SE-Plugins", "tools", "fo4_f4se"),
    ("Perchik71/In-Game-Mod-Explorer", "tools", "fo4_f4se"),
    ("joelday/papyrus-lang", "tools", "fo4_papyrus"),
    ("Kapiainen/SublimePapyrus", "tools", "fo4_papyrus"),
    ("Dheuster/AFT-FO4Edition", "scripts", "fo4_mod"),
    ("ousnius/BodySlide-and-Outfit-Studio", "tools", "fo4_mesh"),
    ("fo76utils/nifskope", "tools", "fo4_mesh"),
    ("BadDogSkyrim/PyNifly", "tools", "fo4_mesh"),
    ("ortham/esplugin", "tools", "fo4_plugin"),
    ("radj307/GrassFPS", "tools", "fo4_f4se"),
    ("fireundubh/xedit-scripts", "scripts", "xedit_scripts"),
    ("Nexus-Mods/node-gamebryo-savegames", "scripts", "fo4_save"),
    ("hayleyxyz/Fallout-4-Save-Tool", "tools", "fo4_save"),
    ("Malda2020/requiem-field-ledger", "scripts", "dev_tool"),
    ("modorganizer2/modorganizer", "tools", "modding_tool"),
    ("Nexus-Mods/Vortex", "tools", "modding_tool"),
    ("wabbajack-tools/wabbajack", "tools", "modding_tool"),
    ("Pickysaurus/fallout4-ini-settings", "scripts", "fo4_config"),
    ("80x08/DynamicRagdollSystem-F4", "tools", "fo4_f4se"),
    ("Leidtier/F4SE_HTTP", "tools", "fo4_f4se"),
    ("northaxosky/FloatingSubtitlesF4", "tools", "fo4_f4se"),
    ("PRISMA-USER-INTERFACE-FRAMEWORK/Fallout-4-Prisma-UI-Framework", "tools", "fo4_ui"),
    ("shad0wshayd3/F4SE-dev", "tools", "fo4_f4se"),
    ("Kiyozz/papyrus-tools", "tools", "fo4_papyrus"),
    ("DCCStudios/F4-OpenAnimationReplacer", "tools", "fo4_f4se"),
    ("powerof3/BaseObjectSwapper", "tools", "bethesda_f4se"),
    ("DvvCz/pexSpy", "tools", "fo4_papyrus"),
    ("CaptainSaveACode/Fallout.NET", "scripts", "fo4_lib"),
    ("Ortham/libespm", "tools", "fo4_plugin"),
    ("harvimt/tes4py", "scripts", "fo4_plugin"),
    ("Perchik71/Fallout4Test", "tools", "fo4_f4se"),
    ("kazum1kun/ba2-batch-unpack-gui", "tools", "fo4_archive"),
    ("ousnius/Material-Editor", "tools", "fo4_mesh"),
    ("niftools/nifskope", "tools", "fo4_mesh"),
    ("Dexesttp/hkxanim", "tools", "fo4_anim"),
    ("DevNvll/havok-ps4-pipeline", "tools", "fo4_anim"),
    ("Backporter/SSE-Fallout-4-Animation-Converter", "tools", "fo4_anim"),
    ("gs-oar/hkxtools", "tools", "fo4_anim"),
    ("BellCubeDev/fomod-builder", "tools", "modding_tool"),
    ("Nexus-Mods/fomod-installer", "tools", "modding_tool"),
    ("Modorganizer2/modorganizer-game_fallout4vr", "tools", "modding_tool"),
    ("ModOrganizer2/modorganizer-basic_games", "tools", "modding_tool"),
    ("Kezyma/ModOrganizer-Plugins", "tools", "modding_tool"),
    ("Senjay-id/modorganizer2-senjay", "tools", "modding_tool"),
    ("julianthomas04/OpenFO4", "tools", "fo4_engine"),
    ("greqwwwuqjtl/xedit", "tools", "xedit"),
    ("modcommunity/how-to-install-mods-in-fallout-4-for-pc", "scripts", "fo4_guide"),
    ("ianpatt/f4se", "tools", "fo4_f4se"),
    ("open-papyrus/tree-sitter-papyrus", "tools", "fo4_papyrus"),
    ("z-edit/zedit-unified-patching-framework", "tools", "xedit"),
    ("niftools/blender_niftools_addon", "tools", "fo4_mesh"),
    ("YetAnotherModder/Fallout-4-Mantella-Mod", "scripts", "fo4_ai"),
    ("jakecoffman/fallout4", "scripts", "fo4_mod"),
    ("DCCStudios/F4-FPInertiaF4SE", "tools", "fo4_f4se"),
    ("ReaperAnon/CALIBER-Damage-Overhaul", "scripts", "fo4_mod"),
    ("Nukem9/fallout4-backported-archive2-support", "tools", "fo4_archive"),
    ("reg2k/xdi", "tools", "fo4_f4se"),
    ("Backporter/SSE-Fallout-4-Sound-Music-Converter", "tools", "fo4_audio"),
    ("suglasp/fallout4_fallout76_sfx_conversionkit", "tools", "fo4_audio"),
    ("FiftyTifty/Fallout-4-Texture-Resizer", "tools", "fo4_texture"),
    ("PhantomGamers/Fallout4-Texture-Compressor", "tools", "fo4_texture"),
    ("Backporter/SSE-Fallout-4-Texture-Converter", "tools", "fo4_texture"),
    ("sheson/xLODGen", "tools", "fo4_lod"),
    ("TES5Edit/xLODGen", "tools", "fo4_lod"),
    ("Yagisan/SS2-City-Plan-Contest-Helper", "scripts", "fo4_mod"),
    ("Yagisan/Sim-Settlements-City-Plans", "scripts", "fo4_mod"),
    ("GozerBlackCat/FO4ME", "tools", "fo4_tool"),
    ("Bryant-21/fusion-framework-fo4", "tools", "fo4_f4se"),
    ("gorlockdestroyer2/Texture-Forge-zip", "tools", "fo4_texture"),
    ("SilentlyGayming/PerkConditionsFrameworkF4", "tools", "fo4_f4se"),
    ("becibis2/big-iron-script-extender", "tools", "fo4_f4se"),
    ("becibis2/pmm-jip-f4se", "tools", "fo4_f4se"),
    ("SpencerZPoole/Spencer-Poole-Technical-Portfolio", "scripts", "profile_meta"),
    ("SpencerZPoole/codex-foundry-bridge", "scripts", "ai_agents"),
    ("SpencerZPoole/qss", "tools", "dev_ui"),
    ("SpencerZPoole/SpencerZPoole", "scripts", "profile_meta"),
    ("SpencerZPoole/afk-ready-check", "tools", "other_game"),
    ("SpencerZPoole/popout-resizer", "tools", "other_game"),
    ("SpencerZPoole/fvtt-module-popout", "tools", "other_game"),
    ("SpencerZPoole/d35e-spell-save-dc", "scripts", "other_game"),
    ("SpencerZPoole/d35e-piecemeal-armor-called-shots", "scripts", "other_game"),
    ("SpencerZPoole/d35e-scent-sense", "scripts", "other_game"),
    ("SpencerZPoole/Datasets", "scripts", "datasets"),
    ("Bryant-21/fusion-tools-fo4", "tools", "fo4_f4se"),
    ("MANOLOV02/Wardrobe_Manager", "tools", "fo4_tool"),
    ("MANOLOV02/FO4_NPC_Manager", "tools", "fo4_tool"),
    ("MANOLOV02/FO4_Base_Library", "scripts", "fo4_lib"),
    ("MANOLOV02/NifExplorer", "tools", "fo4_mesh"),
    ("MANOLOV02/DirectXTexWrapper", "tools", "fo4_texture"),
    ("MANOLOV02/Fo4SafeScrap", "tools", "fo4_tool"),
    ("MANOLOV02/BSA_BA2_Library_DLL", "tools", "fo4_archive"),
    ("MANOLOV02/NiflySharpFork", "tools", "fo4_mesh"),
    ("MANOLOV02/RacemenuFork", "tools", "bethesda_ui"),
    ("MANOLOV02/MCM-Fork", "tools", "bethesda_ui"),
    ("MANOLOV02/LooksMenuFork", "tools", "fo4_ui"),
    ("MANOLOV02/BG3-UTAM", "tools", "other_game"),
    ("Kechu1/Smooth-Headtracking", "tools", "fo4_f4se"),
    ("LuBuCake/fallout4-modernweaponbehavior", "tools", "fo4_f4se"),
    ("LuBuCake/MTFE", "tools", "fo4_f4se"),
    ("LuBuCake/fallout4-idlestopfix", "tools", "fo4_f4se"),
    ("LuBuCake/MHR.Menu", "tools", "other_game"),
    ("GetRekt-OG/True-Third-Person-FO4", "tools", "fo4_f4se"),
    ("frakkin64/HeadPartEnhanced", "tools", "fo4_f4se"),
    ("fallchildren/FO4NativeOverlays", "tools", "fo4_f4se"),
    ("fallchildren/FO4SomethingFromThePast", "scripts", "fo4_mod"),
    ("fallchildren/fo4tools", "tools", "fo4_tool"),
    ("fallchildren/FO4MuffledHelmets", "tools", "fo4_f4se"),
    ("fallchildren/jezebel", "scripts", "fo4_mod"),
    ("fallchildren/Caprica", "tools", "fo4_papyrus"),
    ("fallchildren/ShavF4SEPlugins", "tools", "fo4_f4se"),
    ("fallchildren/True-Through-Scope", "tools", "fo4_f4se"),
    ("fallchildren/Nuitka", "tools", "dev_tool"),
    ("fallchildren/engine3", "tools", "dev_tool"),
    ("EnclaveShrew/HaBCR", "tools", "fo4_f4se"),
    ("EnclaveShrew/serena", "tools", "ai_agents"),
    ("EnclaveShrew/commonlibf4-unified", "tools", "fo4_commonlib"),
    ("EnclaveShrew/commonlib-shared-unified", "tools", "fo4_commonlib"),
    ("EnclaveShrew/ScrollZoom", "tools", "fo4_f4se"),
    ("EnclaveShrew/pixhawk6C-FreeRTOS", "scripts", "embedded_dev"),
    ("EnclaveShrew/DamageSystem", "tools", "fo4_f4se"),
    ("EnclaveShrew/CommonLibF4-OG", "tools", "fo4_commonlib"),
    ("EnclaveShrew/TullFramework", "tools", "fo4_f4se"),
    ("Orvid/Caprica", "tools", "fo4_papyrus"),
    ("louisthird-git/FO4StringUtils", "scripts", "fo4_lib"),
    ("louisthird-git/Assimilation", "scripts", "fo4_mod"),
    ("northaxosky/fallout4-house-rules", "scripts", "fo4_mod"),
    ("disi/InvLocker", "tools", "fo4_f4se"),
    ("disi/GFXBooster", "tools", "fo4_f4se"),
    ("disi/LibreChat_Podman", "tools", "ai_agents"),
    ("disi/F4GFXBoosterShaderDB", "scripts", "fo4_shaders"),
    ("disi/CompanionControlBooster", "tools", "fo4_f4se"),
    ("disi/NoLegendaryCL", "tools", "fo4_f4se"),
    ("disi/EquipSettlerCL", "tools", "fo4_f4se"),
    ("disi/gogrepo", "tools", "dev_tool"),
    ("disi/CommonLibF4", "tools", "fo4_commonlib"),
    ("disi/flux-aio-deploy", "tools", "ai_agents"),
    ("disi/ElexModMerger", "tools", "other_game"),
    ("shavkacagarikia/ShavF4SEPlugins", "tools", "fo4_f4se"),
    ("shavkacagarikia/ClassicHolsteredWeaponsSystem", "tools", "fo4_f4se"),
    ("shavkacagarikia/DamageThresholdFramework", "tools", "fo4_f4se"),
    ("shavkacagarikia/BulletCountedReloadSystem", "tools", "fo4_f4se"),
    ("shavkacagarikia/adaptive-progress-bar", "tools", "dev_ui"),
    ("shavkacagarikia/ExtraItemInfo", "tools", "fo4_f4se"),
    ("Perchik71/Creation-Kit-Platform-Extended", "tools", "fo4_ck"),
    ("Perchik71/Mod-Explorer", "tools", "fo4_tool"),
    ("Perchik71/xCoffee", "tools", "dev_tool"),
    ("Perchik71/VoltekLib", "tools", "dev_lib"),
    ("Perchik71/mINI", "scripts", "dev_lib"),
    ("Perchik71/ModernPrecombines", "tools", "fo4_tool"),
    ("Perchik71/jDialogs", "tools", "dev_ui"),
    ("RiacsG/MO2-Essentials", "tools", "modding_tool"),
    ("alias-mods/mo2-nexus-status-badge", "tools", "modding_tool"),
    ("wilsjo2/OptiScaler_DLSSNR", "tools", "dev_tool"),
    ("wilsjo2/OptiScaler-DLSSNR-PreSR-Multipass", "tools", "dev_tool"),
    ("wilsjo2/codex", "tools", "dev_tool"),
    ("sdli1995/dlssg_for_sm86", "tools", "dev_tool"),
    ("sdli1995/vllm-omni", "tools", "dev_tool"),
    ("sdli1995/sglang", "tools", "dev_tool"),
    ("sdli1995/sglang-omni", "tools", "dev_tool"),
    ("sdli1995/NX2navi-dlssg", "tools", "dev_tool"),
    ("sdli1995/FidelityFX-SDK-2.0.0", "tools", "dev_tool"),
    ("sdli1995/mm_amx", "tools", "dev_tool"),
    ("sdli1995/rwkv-qualcomm", "tools", "dev_tool"),
    ("sdli1995/open-gpu-kernel-modules", "tools", "dev_tool"),
    ("sdli1995/deep-learning-benchmark", "tools", "dev_tool"),
    ("sdli1995/openfst-python", "tools", "dev_tool"),
    ("sdli1995/VitsServer", "tools", "dev_tool"),
    ("sdli1995/ncnn", "tools", "dev_tool"),
    ("sdli1995/Wwise-Unpacker", "tools", "dev_tool"),
    ("sdli1995/athena", "tools", "dev_tool"),
    ("sdli1995/LibrosaCpp", "tools", "dev_tool"),
    ("Nukem9/dlssg-to-fsr3", "tools", "modding_tool"),
    ("Nukem9/fallout4-gc-bug-fix", "tools", "modding_tool"),
    ("Nukem9/bethnet-cli", "tools", "modding_tool"),
    ("Nukem9/detours", "tools", "modding_tool"),
    ("Nukem9/SwissArmyKnife", "tools", "modding_tool"),
    ("Nukem9/USPS4_CSharp", "tools", "modding_tool"),
    ("nitrog0d/DLSSSpoofer", "tools", "modding_tool"),
    ("nitrog0d/Dumper-7", "tools", "modding_tool"),
    ("nitrog0d/dumpspace", "tools", "modding_tool"),
    ("nitrog0d/RLLoader", "tools", "modding_tool"),
    ("nitrog0d/node-kcp", "tools", "modding_tool"),
    ("nitrog0d/DLLProxyGenerator", "tools", "modding_tool"),
    ("optiscaler/fakenvapi", "tools", "dev_tool"),
    ("optiscaler/OptiScaler", "tools", "dev_tool"),
    ("optiscaler/OptiScaler-nightly", "tools", "dev_tool"),
    ("optiscaler/OptiPatcher", "tools", "dev_tool"),
    ("optiscaler/FidelityFX-SDK-DX11", "tools", "dev_tool"),
    ("optiscaler/dlssg-to-fsr3", "tools", "dev_tool"),
    ("optiscaler/UE4SS-OptiScripts", "tools", "dev_tool"),
    ("optiscaler/FidelityFX-FSR2-212", "tools", "dev_tool"),
    ("optiscaler/FidelityFX-FSR2-DX11", "tools", "dev_tool"),
    ("cdozdil/d3d12-proxy", "tools", "dev_tool"),
    ("cdozdil/ImageCompare", "tools", "dev_tool"),
    ("cdozdil/FidelityFX-SDK", "tools", "dev_tool"),
    ("cdozdil/RayTracedGL1", "tools", "dev_tool"),
    ("cdozdil/ffxapiProxy", "tools", "dev_tool"),
    ("cdozdil/vulkan-spoofer", "tools", "dev_tool"),
    ("DGerry83/FO4_NaNBuster", "tools", "fo4_f4se"),
    ("DGerry83/FO4DialogueHistory", "scripts", "fo4_mod"),
    ("DGerry83/fallout4-community-shaders-DGFork", "tools", "graphics_tool"),
    ("DGerry83/CinematicRecorder", "scripts", "fo4_mod"),
    ("DGerry83/FlyByWire", "scripts", "fo4_mod"),
    ("DGerry83/DearImGui-KSP", "tools", "dev_tool"),
    ("DGerry83/CR_CameraTools", "tools", "fo4_tool"),
    ("DGerry83/CinematicShaders", "tools", "graphics_tool"),
    ("DGerry83/chatbit", "scripts", "dev_tool"),
    ("DGerry83/JContainers-DG", "tools", "fo4_f4se"),
    ("DGerry83/KreeglandHazardDecals", "scripts", "fo4_mod"),
    ("DGerry83/IMGUI_Helper", "tools", "dev_tool"),
    ("DGerry83/ModuleSlider", "tools", "fo4_ui"),
    ("Dexesttp/dexesttp.github.io", "scripts", "web_docs"),
    ("Dexesttp/jsbooru", "scripts", "web_docs"),
    ("Dexesttp/serenity", "scripts", "dev_tool"),
    ("Dexesttp/jakt", "scripts", "dev_tool"),
    ("Dexesttp/argonautica", "scripts", "dev_tool"),
    ("Dexesttp/rust-pandoc", "tools", "dev_tool"),
    ("Dexesttp/hkxpack", "tools", "fo4_mesh"),
    ("Dexesttp/vue-autocomplete", "scripts", "dev_tool"),
    ("Dexesttp/Didnapper", "scripts", "fo4_mod"),
    ("Dexesttp/nif-format-tools", "tools", "fo4_mesh"),
    ("Dexesttp/vue2-autocomplete", "scripts", "dev_tool"),
    ("Dexesttp/physics-project", "scripts", "dev_tool"),
    ("Dexesttp/HKX-Analyzer", "tools", "fo4_mesh"),
    ("Dexesttp/pyffi", "tools", "dev_tool"),
    ("Dexesttp/nifxml", "tools", "fo4_mesh"),
    ("xmake-io/xmake", "tools", "dev_tool"),
    ("1001Bits/BethesdaGhidraScripts", "scripts", "reverse_engineering"),
    ("bethington/ghidra-mcp", "tools", "dev_tool"),
    ("dashdogy/MFG-Unlocker", "tools", "graphics_tool"),
    ("dashdogy/OptiScaler", "tools", "graphics_sdk"),
    ("dashdogy/Val-Thing", "tools", "dev_tool"),
    ("dashdogy/FlaskMegaDownloader", "tools", "dev_tool"),
    ("dashdogy/CommsSim", "tools", "dev_tool"),
    ("dashdogy/SatData", "tools", "dev_tool"),
    ("dashdogy/SatNameDateData", "tools", "dev_tool"),
    ("dashdogy/ParasSekhon.github.io", "scripts", "web_docs"),
    ("Coldwood1026/OptiScalerDp4aUnlock", "tools", "graphics_tool"),
    ("Coldwood1026/Coldwood1026.github.io", "scripts", "web_docs"),
    ("Coldwood1026/neural-graphics-sdk-dp4a", "tools", "graphics_sdk"),
    ("Coldwood1026/dlssg_for_sm75", "tools", "graphics_sdk"),
    ("Coldwood1026/NGEX6", "tools", "graphics_sdk"),
    ("jarari/fo4test", "tools", "fo4_f4se"),
    ("jarari/CommonLibF4", "tools", "fo4_commonlib"),
    ("jarari/AAEmu", "tools", "dev_tool"),
    ("jarari/PyNifly", "tools", "fo4_mesh"),
    ("jarari/StellaSoraData", "scripts", "dev_tool"),
    ("jarari/jarari.github.io", "scripts", "web_docs"),
    ("jarari/commonlib-shared", "tools", "fo4_commonlib"),
    ("jarari/SCTParser", "tools", "dev_tool"),
    ("jarari/TurnBasedPortfolio", "scripts", "dev_tool"),
    ("jarari/TextRPG", "scripts", "dev_tool"),
    ("jarari/Audio", "scripts", "dev_tool"),
    ("jarari/Replica", "scripts", "dev_tool"),
    ("jarari/HomingBodyparts", "scripts", "fo4_mod"),
    ("jarari/DynamicKeyActionFramework", "tools", "fo4_f4se"),
    ("jarari/OneClickPowerAttack", "scripts", "fo4_mod"),
    ("jarari/CommonLibF4Old", "tools", "fo4_commonlib"),
    ("jarari/MGEFConditionFix", "tools", "fo4_f4se"),
    ("jarari/protocurl", "tools", "dev_tool"),
    ("jarari/Zygisk-Il2CppDumper", "tools", "dev_tool"),
    ("jarari/PIE-Phonenetic-Synthesis", "scripts", "dev_tool"),
    ("jarari/WheelMenuHelper", "tools", "fo4_tool"),
    ("jarari/AmmoUIHelper", "tools", "fo4_ui"),
    ("jarari/F4SEPlugins", "tools", "fo4_f4se"),
    ("jarari/ImmersiveImpactSE", "tools", "fo4_f4se"),
    ("jarari/EquipmentPreview", "tools", "fo4_tool"),
    ("jarari/Immersive-Impact", "scripts", "fo4_mod"),
    ("evodube/fo4video", "scripts", "fo4_mod"),
    ("evodube/PictureThis", "scripts", "fo4_mod"),
    ("evodube/DeadAirwaves", "scripts", "fo4_mod"),
    ("evodube/WastelandWagers", "scripts", "fo4_mod"),
    ("evodube/PlayablePool", "scripts", "fo4_mod"),
    ("evodube/amusementgames", "scripts", "fo4_mod"),
    ("evodube/fo4minigolf", "scripts", "fo4_mod"),
    ("evodube/fo4idlefix", "scripts", "fo4_mod"),
    ("evodube/fo4bowling", "scripts", "fo4_mod"),
    ("evodube/Holosong", "scripts", "fo4_mod"),
    ("ArthurHub/Neanka-mods-repo", "scripts", "fo4_mod"),
    ("Yosxxx/QuestTagger", "scripts", "fo4_mod"),
    ("MinisterWody/Per-Limb-Healing", "scripts", "fo4_mod"),
    ("arthoriousx/floating-action-prompts", "scripts", "fo4_mod"),
    ("arthoriousx/modern-third-person", "scripts", "fo4_mod"),
    ("ArthurHub/FO4-Mods-Config", "tools", "fo4_tool"),
    ("ArthurHub/FO4-Cheats-Tools", "tools", "fo4_tool"),
    ("ArthurHub/FO4-CommonFramework", "tools", "fo4_commonlib"),
    ("ArthurHub/FO4-CommonLib", "tools", "fo4_commonlib"),
    ("ArthurHub/Buffout4", "tools", "fo4_f4se"),
    ("MinisterWody/Dynamic-HUD", "tools", "fo4_ui"),
    ("MinisterWody/fallout4-community-shaders", "tools", "fo4_graphics"),
    ("MinisterWody/7BSA", "tools", "fo4_archive"),
    ("MinisterWody/Fog-Control", "tools", "fo4_graphics"),
    ("MinisterWody/FO4GrassLODGen", "tools", "fo4_lod"),
    ("MinisterWody/FOLIP-Extended", "tools", "fo4_lod"),
    ("MinisterWody/sd-forge-dds-upscaler", "tools", "graphics_tool"),
    ("GroundAura/DSDifyer", "tools", "fo4_tool"),
    ("SkyHorizon3/SSE-Dynamic-String-Distributor", "tools", "bethesda_f4se"),
    ("johnex2x/F4-Dynamic-String-Distributor", "tools", "fo4_f4se"),
    ("johnex2x/Game-Mass-Translator", "tools", "modding_tool"),
    ("johnex2x/deadmesh-fix-tool", "tools", "fo4_tool"),
    ("alandtse/MergeMapper", "tools", "bethesda_f4se"),
    ("Agent69-stack/FallHook", "tools", "fo4_f4se"),
    ("Agent69-stack/Any-Mod-Any-Weapon-F4SE", "tools", "fo4_f4se"),
    ("Agent69-stack/SteamToolCacheFix", "tools", "modding_tool"),
    ("Agent69-stack/zedit", "tools", "modding_tool"),
    ("arthoriousx/F4ModernCommon", "tools", "fo4_commonlib"),
]

GISTS = [
    ("reg2k", "bad5567d30787067dcaa42ba948ce87e", "scripts", "fo4_gist"),
    ("luckydonald", "5428cc9348f1b410823165f8cfe00bdd", "scripts", "dev_gist"),
]

REFERENCE_URLS = [
    ("https://github.com/Dear-Modding-FO4", "Dear-Modding-FO4", "fo4_org"),
    ("https://github.com/orgs/Synthesis-Collective/repositories", "Synthesis-Collective", "modding_org"),
    ("https://github.com/f4se-fallout-script-extender", "f4se-fallout-script-extender", "fo4_org"),
    ("https://tes5edit.github.io/docs/13-Scripting-Functions.html", "xEdit Scripting Functions Docs", "xedit_docs"),
]


UNAVAILABLE_REPOS = {
    "alias-mods/mo2-nexus-status-badge": "unavailable_not_found",
    "greqwwwuqjtl/xedit": "unavailable_not_found",
    "doodlum/fo4-dpi-fix": "empty_upstream_repo",
    "doodlum/enb-ui-color": "empty_upstream_repo",
    "doodlum/fo4-reshade-helper": "empty_upstream_repo",
    "arthoriousx/f4moderncommon": "empty_upstream_repo",
    "arthoriousx/modern-third-person": "empty_upstream_repo",
}


def norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s.lower())


def run_cmd(cmd: list[str], cwd: Path | None = None, timeout: int = 180) -> tuple[int, str, str]:
    env = os.environ.copy()
    env["GIT_TERMINAL_PROMPT"] = "0"
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(cwd) if cwd else None,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            env=env,
        )
        return proc.returncode, proc.stdout.strip(), proc.stderr.strip()
    except subprocess.TimeoutExpired:
        return 124, "", "timeout"


def append_cleanup_log(log_path: Path, timestamp: str, repo_name: str, local_path: str, fork_url: str, action: str) -> None:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    write_header = not log_path.exists()
    with log_path.open("a", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        if write_header:
            writer.writerow(["timestamp", "action", "item_id", "name", "target_path", "package"])
        writer.writerow([timestamp, action, 0, repo_name, local_path, fork_url])


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--owner", default="KCisSICKnasty")
    parser.add_argument("--fork-only", action="store_true")
    parser.add_argument("--skip-clone", action="store_true")
    parser.add_argument("--skip-fork", action="store_true", default=True)
    parser.add_argument("--fork-slugs", default="")
    parser.add_argument("--fork-delay", type=float, default=5.0)
    parser.add_argument("--max-forks", type=int, default=0)
    args = parser.parse_args()

    fork_slug_set = {s.strip().lower() for s in args.fork_slugs.split(",") if s.strip()}
    do_fork = bool(fork_slug_set)

    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from config.libnasty_paths import get_path

    utc_now = datetime.datetime.now(datetime.timezone.utc).isoformat()
    tools_base = get_path("tools_root", ".")
    script_lib = get_path("script_library", ".")
    tools_root = tools_base / "github"
    scripts_root = script_lib / "github"
    tools_root.mkdir(parents=True, exist_ok=True)
    scripts_root.mkdir(parents=True, exist_ok=True)

    catalog_path = script_lib / "catalog.json"
    forks_path = script_lib / "github_forks_manifest.json"
    index_path = script_lib / "github_index.json"
    cleanup_log = tools_base / "_cleanup-log.csv"

    gh_authed = False
    if do_fork:
        auth_code, _, _ = run_cmd(["gh", "auth", "status"])
        gh_authed = auth_code == 0
    print(f"gh_authed={gh_authed} clone_only_default={not do_fork} requested_forks={len(fork_slug_set)}")

    cat = json.loads(catalog_path.read_text(encoding="utf-8"))
    cat_ids = {e.get("id"): e for e in cat.get("entries", []) if e.get("id")}

    forks_doc = json.loads(forks_path.read_text(encoding="utf-8"))
    existing_forks = {f["upstream_url"].lower(): f for f in forks_doc.get("payload", {}).get("forks", []) if "upstream_url" in f}

    prior_index = {row["upstream_url"].lower(): row for row in json.loads(index_path.read_text(encoding="utf-8"))["entries"] if row.get("upstream_url")} if index_path.exists() else {}
    index_entries = []
    counts = {"cloned": 0, "existing": 0, "forked": 0, "clone_only": 0, "unavailable": 0, "failed": 0, "pending_fork": 0}
    rate_limited_hit = False

    for slug, route_group, category in REPOS:
        owner, name = slug.split("/")
        base_dir = tools_root if route_group == "tools" else scripts_root
        local_dir = base_dir / f"{owner}__{name}"
        upstream_url = f"https://github.com/{owner}/{name}.git"
        fork_url = f"https://github.com/{args.owner}/{name}.git"

        if existing_forks.get(upstream_url.lower(), {}).get("status") == "forked_and_reanchored" and upstream_url.lower() in prior_index:
            index_entries.append(prior_index[upstream_url.lower()])
            counts["existing"] += 1
            continue
        clone_status = "skipped"
        head_sha = ""
        error_msg = ""
        unavailable_reason = UNAVAILABLE_REPOS.get(slug.lower(), "")

        if unavailable_reason:
            clone_status = unavailable_reason
            fork_status = unavailable_reason
            counts["unavailable"] += 1
        else:
            if not args.fork_only and not args.skip_clone:
                if (local_dir / ".git").exists():
                    c_sha, sha_out, _ = run_cmd(["git", "rev-parse", "HEAD"], cwd=local_dir)
                    if c_sha == 0 and sha_out:
                        clone_status = "already_cloned"
                        head_sha = sha_out
                        counts["existing"] += 1
                    else:
                        clone_status = "clone_invalid_head"
                        counts["failed"] += 1
                else:
                    code, _, err = run_cmd(["git", "clone", "--depth", "1", upstream_url, str(local_dir)], timeout=180)
                    if code == 0:
                        clone_status = "cloned"
                        counts["cloned"] += 1
                        run_cmd(["git", "remote", "rename", "origin", "upstream"], cwd=local_dir)
                        if slug.lower() in fork_slug_set:
                            run_cmd(["git", "remote", "add", "origin", fork_url], cwd=local_dir)
                        append_cleanup_log(cleanup_log, utc_now, slug, str(local_dir), upstream_url, "github_clone_depth1")
                    else:
                        clone_status = "clone_failed"
                        error_msg = err[:200]
                        counts["failed"] += 1

            if not head_sha and (local_dir / ".git").exists():
                c_sha, sha_out, _ = run_cmd(["git", "rev-parse", "HEAD"], cwd=local_dir)
                if c_sha == 0:
                    head_sha = sha_out

            prev_fork = existing_forks.get(upstream_url.lower(), {})
            prev_status = prev_fork.get("status", "")
            wants_fork = do_fork and (slug.lower() in fork_slug_set)

            if prev_status in ("forked_and_reanchored", "already_owned"):
                fork_status = prev_status
            elif not wants_fork:
                fork_status = "clone_only"
                counts["clone_only"] += 1
            elif owner.lower() == args.owner.lower():
                fork_status = "already_owned"
            elif gh_authed:
                if rate_limited_hit:
                    fork_status = "pending_rate_limit"
                    counts["pending_fork"] += 1
                elif args.max_forks and counts["forked"] >= args.max_forks:
                    fork_status = "pending_fork_batch"
                    counts["pending_fork"] += 1
                else:
                    f_code, _, f_err = run_cmd(["gh", "repo", "fork", slug, "--clone=false"], timeout=60)
                    err_l = f_err.lower()
                    if f_code == 0 or "already exists" in err_l:
                        fork_status = "forked_and_reanchored"
                        counts["forked"] += 1
                        if (local_dir / ".git").exists():
                            run_cmd(["git", "remote", "add", "origin", fork_url], cwd=local_dir)
                        append_cleanup_log(cleanup_log, utc_now, slug, str(local_dir), fork_url, "github_fork_reanchor")
                        time.sleep(args.fork_delay)
                    elif "too quickly" in err_l or "rate limit" in err_l or "403" in err_l:
                        fork_status = "pending_rate_limit"
                        rate_limited_hit = True
                        counts["pending_fork"] += 1
                    else:
                        fork_status = f"fork_failed: {f_err[:120]}"
            else:
                fork_status = "pending_gh_auth"
                counts["pending_fork"] += 1

        effective_fork_url = fork_url if fork_status in ("forked_and_reanchored", "already_owned") else ""
        has_valid_local = bool(head_sha) and not unavailable_reason

        eid = f"github-{norm(owner)}-{norm(name)}"
        entry = cat_ids.get(eid) or {"id": eid}
        entry.update({
            "id": eid,
            "status": "unavailable" if unavailable_reason else "approved-reference",
            "name": f"{name} ({owner})",
            "category": category,
            "author": owner,
            "upstream_repository": f"https://github.com/{slug}",
            "fork_repository": f"https://github.com/{args.owner}/{name}" if effective_fork_url else "",
            "upstream_commit": head_sha,
            "local_path": str(local_dir) if has_valid_local else "",
            "route_group": route_group,
            "clone_status": clone_status,
            "fork_status": fork_status,
            "indexed_utc": utc_now,
        })
        if eid not in cat_ids:
            cat["entries"].append(entry)
            cat_ids[eid] = entry

        fork_row = {
            "repo_name": name,
            "local_path": str(local_dir) if has_valid_local else "",
            "upstream_url": upstream_url,
            "fork_url": effective_fork_url,
            "head_commit_sha": head_sha,
            "category": category,
            "status": fork_status,
            "forked_utc": utc_now,
        }
        if existing_forks.get(upstream_url.lower(), {}).get("status") != "forked_and_reanchored":
            existing_forks[upstream_url.lower()] = fork_row

        index_entries.append({
            "slug": slug,
            "route_group": route_group,
            "category": category,
            "local_path": str(local_dir) if has_valid_local else "",
            "upstream_url": upstream_url,
            "fork_url": effective_fork_url,
            "head_commit_sha": head_sha,
            "clone_status": clone_status,
            "fork_status": fork_status,
            "error": error_msg,
        })
        if clone_status != "already_cloned" or do_fork:
            print(f"[{route_group}] {slug} -> clone={clone_status} fork={fork_status} sha={head_sha[:8]}")

    for g_user, g_id, route_group, category in GISTS:
        local_dir = scripts_root / f"gist__{g_user}__{g_id}"
        gist_url = f"https://gist.github.com/{g_id}.git"
        clone_status = "skipped"
        head_sha = ""
        error_msg = ""
        if not args.fork_only and not args.skip_clone:
            if (local_dir / ".git").exists():
                clone_status = "already_cloned"
                counts["existing"] += 1
            else:
                code, _, err = run_cmd(["git", "clone", "--depth", "1", gist_url, str(local_dir)], timeout=120)
                if code == 0:
                    clone_status = "cloned"
                    counts["cloned"] += 1
                    append_cleanup_log(cleanup_log, utc_now, f"gist:{g_user}/{g_id}", str(local_dir), gist_url, "github_gist_clone")
                else:
                    clone_status = "clone_failed"
                    error_msg = err[:200]
                    counts["failed"] += 1
        if (local_dir / ".git").exists():
            c_sha, sha_out, _ = run_cmd(["git", "rev-parse", "HEAD"], cwd=local_dir)
            if c_sha == 0:
                head_sha = sha_out
        eid = f"gist-{norm(g_user)}-{g_id[:12]}"
        entry = cat_ids.get(eid) or {"id": eid}
        entry.update({
            "id": eid,
            "status": "approved-reference",
            "name": f"Gist {g_id[:8]} ({g_user})",
            "category": category,
            "author": g_user,
            "upstream_repository": f"https://gist.github.com/{g_user}/{g_id}",
            "upstream_commit": head_sha,
            "local_path": str(local_dir) if (local_dir / ".git").exists() else "",
            "route_group": route_group,
            "clone_status": clone_status,
            "indexed_utc": utc_now,
        })
        if eid not in cat_ids:
            cat["entries"].append(entry)
            cat_ids[eid] = entry
        index_entries.append({
            "slug": f"gist:{g_user}/{g_id}",
            "route_group": route_group,
            "category": category,
            "local_path": str(local_dir),
            "upstream_url": gist_url,
            "head_commit_sha": head_sha,
            "clone_status": clone_status,
            "fork_status": "not_applicable_gist",
            "error": error_msg,
        })
        print(f"[gist] {g_user}/{g_id} -> clone={clone_status} sha={head_sha[:8]}")

    for ref_url, ref_name, category in REFERENCE_URLS:
        eid = f"ref-{norm(ref_name)}"
        entry = cat_ids.get(eid) or {"id": eid}
        entry.update({
            "id": eid,
            "status": "approved-reference",
            "name": ref_name,
            "category": category,
            "upstream_repository": ref_url,
            "route_group": "reference_only",
            "indexed_utc": utc_now,
        })
        if eid not in cat_ids:
            cat["entries"].append(entry)
            cat_ids[eid] = entry
        index_entries.append({
            "slug": ref_name,
            "route_group": "reference_only",
            "category": category,
            "upstream_url": ref_url,
            "clone_status": "reference_only",
            "fork_status": "not_applicable_ref",
        })

    catalog_path.write_text(json.dumps(cat, indent=2), encoding="utf-8")

    forks_list = list(existing_forks.values())
    forks_payload = {
        "schema_version": "1.0.0",
        "generated_utc": utc_now,
        "github_owner": args.owner,
        "dry_run": False,
        "fork_policy": "explicit_fork_slugs_only",
        "scanned_repo_count": len(forks_list),
        "essential_fork_count": sum(1 for f in forks_list if f.get("status") == "forked_and_reanchored"),
        "clone_only_count": sum(1 for f in forks_list if f.get("status") == "clone_only"),
        "unavailable_count": sum(1 for f in forks_list if f.get("status") in ("unavailable_not_found", "empty_upstream_repo")),
        "pending_fork_count": sum(1 for f in forks_list if "pending" in f.get("status", "")),
        "forks": forks_list,
        "skipped": forks_doc.get("payload", {}).get("skipped", []),
    }
    payload_bytes = json.dumps(forks_payload, indent=2).encode("utf-8")
    manifest_sha = hashlib.sha256(payload_bytes).hexdigest()
    forks_path.write_text(json.dumps({"manifest_sha256": manifest_sha, "payload": forks_payload}, indent=2), encoding="utf-8")

    index_doc = {
        "schema_version": "1.0.0",
        "generated_utc": utc_now,
        "fork_policy": "explicit_fork_slugs_only",
        "total_repos": len(REPOS),
        "total_gists": len(GISTS),
        "total_references": len(REFERENCE_URLS),
        "gh_authed": gh_authed,
        "counts": counts,
        "entries": index_entries,
    }
    index_path.write_text(json.dumps(index_doc, indent=2), encoding="utf-8")
    print(f"DONE total_repos={len(REPOS)} total_gists={len(GISTS)} refs={len(REFERENCE_URLS)} counts={counts}")


if __name__ == "__main__":
    main()
