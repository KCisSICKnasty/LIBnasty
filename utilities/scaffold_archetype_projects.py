import argparse
import datetime
import hashlib
import json
import os
import sys
from pathlib import Path

_REPO_ROOT = str(Path(__file__).resolve().parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)
from config.libnasty_paths import get_path


def write_json(path: Path, data: dict):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")


def write_file(path: Path, content: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description="Scaffold 15 archetype projects per toolchain plan Phase 3")
    parser.add_argument("--root", default=str(get_path("workspace_root", ".")))
    parser.add_argument("--manifest", default=str(get_path("script_library", ".") / "archetype_scaffold_manifest.json"))
    args = parser.parse_args()

    root = Path(args.root)
    utc_now = datetime.datetime.now(datetime.timezone.utc).isoformat()

    projects = {
        "the anachronist": {
            "type": "KID",
            "features": ["temporal_relic_gear", "material_editor_bgsm"],
            "frameworks": ["KID", "Material-Editor"]
        },
        "the behemoth": {
            "type": "ANIMATION",
            "features": ["hkxcmd_hitframe_stagger", "balance_simulator_heavy_melee"],
            "frameworks": ["hkxcmd", "balance_simulator"]
        },
        "the courser": {
            "type": "CPP_F4SE",
            "features": ["commonlibf4_addresslib_sup_hooks", "reflex_time_dilation"],
            "frameworks": ["CommonLibF4", "Address Library", "SUP F4SE"]
        },
        "the fiend": {
            "type": "ROBCO_SPID",
            "features": ["robco_patcher_spid_distribution", "chem_raider_perks_npc_injection"],
            "frameworks": ["RobCo Patcher", "SPID"]
        },
        "the hunter": {
            "type": "CREATURE",
            "features": ["hkxcmd_tripod_pynifly_trophy", "spid_creature_keywords"],
            "frameworks": ["hkxcmd", "PyNifly", "SPID"]
        },
        "the isotope": {
            "type": "HUD_RADIATION",
            "features": ["hudframework_fallui_radiation_meter", "material_editor_glow_bgsm", "balance_simulator_rad_aura"],
            "frameworks": ["HUDFramework", "FallUI", "Material-Editor", "balance_simulator"]
        },
        "the machinist": {
            "type": "KID_COBJ",
            "features": ["kid_weapon_armor_attachment", "mutagen_synthesizer_cobj_batch"],
            "frameworks": ["KID", "MutagenSynthesizer"]
        },
        "the maverick": {
            "type": "ROBCO_LLOS",
            "features": ["robco_patcher_llos_injection", "outfit_studio_sliderset_xml"],
            "frameworks": ["RobCo Patcher", "LLOS", "Outfit Studio"]
        },
        "the monster": {
            "type": "SYNTHEBD_MORPH",
            "features": ["synthebd_morph_texture_distribution", "deepseek_body_part_data_audit"],
            "frameworks": ["SynthEBD", "DeepSeek-R1"]
        },
        "the prospector": {
            "type": "BOS_LLOS_KID",
            "features": ["bos_container_clutter_swap", "llos_loot_table", "kid_scrap_relic_tags"],
            "frameworks": ["BOS", "LLOS", "KID"]
        },
        "the psyker": {
            "type": "HUD_PSYCHIC",
            "features": ["hudframework_psychic_heat_gauge", "mutagen_synthesizer_spel_mgef_chain", "sup_f4se_array_math"],
            "frameworks": ["HUDFramework", "MutagenSynthesizer", "SUP F4SE"]
        },
        "the unstoppable": {
            "type": "PAPYRUS_PROFILER",
            "features": ["papyrus_frame_time_profiler", "dr_stagger_threshold_simulation"],
            "frameworks": ["Papyrus Profiler", "balance_simulator"]
        },
        "the zealot": {
            "type": "SPID_ROBCO",
            "features": ["spid_robco_faction_cultist_perk_spell", "outfit_studio_armor_weight_slider"],
            "frameworks": ["SPID", "RobCo Patcher", "Outfit Studio"]
        },
        "the abomination": {
            "type": "SYNTHEBD_DISMEMBERMENT",
            "features": ["synthebd_bgspartdata_dismemberment", "classic_crashlog_watch"],
            "frameworks": ["SynthEBD", "CLASSIC"]
        },
        "the aegis": {
            "type": "OUTFIT_STUDIO_ARMOR",
            "features": ["outfit_studio_sliderset_xml", "flux_pbr_dds_texconv", "dr_cap_simulator"],
            "frameworks": ["Outfit Studio", "FLUX", "texconv", "balance_simulator"]
        }
    }

    scaffolded = []

    for project_name, config in projects.items():
        proj_dir = root / project_name
        data_dir = proj_dir / "Data"
        scripts_dir = data_dir / "Scripts" / "Source" / "User"
        interface_dir = data_dir / "Interface"

        scribe_toml = f"""[project]
name = "{project_name}"
author = "SICKnasty"
game = "Fallout4"
output = "Data/Scripts"

[compile]
flags = ["-O", "-optimize", "-import=Data/Scripts/Source"]
include_dirs = ["Data/Scripts/Source"]

[lint]
enabled = true
strict = true
"""
        write_file(data_dir / "Scripts" / "scribe.toml", scribe_toml)
        scaffolded.append(str(data_dir / "Scripts" / "scribe.toml"))

        ppj = {
            "name": project_name,
            "author": "SICKnasty",
            "game": "Fallout4",
            "version": "1.0.0",
            "sourceDir": "Data/Scripts/Source",
            "outputDir": "Data/Scripts",
            "flags": ["-O", "-optimize"],
            "importPaths": ["Data/Scripts/Source"],
            "dependencies": []
        }
        write_json(data_dir / "Scripts" / f"{project_name.replace(' ', '_')}.ppj", ppj)
        scaffolded.append(str(data_dir / "Scripts" / f"{project_name.replace(' ', '_')}.ppj"))

        if config["type"] in ["HUD_RADIATION", "HUD_PSYCHIC"]:
            hud_xml = f"""<?xml version="1.0" encoding="utf-8"?>
<widget name="{project_name.replace(' ', '_')}_Widget" version="1">
    <rect x="0" y="0" width="200" height="50" />
    <text name="ValueText" font="HUDFont" fontsize="18" color="#FFFFFF" />
    <bar name="MeterBar" width="180" height="20" fillColor="#39FF14" backgroundColor="#1A1A1A" />
    <script src="Scripts/Source/User/{project_name.replace(' ', '_')}_HUDWidget.psc" />
</widget>
"""
            write_file(interface_dir / "HUDFramework" / "Widgets" / f"{project_name.replace(' ', '_')}_Widget.xml", hud_xml)
            scaffolded.append(str(interface_dir / "HUDFramework" / "Widgets" / f"{project_name.replace(' ', '_')}_Widget.xml"))

        if config["type"] in ["KID", "KID_COBJ", "BOS_LLOS_KID"]:
            kid_ini = f"""[General]
bEnableLogging=1
LogLevel=2

[Keywords]
; Add custom keywords here
; Format: KeywordEditorID=FormKey
; Example: MyCustomKeyword=MyPlugin.esm:0x00012345

[Distributions]
; SPID/KID distribution rules
; FormList=Keyword,Chance,Level
"""
            write_file(proj_dir / "KID_Distribution.ini", kid_ini)
            scaffolded.append(str(proj_dir / "KID_Distribution.ini"))

        if config["type"] in ["ROBCO_SPID", "ROBCO_LLOS", "SPID_ROBCO", "ROBCO_PATCHER"]:
            robco_json = {
                "patches": [
                    {
                        "target": "NPC_",
                        "operation": "AddKeyword",
                        "keyword": f"{project_name.replace(' ', '_')}_FactionKeyword",
                        "conditions": []
                    }
                ],
                "version": "1.0.0"
            }
            write_json(proj_dir / "RobCo_Patches.json", robco_json)
            scaffolded.append(str(proj_dir / "RobCo_Patches.json"))

        if config["type"] in ["CPP_F4SE"]:
            cmake = f"""cmake_minimum_required(VERSION 3.20)
project({project_name.replace(' ', '_')} VERSION 1.0.0 LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

find_package(CommonLibF4 REQUIRED)
find_package(AddressLibrary REQUIRED)

add_library({project_name.replace(' ', '_')} SHARED
    src/Plugin.cpp
    src/Hooks.cpp
)

target_link_libraries({project_name.replace(' ', '_')} PRIVATE
    CommonLibF4::CommonLibF4
    AddressLibrary::AddressLibrary
)

target_include_directories({project_name.replace(' ', '_')} PRIVATE
    ${{CMAKE_CURRENT_SOURCE_DIR}}/include
)

set_target_properties({project_name.replace(' ', '_')} PROPERTIES
    OUTPUT_NAME "{project_name.replace(' ', '_')}"
    PREFIX ""
    SUFFIX ".dll"
)
"""
            write_file(proj_dir / "CMakeLists.txt", cmake)
            scaffolded.append(str(proj_dir / "CMakeLists.txt"))

            write_file(proj_dir / "src" / "Plugin.cpp", f"""#include <CommonLibF4/Plugin.h>

namespace {project_name.replace(' ', '_')}

extern "C" __declspec(dllexport) bool F4SEPlugin_Query(const F4SE::QueryInterface* a_query, F4SE::PluginInfo* a_info)
{{
    a_info->infoVersion = F4SE::PluginInfo::kVersion;
    a_info->name = "{project_name.replace(' ', '_')}";
    a_info->version = 1;
    return true;
}}

extern "C" __declspec(dllexport) bool F4SEPlugin_Load(const F4SE::LoadInterface* a_load)
{{
    F4SE::Init(a_load);
    return true;
}}
""")
            scaffolded.append(str(proj_dir / "src" / "Plugin.cpp"))

        if config["type"] in ["CREATURE", "ANIMATION"]:
            hkx_template = f"""<!-- {project_name} animation annotations -->
<!-- HitFrame events for stagger/impact timing -->
<annotation name="HitFrame" frame="12" />
<annotation name="StaggerStart" frame="15" />
<annotation name="StaggerEnd" frame="30" />
<annotation name="SoundFootstep" frame="8" />
<annotation name="SoundFootstep" frame="24" />
"""
            write_file(proj_dir / "AnimationAnnotations.xml", hkx_template)
            scaffolded.append(str(proj_dir / "AnimationAnnotations.xml"))

        if config["type"] in ["SYNTHEBD_MORPH", "SYNTHEBD_DISMEMBERMENT"]:
            synthebd = {
                "morphs": [],
                "dismemberment": {
                    "partData": [],
                    "partitions": []
                },
                "textures": {}
            }
            write_json(proj_dir / "SynthEBD_Config.json", synthebd)
            scaffolded.append(str(proj_dir / "SynthEBD_Config.json"))

        if config["type"] in ["OUTFIT_STUDIO_ARMOR"]:
            slider_xml = f"""<?xml version="1.0" encoding="utf-8"?>
<SliderSet name="{project_name.replace(' ', '_')}_Armor">
    <Slider name="Weight" min="0.0" max="100.0" default="50.0" />
    <Slider name="Coverage" min="0.0" max="100.0" default="75.0" />
    <Slider name="Detail" min="0.0" max="100.0" default="60.0" />
</SliderSet>
"""
            write_file(proj_dir / "SliderSet.xml", slider_xml)
            scaffolded.append(str(proj_dir / "SliderSet.xml"))

        mutagen_spec = {
            "pluginName": f"{project_name.replace(' ', '_')}_Core.esp",
            "eslFlag": True,
            "author": "SICKnasty",
            "description": f"Core records for {project_name}",
            "keywords": [
                {"edid": f"{project_name.replace(' ', '_').upper()}_Kw_Main", "colorHex": "#39FF14"}
            ],
            "actorValues": [],
            "magicEffects": [],
            "spells": [],
            "perks": [],
            "constructibleObjects": [],
            "leveledItems": []
        }
        write_json(proj_dir / f"{project_name.replace(' ', '_')}_Core.json", mutagen_spec)
        scaffolded.append(str(proj_dir / f"{project_name.replace(' ', '_')}_Core.json"))

    payload = {
        "schema_version": "1.0.0",
        "generated_utc": utc_now,
        "projects": list(projects.keys()),
        "files_created": scaffolded
    }
    manifest_sha256 = hashlib.sha256(json.dumps(payload, indent=2, sort_keys=True).encode("utf-8")).hexdigest().lower()
    envelope = {"manifest_sha256": manifest_sha256, "payload": payload}
    write_json(Path(args.manifest), envelope)

    print(f"Scaffolded {len(projects)} archetype projects")
    print(f"Files created: {len(scaffolded)}")
    print(f"Manifest: {args.manifest}")
    print(f"Manifest SHA-256: {manifest_sha256}")


if __name__ == "__main__":
    main()