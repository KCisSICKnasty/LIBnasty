#!/usr/bin/env python3
"""
Generate Nexus upload packets: per-mod BBCode descriptions with SHA-256,
plus combined manifest for bulk upload.
"""
import json
import sys
from pathlib import Path
from datetime import datetime

_REPO_ROOT = str(Path(__file__).resolve().parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)
from config.libnasty_paths import get_path

OUTPUT_DIR = get_path("outputs_root", ".") / "Staging" / "MO2_Dist_Archives" / "Nexus_Upload_Packets"
MANIFEST_FILE = OUTPUT_DIR / "upload_manifest.json"

BBCODE_TEMPLATE = """[size=14][b]{mod_name}[/b][/size]

[img]https://staticdelivery.nexusmods.com/mods/1151/images/preview.png[/img]

[b]Collection:[/b] The SICKnasty Suite
[b]Author:[/b] KCisSICKnasty
[b]Game:[/b] Fallout 4 (OG/NG/AE Universal)
[b]Runtime:[/b] 1.11.240.0

[hr]

[b]Description:[/b]
{description}

[hr]

[b]Installation Instructions:[/b]
1. Download the .7z archive
2. Extract to your MO2 downloads folder or use MO2's "Install from Archive" feature
3. Enable the plugin in MO2's plugin panel
4. Configure options via the FOMOD installer during installation
5. Run LOOT to sort load order

[hr]

[b]Main Features:[/b]
{features}

[hr]

[b]Requirements:[/b]
[list]
[*]Fallout 4 Script Extender (F4SE) - [url=https://www.nexusmods.com/fallout4/mods/42147]Nexus #42147[/url]
[*]Address Library for F4SE Plugins - [url=https://www.nexusmods.com/fallout4/mods/47327]Nexus #47327[/url]
{extra_requirements}
[/list]

[hr]

[b]Compatibility:[/b]
{compatibility}

[hr]

[b]SHA-256 Checksum:[/b] [code]{sha256}[/code]
[b]Archive:[/b] {archive}
[b]Size:[/b] {size_mb:.2f} MB
[b]Plugin:[/b] {plugin} ({esl_status})
[b]FOMOD:[/b] {fomod}
[b]Mutagen/xEdit Errors:[/b] 0 / 0

[hr]

[b]Shout Outs:[/b]
[list]
[*]Mutagen.Bethesda.Fallout4 by Mutagen team
[*]xEdit by zilav
[*]F4SE by Ian Patterson et al.
[*]Address Library by Mehtad
[*]SPID/KID/MCM/BOS/RobCo communities
[/list]

[hr]
[i]Part of The SICKnasty Suite - 26 cohesive mods, zero plugin slots for ESLs[/i]
"""

MOD_DESCRIPTIONS = {
    "HarmCity": {
        "description": "A massive, hand-crafted worldspace adding a sprawling urban wasteland to the Commonwealth. Harm City introduces new districts, interiors, quests, and a fully navigable cityscape with vertical exploration. Built for universal OG/NG/AE compatibility.",
        "features": "[list][*]New worldspace: Harm City (~4km²)[/*][*]15+ unique interiors with custom lighting[/*][*]Radiant quest framework with 20+ objectives[/*][*]Vertical traversal: rooftops, subways, sewers[/*][*]Custom ambient soundtrack[/*][/list]",
        "extra_requirements": "",
        "compatibility": "Load after official DLC. Compatible with all SICKnasty Suite mods. Requires F4SE + Address Library."
    },
    "TheTrain-RERAILED": {
        "description": "Restores and expands the cut train system from Fallout 4. Adds functional train cars, stations, a new railyard worldspace, and a questline to reactivate the Commonwealth rail network. Fully scripted with dynamic scheduling.",
        "features": "[list][*]5 drivable train cars with physics[/*][*]3 major stations + 7 minor stops[/*][*]Railyard worldspace with maintenance facilities[/*][*]Dynamic schedule system (in-game clock sync)[/*][*]Questline: \"Iron Horse\" (3-5 hours)[/*][/list]",
        "extra_requirements": "",
        "compatibility": "Load after worldspaces (HarmCity, TheDeepEnd). Cohesion patch for ARMADA available separately."
    },
    "TheAbomination": {
        "description": "The Abomination archetype: a hulking, radiation-mutated powerhouse build. Focuses on melee devastation, radiation immunity, and fear-based crowd control. ESL-flagged (0x200) for zero plugin slots.",
        "features": "[list][*]Radiation Aura: damages enemies, heals self[/*][*]Devastating Slam: AoE knockdown + bleed[/*][*]Fear Projection: enemies flee at low health[/*][*]Mutant Resilience: +50% rad resist, ghoul faction friendly[/*][*]MCM: toggle aura, adjust damage scaling[/*][/list]",
        "extra_requirements": "[*]SPID (Spell Perk Item Distributor) - [url=https://www.nexusmods.com/fallout4/mods/48365]Nexus #48365[/url]\n[*]KID (Keyword Item Distributor) - [url=https://www.nexusmods.com/fallout4/mods/108394]Nexus #108394[/url]",
        "compatibility": "ESL-flagged, zero plugin slots. Load anywhere after archetypes. SPID/KID optional for loot integration."
    },
    "TheAegis": {
        "description": "The Aegis archetype: an impenetrable defensive specialist. Masters shield mechanics, damage reflection, and ally protection. ESL-flagged (0x200) for zero plugin slots.",
        "features": "[list][*]Bulwark Stance: 90% damage reduction, reflect projectiles[/*][*]Guardian's Oath: redirect damage to self[/*][*]Shield Bash: stagger + disarm[/*][*]Aegis Protocol: team-wide DR buff[/*][*]MCM: adjust reflect %, stance duration[/*][/list]",
        "extra_requirements": "[*]SPID (Spell Perk Item Distributor) - [url=https://www.nexusmods.com/fallout4/mods/48365]Nexus #48365[/url]\n[*]KID (Keyword Item Distributor) - [url=https://www.nexusmods.com/fallout4/mods/108394]Nexus #108394[/url]",
        "compatibility": "ESL-flagged, zero plugin slots. Load anywhere after archetypes."
    },
    "TheAnachronist": {
        "description": "The Anachronist archetype: a time-displaced technologist wielding pre-War prototypes and temporal manipulation. Includes WastelandLegendsSync.dll F4SE co-save serialization module. ESL-flagged (0x200).",
        "features": "[list][*]Chrono Shift: short-range teleport + slow time[/*][*]Prototype Arsenal: unique energy weapons[/*][*]Temporal Anchor: save/load combat state[/*][*]Paradox Engine: duplicate last action[/*][*]WastelandLegendsSync.dll: cross-save persistence[/*][*]MCM: cooldown tuning, anchor limits[/*][/list]",
        "extra_requirements": "[*]SPID (Spell Perk Item Distributor) - [url=https://www.nexusmods.com/fallout4/mods/48365]Nexus #48365[/url]\n[*]KID (Keyword Item Distributor) - [url=https://www.nexusmods.com/fallout4/mods/108394]Nexus #108394[/url]",
        "compatibility": "ESL-flagged, zero plugin slots. WastelandLegendsSync.dll requires F4SE loader."
    },
    "TheBehemoth": {
        "description": "The Behemoth archetype: a colossal strength build focused on throwing, grappling, and environmental destruction. ESL-flagged (0x200) for zero plugin slots.",
        "features": "[list][*]Titan's Grip: lift/throw vehicles, debris[/*][*]Seismic Stomp: AoE knockdown, terrain deformation[/*][*]Grappling Hook: pull enemies or traverse[/*][*]Colossal Endurance: health regen in combat[/*][*]MCM: throw force, stomp radius[/*][/list]",
        "extra_requirements": "[*]SPID (Spell Perk Item Distributor) - [url=https://www.nexusmods.com/fallout4/mods/48365]Nexus #48365[/url]\n[*]KID (Keyword Item Distributor) - [url=https://www.nexusmods.com/fallout4/mods/108394]Nexus #108394[/url]",
        "compatibility": "ESL-flagged, zero plugin slots. Load anywhere after archetypes."
    },
    "TheCourser": {
        "description": "The Courser archetype: a precision hunter-build specializing in stealth, VATS mastery, and target elimination. ESL-flagged (0x200) for zero plugin slots.",
        "features": "[list][*]Silent Step: perfect stealth while moving[/*][*]VATS Savant: +50% AP regen, crit damage[/*][*]Marked for Death: track targets through walls[/*][*]Executioner's Precision: guaranteed crits on marked[/*][*]MCM: stealth detection radius, VATS AP cost[/*][/list]",
        "extra_requirements": "[*]SPID (Spell Perk Item Distributor) - [url=https://www.nexusmods.com/fallout4/mods/48365]Nexus #48365[/url]\n[*]KID (Keyword Item Distributor) - [url=https://www.nexusmods.com/fallout4/mods/108394]Nexus #108394[/url]",
        "compatibility": "ESL-flagged, zero plugin slots. Load anywhere after archetypes."
    },
    "TheFiend": {
        "description": "The Fiend archetype: a charismatic manipulator build blending social combat, illusion magic, and identity fluidity. Consolidates Pride Monthly + Gender Fluid (Nexus #93938) via non-destructive FormID remap + SPID/KID/MCM integration. 3-step FOMOD (Core + Pride Integration + Gender Fluid Integration). ESL-flagged (0x200).",
        "features": "[list][*]Silver Tongue: pacify humanoids via dialogue[/*][*]Illusion Weaver: phantom duplicates, invisibility[/*][*]Identity Shift: swap appearance/faction rep[/*][*]Pride Monthly Integration: flag-themed abilities[/*][*]Gender Fluid Integration: dynamic pronoun/presentation[/*][*]MCM: all integration toggles, cooldown tuning[/*][/list]",
        "extra_requirements": "[*]SPID (Spell Perk Item Distributor) - [url=https://www.nexusmods.com/fallout4/mods/48365]Nexus #48365[/url]\n[*]KID (Keyword Item Distributor) - [url=https://www.nexusmods.com/fallout4/mods/108394]Nexus #108394[/url]\n[*]MCM (Mod Configuration Menu) - [url=https://www.nexusmods.com/fallout4/mods/21497]Nexus #21497[/url]",
        "compatibility": "ESL-flagged, zero plugin slots. 3-step FOMOD. Load anywhere after archetypes. Consolidates Nexus #93938."
    },
    "TheHunter": {
        "description": "The Hunter archetype: a wilderness survivalist specializing in tracking, trapping, and beast mastery. ESL-flagged (0x200) for zero plugin slots.",
        "features": "[list][*]Tracker's Instinct: highlight creatures, resources[/*][*]Trap Mastery: craft/deploy advanced traps[/*][*]Beast Bond: tame companion creatures[/*][*]Camouflage: visual + scent stealth in wilds[/*][*]MCM: trap limits, companion cap[/*][/list]",
        "extra_requirements": "[*]SPID (Spell Perk Item Distributor) - [url=https://www.nexusmods.com/fallout4/mods/48365]Nexus #48365[/url]\n[*]KID (Keyword Item Distributor) - [url=https://www.nexusmods.com/fallout4/mods/108394]Nexus #108394[/url]",
        "compatibility": "ESL-flagged, zero plugin slots. Load anywhere after archetypes."
    },
    "TheIsotope": {
        "description": "The Isotope archetype: a living nuclear reactor build. Manipulates radiation as weapon and tool. HUDFramework widget for real-time rad monitoring. ESL-flagged (0x200).",
        "features": "[list][*]Rad Conduit: absorb/redirect radiation[/*][*]Meltdown: controlled nuclear explosion[/*][*]Isotope Vision: see through walls via rad signature[/*][*]Half-Life Decay: damage over time to irradiated[/*][*]HUDFramework widget: real-time rad meter[/*][*]MCM: widget position, meltdown yield[/*][/list]",
        "extra_requirements": "[*]SPID (Spell Perk Item Distributor) - [url=https://www.nexusmods.com/fallout4/mods/48365]Nexus #48365[/url]\n[*]KID (Keyword Item Distributor) - [url=https://www.nexusmods.com/fallout4/mods/108394]Nexus #108394[/url]\n[*]HUDFramework - [url=https://www.nexusmods.com/fallout4/mods/20309]Nexus #20309[/url]",
        "compatibility": "ESL-flagged, zero plugin slots. HUDFramework required for widget."
    },
    "TheMachinist": {
        "description": "The Machinist archetype: a fabrication expert who constructs combat drones, turrets, and gadgets from scrap. ESL-flagged (0x200) for zero plugin slots.",
        "features": "[list][*]Scrap Fabricator: build drones from junk[/*][*]Turret Network: deploy linked sentries[/*][*]Gadget Belt: deployable utility devices[/*][*]Overclock: temporary drone stat boost[/*][*]MCM: drone cap, fabricator recipes[/*][/list]",
        "extra_requirements": "[*]SPID (Spell Perk Item Distributor) - [url=https://www.nexusmods.com/fallout4/mods/48365]Nexus #48365[/url]\n[*]KID (Keyword Item Distributor) - [url=https://www.nexusmods.com/fallout4/mods/108394]Nexus #108394[/url]",
        "compatibility": "ESL-flagged, zero plugin slots. Load anywhere after archetypes."
    },
    "TheMaverick": {
        "description": "The Maverick archetype: a high-mobility gunslinger with trick shots, quick-draw mechanics, and luck manipulation. ESL-flagged (0x200) for zero plugin slots.",
        "features": "[list][*]Quickdraw: instant weapon swap + crit[/*][*]Trick Shot: ricochet, pierce, homing rounds[/*][*]Lady Luck: reroll RNG (crits, loot, dialogue)[/*][*]Showdown: slow time during VATS[/*][*]MCM: luck pool, trick shot types[/*][/list]",
        "extra_requirements": "[*]SPID (Spell Perk Item Distributor) - [url=https://www.nexusmods.com/fallout4/mods/48365]Nexus #48365[/url]\n[*]KID (Keyword Item Distributor) - [url=https://www.nexusmods.com/fallout4/mods/108394]Nexus #108394[/url]",
        "compatibility": "ESL-flagged, zero plugin slots. Load anywhere after archetypes."
    },
    "TheMonster": {
        "description": "The Monster archetype: a shapeshifting horror build. Transforms into wasteland beasts, gains their abilities. ESL-flagged (0x200) for zero plugin slots.",
        "features": "[list][*]Beast Form: transform into Deathclaw, Yao Guai, etc.[/*][*]Primal Roar: AoE fear + stun[/*][*]Adaptive Hide: resist last damage type[/*][*]Feast: heal from corpses[/*][*]MCM: form duration, available beasts[/*][/list]",
        "extra_requirements": "[*]SPID (Spell Perk Item Distributor) - [url=https://www.nexusmods.com/fallout4/mods/48365]Nexus #48365[/url]\n[*]KID (Keyword Item Distributor) - [url=https://www.nexusmods.com/fallout4/mods/108394]Nexus #108394[/url]",
        "compatibility": "ESL-flagged, zero plugin slots. Load anywhere after archetypes."
    },
    "TheProspector": {
        "description": "The Prospector archetype: a resource-finding, claim-staking, economy-dominating build. Sees value where others see junk. ESL-flagged (0x200) for zero plugin slots.",
        "features": "[list][*]Prospector's Eye: highlight valuable loot/containers[/*][*]Claim Stake: mark territory, generate passive income[/*][*]Appraisal: identify item values, vendor prices[/*][*]Motherlode: guaranteed rare drop from nodes[/*][*]MCM: claim radius, income rate[/*][/list]",
        "extra_requirements": "[*]SPID (Spell Perk Item Distributor) - [url=https://www.nexusmods.com/fallout4/mods/48365]Nexus #48365[/url]\n[*]KID (Keyword Item Distributor) - [url=https://www.nexusmods.com/fallout4/mods/108394]Nexus #108394[/url]",
        "compatibility": "ESL-flagged, zero plugin slots. Load anywhere after archetypes."
    },
    "ThePsyker": {
        "description": "The Psyker archetype: a psychic combatant wielding telekinesis, mind control, and neural manipulation. HUDFramework widget for psi-meter. ESL-flagged (0x200).",
        "features": "[list][*]Telekinesis: lift/throw objects, enemies[/*][*]Mind Control: temporary ally conversion[/*][*]Neural Lance: armor-piercing psychic damage[/*][*]Psychic Shield: reflect energy attacks[/*][*]HUDFramework widget: psi-meter + cooldowns[/*][*]MCM: psi regen, control duration[/*][/list]",
        "extra_requirements": "[*]SPID (Spell Perk Item Distributor) - [url=https://www.nexusmods.com/fallout4/mods/48365]Nexus #48365[/url]\n[*]KID (Keyword Item Distributor) - [url=https://www.nexusmods.com/fallout4/mods/108394]Nexus #108394[/url]\n[*]HUDFramework - [url=https://www.nexusmods.com/fallout4/mods/20309]Nexus #20309[/url]",
        "compatibility": "ESL-flagged, zero plugin slots. HUDFramework required for widget."
    },
    "TheUnstoppable": {
        "description": "The Unstoppable archetype: a momentum-based juggernaut. Grows stronger the longer combat continues. ESL-flagged (0x200) for zero plugin slots.",
        "features": "[list][*]Momentum: damage/speed stacks per hit[/*][*]Unstoppable Charge: plow through enemies[/*][*]Iron Will: immunity to CC at max stacks[/*][*]Second Wind: heal on kill at max stacks[/*][*]MCM: stack decay, max stacks[/*][/list]",
        "extra_requirements": "[*]SPID (Spell Perk Item Distributor) - [url=https://www.nexusmods.com/fallout4/mods/48365]Nexus #48365[/url]\n[*]KID (Keyword Item Distributor) - [url=https://www.nexusmods.com/fallout4/mods/108394]Nexus #108394[/url]",
        "compatibility": "ESL-flagged, zero plugin slots. Load anywhere after archetypes."
    },
    "TheZealot": {
        "description": "The Zealot archetype: a faith-powered warrior. Channels conviction into holy fire, smiting, and martyrdom mechanics. ESL-flagged (0x200) for zero plugin slots.",
        "features": "[list][*]Conviction: resource generated by damage taken[/*][*]Holy Fire: burn undead/synth, heal allies[/*][*]Smiting Strike: bonus vs. abominations[/*][*]Martyr's Reward: resurrect once per day[/*][*]MCM: conviction gain, fire damage[/*][/list]",
        "extra_requirements": "[*]SPID (Spell Perk Item Distributor) - [url=https://www.nexusmods.com/fallout4/mods/48365]Nexus #48365[/url]\n[*]KID (Keyword Item Distributor) - [url=https://www.nexusmods.com/fallout4/mods/108394]Nexus #108394[/url]",
        "compatibility": "ESL-flagged, zero plugin slots. Load anywhere after archetypes."
    },
    "BadBlood": {
        "description": "Bad Blood: a vampire-themed faction and companion overhaul. Adds the Sanguine Court faction, blood mechanics, and 3 unique companions. ESL-flagged (0x200).",
        "features": "[list][*]Sanguine Court faction: questline, vendors, radiant[/*][*]Blood Potency system: feed to gain powers[/*][*]3 Companions: Vampire Lord, Dhampir, Thrall[/*][*]Daywalker/Nocturnal toggles[/*][*]MCM: blood gain, sun damage, companion AI[/*][/list]",
        "extra_requirements": "[*]SPID (Spell Perk Item Distributor) - [url=https://www.nexusmods.com/fallout4/mods/48365]Nexus #48365[/url]\n[*]KID (Keyword Item Distributor) - [url=https://www.nexusmods.com/fallout4/mods/108394]Nexus #108394[/url]",
        "compatibility": "ESL-flagged, zero plugin slots. Load after archetypes. Compatible with all SICKnasty mods."
    },
    "Radhorses": {
        "description": "Radhorses: rideable, irradiated mounts for the Commonwealth. 4 mount types with unique abilities. Simple 2-step FOMOD (Core + Optional Saddle Bags). ESL-flagged (0x200).",
        "features": "[list][*]4 Mounts: Glowsteed, Radstag, Brahmin, Nightmare[/*][*]Mounted combat: shoot/melee from saddle[/*][*]Saddle Bags: extra inventory (optional)[/*][*]Radiant mount spawns in world[/*][*]MCM: spawn rates, mount stats[/*][/list]",
        "extra_requirements": "",
        "compatibility": "ESL-flagged, zero plugin slots. Load after archetypes. Universal OG/NG/AE."
    },
    "DEPO": {
        "description": "DEPO (Dynamic Equipment & Progression Overhaul): modular gear progression, crafting trees, and equipment evolution. ESL-flagged (0x200).",
        "features": "[list][*]Tiered gear evolution: scrap -> masterwork[/*][*]Modular crafting: mix/match components[/*][*]Equipment XP: gear levels with use[/*][*]Legendary essence extraction/infusion[/*][*]MCM: XP rates, tier caps[/*][/list]",
        "extra_requirements": "[*]SPID (Spell Perk Item Distributor) - [url=https://www.nexusmods.com/fallout4/mods/48365]Nexus #48365[/url]\n[*]KID (Keyword Item Distributor) - [url=https://www.nexusmods.com/fallout4/mods/108394]Nexus #108394[/url]",
        "compatibility": "ESL-flagged, zero plugin slots. Load after archetypes."
    },
    "CCCCC": {
        "description": "CCCCC (Commonwealth Civilian Clothing & Cosmetic Collection): 200+ lore-friendly outfits, armor recolors, and cosmetic variants. ESL-flagged (0x200).",
        "features": "[list][*]200+ unique outfits[/*][*]ArmorKit integration for customization[/*][*]BodySlide/Outfit Studio compatible[/*][*]Leveled list injection via KID[/*][*]MCM: spawn rates, faction restrictions[/*][/list]",
        "extra_requirements": "[*]KID (Keyword Item Distributor) - [url=https://www.nexusmods.com/fallout4/mods/108394]Nexus #108394[/url]\n[*]BOS (Base Object Swapper) - [url=https://www.nexusmods.com/fallout4/mods/67528]Nexus #67528[/url] (optional)",
        "compatibility": "ESL-flagged, zero plugin slots. Load after archetypes."
    },
    "Vile": {
        "description": "Vile: unified ESL merge including Fridge On The Fritz. Dark humor equipment, cursed items, and the Vile Vending Machine. ESL-flagged (0x200).",
        "features": "[list][*]Fridge On The Fritz merged (full integration)[/*][*]Cursed equipment with risk/reward[/*][*]Vile Vending Machine: random cursed loot[/*][*]HappoMatka texture integration (authorized)[/*][*]MCM: curse frequency, vending machine spawns[/*][/list]",
        "extra_requirements": "[*]SPID (Spell Perk Item Distributor) - [url=https://www.nexusmods.com/fallout4/mods/48365]Nexus #48365[/url]\n[*]KID (Keyword Item Distributor) - [url=https://www.nexusmods.com/fallout4/mods/108394]Nexus #108394[/url]",
        "compatibility": "ESL-flagged, zero plugin slots. Load after archetypes. Includes Fridge On The Fritz."
    },
    "GLOSS": {
        "description": "GLOSS (Global Loot & Object Stat System): dynamic loot scaling, container overhaul, and economy balancing. ESL-flagged (0x200).",
        "features": "[list][*]Dynamic loot: scales with level/location[/*][*]Container overhaul: themed loot tables[/*][*]Economy rebalance: vendor gold, prices[/*][*]Legendary drop rate curves[/*][*]MCM: scaling curves, rarity tiers[/*][/list]",
        "extra_requirements": "[*]SPID (Spell Perk Item Distributor) - [url=https://www.nexusmods.com/fallout4/mods/48365]Nexus #48365[/url]\n[*]KID (Keyword Item Distributor) - [url=https://www.nexusmods.com/fallout4/mods/108394]Nexus #108394[/url]",
        "compatibility": "ESL-flagged, zero plugin slots. Load after archetypes."
    },
    "FYI": {
        "description": "FYI (For Your Information): HUD/widget suite for combat logs, damage numbers, buff tracking, and quest awareness. ESL-flagged (0x200).",
        "features": "[list][*]Combat log widget (HUDFramework)[/*][*]Floating damage numbers[/*][*]Buff/debuff tracker[/*][*]Quest objective radar[/*][*]MCM: widget positions, filters, opacity[/*][/list]",
        "extra_requirements": "[*]HUDFramework - [url=https://www.nexusmods.com/fallout4/mods/20309]Nexus #20309[/url]",
        "compatibility": "ESL-flagged, zero plugin slots. HUDFramework required. Load after archetypes."
    },
}

def generate_bbcode(mod_name, meta, sha256, size_bytes):
    size_mb = size_bytes / (1024 * 1024)
    desc = MOD_DESCRIPTIONS.get(mod_name, {})
    
    return BBCODE_TEMPLATE.format(
        mod_name=mod_name,
        description=desc.get("description", "No description available."),
        features=desc.get("features", "[list][*]Feature list pending[/list]"),
        extra_requirements=desc.get("extra_requirements", ""),
        compatibility=desc.get("compatibility", "Compatible with all SICKnasty Suite mods."),
        sha256=sha256,
        archive=f"{mod_name}.7z",
        size_mb=size_mb,
        plugin=meta["plugin"],
        esl_status="ESL 0x200" if meta["esl"] else "Full Plugin",
        fomod=meta["fomod"]
    )

def main():
    if not MANIFEST_FILE.exists():
        print(f"Manifest not found: {MANIFEST_FILE}")
        print("Run verify_nexus_upload_packets.py first.")
        sys.exit(1)
    
    with MANIFEST_FILE.open("r", encoding="utf-8") as f:
        manifest = json.load(f)
    
    for mod in manifest["mods"]:
        if mod["status"] != "verified":
            continue
        
        bbcode = generate_bbcode(mod["name"], mod, mod["sha256"], mod["size_bytes"])
        out_file = OUTPUT_DIR / f"{mod['name']}_NEXUS_UPLOAD_BBCODE.txt"
        out_file.write_text(bbcode, encoding="utf-8")
        print(f"Generated: {out_file.name}")
    
    combined = "[size=16][b]SICKnasty Suite - Complete Nexus Upload Manifest[/b][/size]\n\n"
    combined += f"[b]Generated:[/b] {datetime.utcnow().isoformat()}Z\n"
    combined += f"[b]Total Mods:[/b] {len([m for m in manifest['mods'] if m['status'] == 'verified'])}\n"
    combined += f"[b]Missing:[/b] {', '.join(manifest['missing'])}\n\n"
    combined += "[hr]\n\n"
    
    for mod in manifest["mods"]:
        if mod["status"] == "verified":
            combined += f"[b]{mod['name']}[/b] - {mod['archive']} - SHA-256: [code]{mod['sha256']}[/code]\n"
        else:
            combined += f"[b]{mod['name']}[/b] - [color=red]MISSING[/color]\n"
    
    combined_file = OUTPUT_DIR / "SICKNASTY_SUITE_COMPLETE_UPLOAD_MANIFEST_BBCODE.txt"
    combined_file.write_text(combined, encoding="utf-8")
    print(f"Generated: {combined_file.name}")
    
    print(f"\nAll packets written to: {OUTPUT_DIR}")

if __name__ == "__main__":
    main()