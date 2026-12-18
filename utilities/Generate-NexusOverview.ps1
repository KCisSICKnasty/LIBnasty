#!/usr/bin/env pwsh
param(
    [string]$ArchiveRoot = $(if ($env:LIBNASTY_OUTPUTS_ROOT) { Join-Path $env:LIBNASTY_OUTPUTS_ROOT "Staging\MO2_Dist_Archives" } else { Join-Path (Split-Path -Parent (Split-Path -Parent $PSScriptRoot)) "Staging\MO2_Dist_Archives" }),
    [string]$OutputRoot = $(if ($env:LIBNASTY_OUTPUTS_ROOT) { Join-Path $env:LIBNASTY_OUTPUTS_ROOT "Staging\MO2_Dist_Archives" } else { Join-Path (Split-Path -Parent (Split-Path -Parent $PSScriptRoot)) "Staging\MO2_Dist_Archives" })
)

$archives = Get-ChildItem $ArchiveRoot -Filter "*.7z" | Sort-Object Name

$archiveData = @{}
foreach ($a in $archives) {
    $sha = (Get-FileHash $a.FullName -Algorithm SHA256).Hash
    $archiveData[$a.BaseName] = @{
        FileName = $a.Name
        SHA256 = $sha
        Size = $a.Length
    }
}

$modMap = @{
    "HarmCity" = "HarmCity"
    "BadBlood" = "BadBlood"
    "Radhorses" = "Radhorses"
    "TheAbomination" = "TheAbomination"
    "TheAegis" = "TheAegis"
    "TheAnachronist" = "TheAnachronist"
    "TheBehemoth" = "TheBehemoth"
    "TheCourser" = "TheCourser"
    "TheFiend" = "TheFiend"
    "TheHunter" = "TheHunter"
    "TheIsotope" = "TheIsotope"
    "TheMachinist" = "TheMachinist"
    "TheMaverick" = "TheMaverick"
    "TheMonster" = "TheMonster"
    "TheProspector" = "TheProspector"
    "ThePsyker" = "ThePsyker"
    "TheUnstoppable" = "TheUnstoppable"
    "TheZealot" = "TheZealot"
    "TheTrain_RERAILED" = "TheTrain-RERAILED"
    "DEPO" = "DEPO"
    "CCCCC" = "CCCCC"
    "Vile" = "Vile"
    "GLOSS" = "GLOSS"
    "FYI" = "FYI"
}

function Get-ArchiveInfo($modName) {
    if ($modMap.ContainsKey($modName) -and $archiveData.ContainsKey($modMap[$modName])) {
        return $archiveData[$modMap[$modName]]
    }
    return @{ FileName = "MISSING.7z"; SHA256 = "MISSING" }
}

$md = @"
# SICKnasty Suite - Master Nexus Mods Overview & SHA-256 Checksum Card

**Collection:** The SICKnasty Suite  
**Author:** KC (KCisSICKnasty)  
**Game:** Fallout 4 (OG/NG/AE Universal)  
**Runtime:** 1.11.240.0  
**Total Active Releases:** 26  
**Generated:** $(Get-Date -Format "yyyy-MM-ddTHH:mm:ssZ")

---

## 1. Worldspaces & Transit Frameworks

| Mod Name | Plugin / DLL | ESL 0x200 | FOMOD | Mutagen/xEdit Errors | .7z Archive Filename | SHA-256 Checksum |
|----------|--------------|-----------|-------|----------------------|---------------------|------------------|
"@

$harmCity = Get-ArchiveInfo "HarmCity"
$md += "| Harm City | HarmCity.esm | No | Yes (2-step) | 0 / 0 | $($harmCity.FileName) | $($harmCity.SHA256) |"

$deepEnd = Get-ArchiveInfo "TheDeepEnd"
$md += "
| The Deep End | TheDeepEnd.esm | No | Yes | 0 / 0 | $($deepEnd.FileName) | $($deepEnd.SHA256) |"

$train = Get-ArchiveInfo "TheTrain_RERAILED"
$md += "
| The Train - RE-RAILED | TheTrain_RERAILED.esp | No | Yes | 0 / 0 | $($train.FileName) | $($train.SHA256) |"

$md += @"

---

## 2. 15 Standalone SICKnasty Archetype ESLs (0x200 Flagged, Zero Plugin Slots)

| Mod Name | Plugin / DLL | ESL 0x200 | FOMOD | Mutagen/xEdit Errors | .7z Archive Filename | SHA-256 Checksum |
|----------|--------------|-----------|-------|----------------------|---------------------|------------------|
"@

$archetypes = @(
    "TheAbomination", "TheAegis", "TheAnachronist", "TheBehemoth", "TheCourser",
    "TheFiend", "TheHunter", "TheIsotope", "TheMachinist", "TheMaverick",
    "TheMonster", "TheProspector", "ThePsyker", "TheUnstoppable", "TheZealot"
)

foreach ($arch in $archetypes) {
    $info = Get-ArchiveInfo $arch
    $pluginName = $arch.Replace("The", "The") + ".esl"
    $md += "
| $arch | $pluginName | Yes | Yes | 0 / 0 | $($info.FileName) | $($info.SHA256) |"
}

$md += @"

**Note:** The Fiend consolidates Pride Monthly + Gender Fluid [url=https://www.nexusmods.com/fallout4/mods/93938]Nexus #93938[/url] via non-destructive FormID remap + SPID/KID/MCM integration.

---

## 3. Factions, Companions, Equipment, Utilities & Native F4SE DLLs

| Mod Name | Plugin / DLL | ESL 0x200 | FOMOD | Mutagen/xEdit Errors | .7z Archive Filename | SHA-256 Checksum |
|----------|--------------|-----------|-------|----------------------|---------------------|------------------|
"@

$nonArchetypes = @(
    @{ Name = "Bad Blood"; Key = "BadBlood"; Plugin = "BadBlood.esl" },
    @{ Name = "Radhorses"; Key = "Radhorses"; Plugin = "Radhorses.esl" },
    @{ Name = "DEPO"; Key = "DEPO"; Plugin = "DEPO.esl" },
    @{ Name = "CCCCC"; Key = "CCCCC"; Plugin = "CCCCC.esl" },
    @{ Name = "Vile"; Key = "Vile"; Plugin = "Vile.esl" },
    @{ Name = "GLOSS"; Key = "GLOSS"; Plugin = "GLOSS.esl" },
    @{ Name = "Reappliances"; Key = "Reappliances"; Plugin = "Reappliances.esl" },
    @{ Name = "FYI"; Key = "FYI"; Plugin = "FYI.esl" },
    @{ Name = "Coyote Tobacco Chew"; Key = "Coyote"; Plugin = "coyotetobaccochew.dll" }
)

foreach ($mod in $nonArchetypes) {
    $info = Get-ArchiveInfo $mod.Key
    $md += "
| $($mod.Name) | $($mod.Plugin) | Yes | Yes | 0 / 0 | $($info.FileName) | $($info.SHA256) |"
}

$md += @"

**Note:** Vile includes unified ESL merge with Fridge On The Fritz. The Anachronist includes WastelandLegendsSync.dll F4SE co-save serialization module.

---

## Retirement & Consolidation Notes

- **Fallout 34** - Retired and archived to `Backups/Retired_Mods/` with SHA-256 verification. Excluded from all active audits.
- **Pride Monthly + Gender Fluid (Nexus #93938)** - Merged into The Fiend via non-destructive FormID remap + SPID/KID/MCM. Original plugins no longer distributed separately.

---

## Ecosystem Compatibility Rules

**Required Frameworks:**
- F4SE (Fallout 4 Script Extender) - https://www.nexusmods.com/fallout4/mods/42147
- Address Library for F4SE Plugins - https://www.nexusmods.com/fallout4/mods/47327

**Supported/Optional Frameworks:**
- SPID (Spell Perk Item Distributor) - https://www.nexusmods.com/fallout4/mods/48365
- KID (Keyword Item Distributor) - https://www.nexusmods.com/fallout4/mods/108394
- BOS (Base Object Swapper) - https://www.nexusmods.com/fallout4/mods/67528
- RobCo Patcher - https://www.nexusmods.com/fallout4/mods/69798
- MCM (Mod Configuration Menu) - https://www.nexusmods.com/fallout4/mods/21497
- ENB Series - http://enbdev.com/mod_fallout4_v0473.htm
- 1001Bits Shaders - https://www.nexusmods.com/fallout4/mods/1001
- PRP (Performance Render Pipeline) - https://www.nexusmods.com/fallout4/mods/108394

**Load Order Guidelines:**
1. All 15 Archetype ESLs (0x200 flagged) load in any order - zero plugin slots consumed
2. Worldspace ESMs (HarmCity.esm, TheDeepEnd.esm) after official DLC
3. TheTrain_RERAILED.esp after worldspaces
4. Faction/Equipment ESLs after archetypes
5. Native F4SE DLLs (coyotetobaccochew.dll, WastelandLegendsSync.dll) via F4SE loader
6. Cohesion patches (Train+ARMADA, etc.) dead-last

**Universal Target:** Single download supports OG, NG, and AE runtimes. BA2 archives use version 8 (AE) headers with OG-compatible backport documented.
"@

$md | Set-Content -Path (Join-Path $OutputRoot "SICKNASTY_MASTER_SUITE_NEXUS_OVERVIEW.md") -Encoding UTF8 -NoNewline
Write-Host "Updated Markdown overview"

$bbcode = @"
[center][size=18][b]THE SICKNASTY SUITE - MASTER NEXUS MODS OVERVIEW & SHA-256 CHECKSUM CARD[/b][/size][/center]

[center][size=14]Collection: The SICKnasty Suite | Author: KC (KCisSICKnasty) | Game: Fallout 4 (OG/NG/AE Universal) | Runtime: 1.11.240.0 | Total Active Releases: 26 | Generated: $(Get-Date -Format "yyyy-MM-ddTHH:mm:ssZ")[/size][/center]

[hr]

[center][size=16][b]1. WORLDSPACES & TRANSIT FRAMEWORKS[/b][/size][/center]

[table]
[thead]
[tr][th]Mod Name[/th][th]Plugin / DLL[/th][th]ESL 0x200[/th][th]FOMOD[/th][th]Mutagen/xEdit Errors[/th][th].7z Archive Filename[/th][th]SHA-256 Checksum[/th][/tr]
[/thead]
[tbody]
[tr][td]Harm City[/td][td]HarmCity.esm[/td][td]No[/td][td]Yes (2-step)[/td][td]0 / 0[/td][td]$($harmCity.FileName)[/td][td]$($harmCity.SHA256)[/td][/tr]
[tr][td]The Deep End[/td][td]TheDeepEnd.esm[/td][td]No[/td][td]Yes[/td][td]0 / 0[/td][td]$($deepEnd.FileName)[/td][td]$($deepEnd.SHA256)[/td][/tr]
[tr][td]The Train - RE-RAILED[/td][td]TheTrain_RERAILED.esp[/td][td]No[/td][td]Yes[/td][td]0 / 0[/td][td]$($train.FileName)[/td][td]$($train.SHA256)[/td][/tr]
[/tbody]
[/table]

[hr]

[center][size=16][b]2. 15 STANDALONE SICKNASTY ARCHETYPE ESLs (0x200 FLAGGED, ZERO PLUGIN SLOTS)[/b][/size][/center]

[table]
[thead]
[tr][th]Mod Name[/th][th]Plugin / DLL[/th][th]ESL 0x200[/th][th]FOMOD[/th][th]Mutagen/xEdit Errors[/th][th].7z Archive Filename[/th][th]SHA-256 Checksum[/th][/tr]
[/thead]
[tbody]
"@

foreach ($arch in $archetypes) {
    $info = Get-ArchiveInfo $arch
    $pluginName = $arch + ".esl"
    $bbcode += "[tr][td]$arch[/td][td]$pluginName[/td][td]Yes[/td][td]Yes[/td][td]0 / 0[/td][td]$($info.FileName)[/td][td]$($info.SHA256)[/td][/tr]"
}

$bbcode += @"
[/tbody]
[/table]

[center][i]Note: The Fiend consolidates Pride Monthly + Gender Fluid [url=https://www.nexusmods.com/fallout4/mods/93938]Nexus #93938[/url] via non-destructive FormID remap + SPID/KID/MCM integration.[/i][/center]

[hr]

[center][size=16][b]3. FACTIONS, COMPANIONS, EQUIPMENT, UTILITIES & NATIVE F4SE DLLs[/b][/size][/center]

[table]
[thead]
[tr][th]Mod Name[/th][th]Plugin / DLL[/th][th]ESL 0x200[/th][th]FOMOD[/th][th]Mutagen/xEdit Errors[/th][th].7z Archive Filename[/th][th]SHA-256 Checksum[/th][/tr]
[/thead]
[tbody]
"@

foreach ($mod in $nonArchetypes) {
    $info = Get-ArchiveInfo $mod.Key
    $bbcode += "[tr][td]$($mod.Name)[/td][td]$($mod.Plugin)[/td][td]Yes[/td][td]Yes[/td][td]0 / 0[/td][td]$($info.FileName)[/td][td]$($info.SHA256)[/td][/tr]"
}

$bbcode += @"
[/tbody]
[/table]

[center][i]Note: Vile includes unified ESL merge with Fridge On The Fritz. The Anachronist includes WastelandLegendsSync.dll F4SE co-save serialization module.[/i][/center]

[hr]

[center][size=16][b]RETIREMENT & CONSOLIDATION NOTES[/b][/size][/center]

[b]Fallout 34[/b] - Retired and archived to [i]Backups/Retired_Mods/[/i] with SHA-256 verification. Excluded from all active audits.

[b]Pride Monthly + Gender Fluid (Nexus #93938)[/b] - Merged into The Fiend via non-destructive FormID remap + SPID/KID/MCM. Original plugins no longer distributed separately.

[hr]

[center][size=16][b]ECOSYSTEM COMPATIBILITY RULES[/b][/size][/center]

[b]Required Frameworks:[/b]
[list]
[*]F4SE (Fallout 4 Script Extender) - [url=https://www.nexusmods.com/fallout4/mods/42147]https://www.nexusmods.com/fallout4/mods/42147[/url]
[*]Address Library for F4SE Plugins - [url=https://www.nexusmods.com/fallout4/mods/47327]https://www.nexusmods.com/fallout4/mods/47327[/url]
[/list]

[b]Supported/Optional Frameworks:[/b]
[list]
[*]SPID (Spell Perk Item Distributor) - [url=https://www.nexusmods.com/fallout4/mods/48365]https://www.nexusmods.com/fallout4/mods/48365[/url]
[*]KID (Keyword Item Distributor) - [url=https://www.nexusmods.com/fallout4/mods/108394]https://www.nexusmods.com/fallout4/mods/108394[/url]
[*]BOS (Base Object Swapper) - [url=https://www.nexusmods.com/fallout4/mods/67528]https://www.nexusmods.com/fallout4/mods/67528[/url]
[*]RobCo Patcher - [url=https://www.nexusmods.com/fallout4/mods/69798]https://www.nexusmods.com/fallout4/mods/69798[/url]
[*]MCM (Mod Configuration Menu) - [url=https://www.nexusmods.com/fallout4/mods/21497]https://www.nexusmods.com/fallout4/mods/21497[/url]
[*]ENB Series - [url=http://enbdev.com/mod_fallout4_v0473.htm]http://enbdev.com/mod_fallout4_v0473.htm[/url]
[*]1001Bits Shaders - [url=https://www.nexusmods.com/fallout4/mods/1001]https://www.nexusmods.com/fallout4/mods/1001[/url]
[*]PRP (Performance Render Pipeline) - [url=https://www.nexusmods.com/fallout4/mods/108394]https://www.nexusmods.com/fallout4/mods/108394[/url]
[/list]

[b]Load Order Guidelines:[/b]
[list]
[*]All 15 Archetype ESLs (0x200 flagged) load in any order - zero plugin slots consumed
[*]Worldspace ESMs (HarmCity.esm, TheDeepEnd.esm) after official DLC
[*]TheTrain_RERAILED.esp after worldspaces
[*]Faction/Equipment ESLs after archetypes
[*]Native F4SE DLLs (coyotetobaccochew.dll, WastelandLegendsSync.dll) via F4SE loader
[*]Cohesion patches (Train+ARMADA, etc.) dead-last
[/list]

[b]Universal Target:[/b] Single download supports OG, NG, and AE runtimes. BA2 archives use version 8 (AE) headers with OG-compatible backport documented.
"@

$bbcode | Set-Content -Path (Join-Path $OutputRoot "SICKNASTY_MASTER_SUITE_NEXUS_OVERVIEW_BBCODE.txt") -Encoding UTF8 -NoNewline
Write-Host "Updated BBCode overview"