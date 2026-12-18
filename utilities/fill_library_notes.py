import os, sys, json
from pathlib import Path
_REPO_ROOT = str(Path(__file__).resolve().parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)
from config.libnasty_paths import get_path
sys.path.insert(0, str(get_path("tools_root", ".")))
from describe import describe, USE
import re
RL = str(get_path("resource_library", "."))
cat = json.load(open(os.path.join(RL, "catalog.json"), encoding="utf-8-sig"))
npath = os.path.join(RL, "resource-notes.json")
notes = json.load(open(npath, encoding="utf-8")) if os.path.exists(npath) else {}
CATUSE = {"armor_and_outfits": "armor/outfit meshes and textures for Suite gear (SERVO, CODEX, GLOSS)",
          "tools": "modding tool for building, converting or checking mod files",
          "docs_and_tutorials": "reference docs for modding workflows",
          "frameworks": "framework source/reference for F4SE/Papyrus features",
          "scripts_and_code": "script/code reference to adapt in Suite mods",
          "audio_and_voice": "sounds and voice for Suite mods",
          "models_and_rigs": "meshes, rigs and animation sources",
          "creatures_and_npcs": "creature/NPC assets for CRITTERS, Vile or companions",
          "worldspace_and_locations": "cells/worldspace content for The Deep End, WPCLI or Radhorses",
          "materials_and_textures": "materials and textures to retexture Suite assets",
          "settlement_and_workshop": "settlement/workshop items for WPCLI or Cohesion",
          "kc_suite_and_fomods": "KC's own Suite packages and FOMOD references",
          "donor_mods_and_permissions": "permitted donor mods to merge into Suite projects (check grant first)"}
added = 0
for r in cat["resources"]:
    rp = r.get("rel_path", "")
    if rp in notes: continue
    key = (r.get("name", "") + " " + " ".join(r.get("file_types", []))).lower()
    uses = [u for p, u in USE if re.search(p, key)]
    desc = f"{r.get('name','')} - {r.get('source_type','resource')}" + (f" by {r['author']}" if r.get("author") else "") + f", {r.get('file_count',0)} files (unverified, from name/file types)"
    use = CATUSE.get(r.get("category", ""), "general modding resource") + (("; " + uses[0]) if uses else "")
    notes[rp] = {"description": desc, "use_for": use}; added += 1
json.dump(notes, open(npath, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
mp = os.path.join(RL, "created-assets-manifest.json")
man = json.load(open(mp, encoding="utf-8"))
filled = 0
for e in man:
    if not e.get("description"):
        dst = e.get("destination_path", "")
        d, u = describe(dst if os.path.isfile(dst) else os.path.basename(dst), e.get("project", ""))
        prov = e.get("provenance", "")
        e["description"] = d.replace(" (unverified, from name)", "") + (f"; {prov}" if prov else " (unverified, from name)")
        e["use_for"] = u
        filled += 1
json.dump(man, open(mp, "w", encoding="utf-8"), indent=1)
sp = str(get_path("script_library", ".") / "catalog.json")
raw = open(sp, "rb").read(); crlf = b"\r\n" in raw
sc = json.loads(raw.decode("utf-8-sig"))
sf = 0
for e in sc["entries"]:
    if not e.get("description"):
        e["description"] = f"{e.get('name','')} - {e.get('category','')} ({e.get('language','')}) by {e.get('author','')}, {e.get('license','')}"
        e["use_for"] = f"reuse as {e.get('category','script')} in Suite mods (status {e.get('status','')}, follow its license)"
        sf += 1
out = json.dumps(sc, indent=2, ensure_ascii=False)
if crlf: out = out.replace("\n", "\r\n")
open(sp, "wb").write(out.encode("utf-8"))
print("resource notes added", added, "created assets filled", filled, "script catalog filled", sf)
