#!/usr/bin/env pwsh
param(
    [string]$OutputRoot = $(if ($env:LIBNASTY_OUTPUTS_ROOT) { Join-Path $env:LIBNASTY_OUTPUTS_ROOT "Staging\MO2_Suite_Release" } else { Join-Path (Split-Path -Parent (Split-Path -Parent $PSScriptRoot)) "Staging\MO2_Suite_Release" })
)

$mods = @(
    @{ 
        Name = "TheTrain_RERAILED"; 
        DisplayName = "The Train - Re-Railed"; 
        Plugin = "the_train.esp"; 
        Description = "Far Harbor commuter rail restoration with station interiors, quest line, and faction integration. Includes patches for Forest, Kelly Manor, Mutant Menagerie, PRP, SS2, Subway Runner, and YAWA2." 
    },
    @{ 
        Name = "DEPO"; 
        DisplayName = "DEPO - Deathclaw Expansion Pack & Overhaul"; 
        Plugin = "depo.esp"; 
        Description = "Deathclaw expansion with new variants, nest mechanics, and overhaul. ESL-flagged with Patch Hub X-02 for Improved Hostile Factions and Super Mutant Redux compatibility." 
    },
    @{ 
        Name = "CCCCC"; 
        DisplayName = "CCCCC - Classic 10mm Pistol & Doom Marine Armor Tweaks"; 
        Plugin = "ccccc.esp"; 
        Description = "Classic 10mm Pistol Unofficial Update, Doom Marine Armor Tweaks, and Doom Creations Merged. Weapon and armor balance tweaks with SAK Camera Passive integration." 
    },
    @{ 
        Name = "Vile"; 
        DisplayName = "Vile - ZP Texture & Atmosphere Overhaul"; 
        Plugin = "vile.esp"; 
        Description = "ZP texture overhaul with Blight, Fungus, Rusty Door Sounds, and Cymbal Monkeys. Atomic Glowing Sea and True Storms patches included." 
    },
    @{ 
        Name = "GLOSS"; 
        DisplayName = "GLOSS - Power Armor & Magazine Unlocks"; 
        Plugin = "gloss.esp"; 
        Description = "Power armor material swaps, magazine unlocks, and LMCC compatibility. ESL-flagged optional patches for SERVO, MPAM, and PAMAP/Revival reconciliation." 
    },
    @{ 
        Name = "FYI"; 
        DisplayName = "FYI - Settlement & Worldspace Enhancements"; 
        Plugin = "fyi.esp"; 
        Description = "Settlement delivery bots, mannequin outfits to BOS, trash cans, chalks, mops, brooms, and BOS workshop items. CRF and Nuka World Reborn patches included." 
    }
)

foreach ($mod in $mods) {
    $modDir = Join-Path $OutputRoot $mod.Name
    $fomodDir = Join-Path $modDir "fomod"
    $imagesDir = Join-Path $fomodDir "images"
    
    if (-not (Test-Path $fomodDir)) {
        New-Item -ItemType Directory -Path $fomodDir -Force | Out-Null
        New-Item -ItemType Directory -Path $imagesDir -Force | Out-Null
    }
    
    $infoXml = @"
<?xml version="1.0" encoding="utf-8"?>
<fomod>
  <Name>$($mod.DisplayName)</Name>
  <Author>KC (KCisSICKnasty)</Author>
  <Website>https://www.nexusmods.com/profile/kcissicknasty</Website>
  <Description>$($mod.Description) Zero Mutagen and xEdit errors.</Description>
  <Groups>
    <group name="Core Plugin">
      <name>Core Plugin</name>
      <description>Required: $($mod.Plugin) with all core features, scripts, and MCM configuration</description>
      <type>SelectExactlyOne</type>
      <plugins order="explicit">
        <plugin name="$($mod.Plugin)">
          <description>Core plugin with all features, scripts, and MCM configuration</description>
          <image path="fomod/images/core.png" />
          <files>
            <folder source="Data" destination="" priority="0">
              <plugin name="$($mod.Plugin)" />
              <folder source="Meshes" destination="Meshes" />
              <folder source="Textures" destination="Textures" />
              <folder source="Scripts" destination="Scripts" />
              <folder source="Sound" destination="Sound" />
              <folder source="MCM" destination="MCM" />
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
        <plugin name="Core_Only">
          <description>Core-Only Installation (no SPID/KID injection)</description>
          <image path="fomod/images/core_only.png" />
          <files>
            <folder source="Data" destination="" priority="1" />
          </files>
          <conditionFlags>
            <flag>CoreOnly</flag>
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
  <moduleName>$($mod.DisplayName)</moduleName>
  <requiredInstallFiles>
    <file name="$($mod.Plugin)" priority="0" />
  </requiredInstallFiles>
  <optionalFileGroups>
    <group name="Core Plugin">
      <type>SelectExactlyOne</type>
      <plugins>
        <plugin name="$($mod.Plugin)">
          <description>Core plugin with all features, scripts, and MCM configuration</description>
          <image path="fomod/images/core.png" />
          <files>
            <folder source="Data" destination="" priority="0">
              <plugin name="$($mod.Plugin)" />
              <folder source="Meshes" destination="Meshes" />
              <folder source="Textures" destination="Textures" />
              <folder source="Scripts" destination="Scripts" />
              <folder source="Sound" destination="Sound" />
              <folder source="MCM" destination="MCM" />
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
        <plugin name="Core_Only">
          <description>Core-Only Installation (no SPID/KID injection)</description>
          <image path="fomod/images/core_only.png" />
          <files>
            <folder source="Data" destination="" priority="1" />
          </files>
          <conditionFlags>
            <flag>CoreOnly</flag>
          </conditionFlags>
        </plugin>
      </plugins>
    </group>
  </optionalFileGroups>
</config>
"@
    
    $moduleConfigXml | Set-Content -Path (Join-Path $fomodDir "ModuleConfig.xml") -Encoding UTF8 -NoNewline
    
    Write-Host "Generated FOMOD for $($mod.Name)"
}

Write-Host "All 6 non-archetype FOMODs generated successfully"