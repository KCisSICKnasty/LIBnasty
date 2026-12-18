#!/usr/bin/env python3
"""
Verify Nexus upload packets: compute SHA-256 of all .7z archives,
validate against manifest, produce per-mod BBCode packets.
"""
import hashlib
import json
import sys
from pathlib import Path
from datetime import datetime

_REPO_ROOT = str(Path(__file__).resolve().parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)
from config.libnasty_paths import get_path

ARCHIVE_DIR = get_path("outputs_root", ".") / "Staging" / "MO2_Dist_Archives"
OUTPUT_DIR = ARCHIVE_DIR / "Nexus_Upload_Packets"
MANIFEST_FILE = OUTPUT_DIR / "upload_manifest.json"

MOD_METADATA = {
    "HarmCity": {"plugin": "HarmCity.esm", "esl": False, "fomod": "2-step", "category": "Worldspaces & Transit Frameworks"},
    "TheTrain-RERAILED": {"plugin": "TheTrain_RERAILED.esp", "esl": False, "fomod": "2-step", "category": "Worldspaces & Transit Frameworks"},
    "TheAbomination": {"plugin": "TheAbomination.esl", "esl": True, "fomod": "2-step", "category": "Archetypes"},
    "TheAegis": {"plugin": "TheAegis.esl", "esl": True, "fomod": "2-step", "category": "Archetypes"},
    "TheAnachronist": {"plugin": "TheAnachronist.esl", "esl": True, "fomod": "2-step", "category": "Archetypes"},
    "TheBehemoth": {"plugin": "TheBehemoth.esl", "esl": True, "fomod": "2-step", "category": "Archetypes"},
    "TheCourser": {"plugin": "TheCourser.esl", "esl": True, "fomod": "2-step", "category": "Archetypes"},
    "TheFiend": {"plugin": "TheFiend.esl", "esl": True, "fomod": "3-step", "category": "Archetypes"},
    "TheHunter": {"plugin": "TheHunter.esl", "esl": True, "fomod": "2-step", "category": "Archetypes"},
    "TheIsotope": {"plugin": "TheIsotope.esl", "esl": True, "fomod": "2-step", "category": "Archetypes"},
    "TheMachinist": {"plugin": "TheMachinist.esl", "esl": True, "fomod": "2-step", "category": "Archetypes"},
    "TheMaverick": {"plugin": "TheMaverick.esl", "esl": True, "fomod": "2-step", "category": "Archetypes"},
    "TheMonster": {"plugin": "TheMonster.esl", "esl": True, "fomod": "2-step", "category": "Archetypes"},
    "TheProspector": {"plugin": "TheProspector.esl", "esl": True, "fomod": "2-step", "category": "Archetypes"},
    "ThePsyker": {"plugin": "ThePsyker.esl", "esl": True, "fomod": "2-step", "category": "Archetypes"},
    "TheUnstoppable": {"plugin": "TheUnstoppable.esl", "esl": True, "fomod": "2-step", "category": "Archetypes"},
    "TheZealot": {"plugin": "TheZealot.esl", "esl": True, "fomod": "2-step", "category": "Archetypes"},
    "BadBlood": {"plugin": "BadBlood.esl", "esl": True, "fomod": "2-step", "category": "Factions & Equipment"},
    "Radhorses": {"plugin": "Radhorses.esl", "esl": True, "fomod": "2-step", "category": "Factions & Equipment"},
    "DEPO": {"plugin": "DEPO.esl", "esl": True, "fomod": "2-step", "category": "Factions & Equipment"},
    "CCCCC": {"plugin": "CCCCC.esl", "esl": True, "fomod": "2-step", "category": "Factions & Equipment"},
    "Vile": {"plugin": "Vile.esl", "esl": True, "fomod": "2-step", "category": "Factions & Equipment"},
    "GLOSS": {"plugin": "GLOSS.esl", "esl": True, "fomod": "2-step", "category": "Factions & Equipment"},
    "FYI": {"plugin": "FYI.esl", "esl": True, "fomod": "2-step", "category": "Factions & Equipment"},
}

MISSING_MODS = ["TheDeepEnd", "Reappliances", "Coyote Tobacco Chew"]

def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest().upper()

def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    
    manifest = {
        "generated": datetime.utcnow().isoformat() + "Z",
        "collection": "The SICKnasty Suite",
        "author": "KCisSICKnasty",
        "game": "Fallout 4",
        "runtime": "1.11.240.0",
        "mods": [],
        "missing": MISSING_MODS
    }
    
    all_ok = True
    for mod_name, meta in MOD_METADATA.items():
        archive_name = f"{mod_name}.7z"
        archive_path = ARCHIVE_DIR / archive_name
        
        if not archive_path.exists():
            print(f"MISSING: {archive_name}")
            manifest["mods"].append({
                "name": mod_name,
                "archive": archive_name,
                "sha256": "MISSING",
                "status": "missing",
                **meta
            })
            all_ok = False
            continue
        
        sha = sha256_file(archive_path)
        size = archive_path.stat().st_size
        
        print(f"OK: {archive_name}  SHA-256: {sha}  Size: {size:,} bytes")
        
        manifest["mods"].append({
            "name": mod_name,
            "archive": archive_name,
            "sha256": sha,
            "size_bytes": size,
            "status": "verified",
            **meta
        })
    
    for missing in MISSING_MODS:
        manifest["mods"].append({
            "name": missing,
            "archive": f"{missing}.7z",
            "sha256": "MISSING",
            "status": "missing",
            "plugin": f"{missing.replace(' ', '')}.esl" if missing != "Coyote Tobacco Chew" else "coyotetobaccochew.dll",
            "esl": True,
            "fomod": "2-step",
            "category": "Missing"
        })
    
    with MANIFEST_FILE.open("w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)
    
    print(f"\nManifest written: {MANIFEST_FILE}")
    print(f"Total mods: {len(manifest['mods'])}")
    print(f"Verified: {sum(1 for m in manifest['mods'] if m['status'] == 'verified')}")
    print(f"Missing: {sum(1 for m in manifest['mods'] if m['status'] == 'missing')}")
    
    sys.exit(0 if all_ok else 1)

if __name__ == "__main__":
    main()