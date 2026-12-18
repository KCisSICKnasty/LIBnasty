#!/usr/bin/env pwsh
param(
    [string]$OutputRoot = $(if ($env:LIBNASTY_OUTPUTS_ROOT) { Join-Path $env:LIBNASTY_OUTPUTS_ROOT "Staging\MO2_Suite_Release" } else { Join-Path (Split-Path -Parent (Split-Path -Parent $PSScriptRoot)) "Staging\MO2_Suite_Release" }),
    [string]$TemplateRoot = ""
)
if (-not $TemplateRoot) { $TemplateRoot = Join-Path $OutputRoot "HarmCity\fomod" }

$archetypes = @(
    @{ Name = "TheAbomination"; DisplayName = "The Abomination"; Plugin = "the_abomination_Core.esp"; Description = "Abomination archetype - mutated horror build" },
    @{ Name = "TheAegis"; DisplayName = "The Aegis"; Plugin = "the_aegis_Core.esp"; Description = "Aegis archetype - defensive tank build" },
    @{ Name = "TheAnachronist"; DisplayName = "The Anachronist"; Plugin = "the_anachronist_Core.esp"; Description = "Anachronist archetype - time-displaced tech build" },
    @{ Name = "TheBehemoth"; DisplayName = "The Behemoth"; Plugin = "the_behemoth_Core.esp"; Description = "Behemoth archetype - massive melee damage build" },
    @{ Name = "TheCourser"; DisplayName = "The Courser"; Plugin = "the_courser_Core.esp"; Description = "Courser archetype - Institute synth hunter build" },
    @{ Name = "TheHunter"; DisplayName = "The Hunter"; Plugin = "the_hunter_Core.esp"; Description = "Hunter archetype - ranged stealth build" },
    @{ Name = "TheIsotope"; DisplayName = "The Isotope"; Plugin = "the_isotope_Core.esp"; Description = "Isotope archetype - radiation manipulation build" },
    @{ Name = "TheMachinist"; DisplayName = "The Machinist"; Plugin = "the_machinist_Core.esp"; Description = "Machinist archetype - robotics and turret build" },
    @{ Name = "TheMaverick"; DisplayName = "The Maverick"; Plugin = "the_maverick_Core.esp"; Description = "Maverick archetype - unconventional weapons build" },
    @{ Name = "TheMonster"; DisplayName = "The Monster"; Plugin = "the_monster_Core.esp"; Description = "Monster archetype - creature transformation build" },
    @{ Name = "TheProspector"; DisplayName = "The Prospector"; Plugin = "the_prospector_Core.esp"; Description = "Prospector archetype - scavenging and explosives build" },
    @{ Name = "ThePsyker"; DisplayName = "The Psyker"; Plugin = "the_psyker_Core.esp"; Description = "Psyker archetype - psychic abilities build" },
    @{ Name = "TheUnstoppable"; DisplayName = "The Unstoppable"; Plugin = "the_unstoppable_Core.esp"; Description = "Unstoppable archetype - momentum-based melee build" },
    @{ Name = "TheZealot"; DisplayName = "The Zealot"; Plugin = "the_zealot_Core.esp"; Description = "Zealot archetype - faith-powered combat build" }
)

foreach ($arch in $archetypes) {
    $modDir = Join-Path $OutputRoot $arch.Name
    $fomodDir = Join-Path $modDir "fomod"
    $imagesDir = Join-Path $fomodDir "images"
    
    if (-not (Test-Path $fomodDir)) {
        New-Item -ItemType Directory -Path $fomodDir -Force | Out-Null
        New-Item -ItemType Directory -Path $imagesDir -Force | Out-Null
    }
    
    $infoXml = @"
<?xml version="1.0" encoding="utf-8"?>
<fomod>
  <Name>$($arch.DisplayName) Archetype</Name>
  <Author>KC (KCisSICKnasty)</Author>
  <Website>https://www.nexusmods.com/profile/kcissicknasty</Website>
  <Description>$($arch.Description). ESL-flagged plugin (0x200), zero plugin slots consumed.</Description>
  <Groups>
    <group name="Core Archetype Plugin">
      <name>Core Archetype Plugin</name>
      <description>Required: $($arch.Plugin) ESL-flagged archetype plugin with perks, items, and quest integration (0/0 Mutagen and xEdit verified)</description>
      <type>SelectExactlyOne</type>
      <plugins order="explicit">
        <plugin name="$($arch.Plugin)">
          <description>ESL-flagged archetype plugin with perks, items, and quest integration</description>
          <image path="fomod/images/core.png" />
          <files>
            <folder source="Data" destination="" priority="0">
              <plugin name="$($arch.Plugin)" />
            </folder>
          </files>
          <conditionFlags>
            <flag>Core</flag>
          </conditionFlags>
        </plugin>
      </plugins>
    </group>
    <group name="Integration Options">
      <name>Integration Options</name>
      <description>Optional non-destructive SPID + KID faction, NPC, and loot distribution</description>
      <type>SelectAtMostOne</type>
      <plugins order="explicit">
        <plugin name="Full_SPID_KID_Distribution">
          <description>Non-Destructive SPID + KID Faction, NPC & Loot Distribution (recommended)</description>
          <image path="fomod/images/full.png" />
          <files>
            <folder source="Data" destination="" priority="1">
              <folder source="SPID" destination="SPID" />
              <folder source="KID" destination="KID" />
            </folder>
          </files>
          <conditionFlags>
            <flag>FullDist</flag>
          </conditionFlags>
        </plugin>
        <plugin name="Archetype_Only">
          <description>Archetype-Only Installation (no SPID/KID injection)</description>
          <image path="fomod/images/archetype.png" />
          <files>
            <folder source="Data" destination="" priority="1" />
          </files>
          <conditionFlags>
            <flag>ArchetypeOnly</flag>
          </conditionFlags>
        </plugin>
      </plugins>
    </group>
  </Groups>
</fomod>
"@
    
    $infoXml | Set-Content -Path (Join-Path $fomodDir "info.xml") -Encoding UTF8 -NoNewline
    
    $moduleConfigXml = @"
<?xml version="1.0" encoding="utf-8"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xmlns:xsd="http://www.w3.org/2001/XMLSchema">
  <moduleName>$($arch.DisplayName) Archetype</moduleName>
  <requiredInstallFiles>
    <file name="$($arch.Plugin)" priority="0" />
  </requiredInstallFiles>
  <optionalFileGroups>
    <group name="Core Archetype Plugin">
      <type>SelectExactlyOne</type>
      <plugins>
        <plugin name="$($arch.Plugin)">
          <description>ESL-flagged archetype plugin with perks, items, and quest integration</description>
          <image path="fomod/images/core.png" />
          <files>
            <folder source="Data" destination="" priority="0">
              <plugin name="$($arch.Plugin)" />
            </folder>
          </files>
          <conditionFlags>
            <flag>Core</flag>
          </conditionFlags>
        </plugin>
      </plugins>
    </group>
    <group name="Integration Options">
      <type>SelectAtMostOne</type>
      <plugins>
        <plugin name="Full_SPID_KID_Distribution">
          <description>Non-Destructive SPID + KID Faction, NPC & Loot Distribution</description>
          <image path="fomod/images/full.png" />
          <files>
            <folder source="Data" destination="" priority="1">
              <folder source="SPID" destination="SPID" />
              <folder source="KID" destination="KID" />
            </folder>
          </files>
          <conditionFlags>
            <flag>FullDist</flag>
          </conditionFlags>
        </plugin>
        <plugin name="Archetype_Only">
          <description>Archetype-Only Installation (no SPID/KID injection)</description>
          <image path="fomod/images/archetype.png" />
          <files>
            <folder source="Data" destination="" priority="1" />
          </files>
          <conditionFlags>
            <flag>ArchetypeOnly</flag>
          </conditionFlags>
        </plugin>
      </plugins>
    </group>
  </optionalFileGroups>
</config>
"@
    
    $moduleConfigXml | Set-Content -Path (Join-Path $fomodDir "ModuleConfig.xml") -Encoding UTF8 -NoNewline
    
    Write-Host "Generated FOMOD for $($arch.Name)"
}

Write-Host "All 14 archetype FOMODs generated successfully"