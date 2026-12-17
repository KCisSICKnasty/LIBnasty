#!/usr/bin/env python3
"""
Zero-Dependency CLI Search & Downloader for Poly Haven & AmbientCG (100% CC0 Assets).

Queries the public REST APIs of Poly Haven and AmbientCG to search and download
CC0 3D models and PBR textures directly into a staging folder, automatically
recording SHA-256 hashes and CC0 provenance in LICENSE_LEDGER.csv.

Usage:
  py -3 fetch_cc0_assets.py search --source both --type textures --query "rusted metal"
  py -3 fetch_cc0_assets.py search --source polyhaven --type models --query "lantern"
  py -3 fetch_cc0_assets.py download --source polyhaven --id "rusty_metal_02" --res 2k --out "D:\\Claude\\radhorses\\stage_assets"
  py -3 fetch_cc0_assets.py download --source ambientcg --id "Metal034" --res 2K-PNG --out "D:\\Claude\\radhorses\\stage_assets"

Catalog reference: F:\\Claude\\Resource Library\\ASSET-SOURCES-100.md (rows 1, 2).
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

USER_AGENT = "FO4-Modding-CC0-Fetcher/1.0 (+https://github.com/SICKnasty)"
POLYHAVEN_API = "https://api.polyhaven.com"
AMBIENTCG_API = "https://ambientcg.com/api/v2/full_json"


def http_get_json(url: str, timeout: int = 30) -> Any:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read().decode("utf-8", errors="replace")
        return json.loads(raw)


def download_file(url: str, dest_path: Path, timeout: int = 120) -> str:
    """Stream download to dest_path and return uppercase SHA-256 digest."""
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    hasher = hashlib.sha256()

    with urllib.request.urlopen(req, timeout=timeout) as resp, dest_path.open("wb") as out_f:
        while True:
            chunk = resp.read(1024 * 512)
            if not chunk:
                break
            out_f.write(chunk)
            hasher.update(chunk)

    return hasher.hexdigest().upper()


def append_license_ledger(
    ledger_path: Path,
    source: str,
    asset_id: str,
    asset_type: str,
    file_rel_path: str,
    source_url: str,
    sha256: str,
) -> None:
    ledger_path.parent.mkdir(parents=True, exist_ok=True)
    write_header = not ledger_path.exists()
    with ledger_path.open("a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        if write_header:
            writer.writerow([
                "timestamp_utc",
                "source",
                "asset_id",
                "asset_type",
                "license",
                "author",
                "source_url",
                "local_file",
                "sha256",
            ])
        writer.writerow([
            datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            source,
            asset_id,
            asset_type,
            "CC0-1.0",
            f"{source} (CC0 Public Domain)",
            source_url,
            file_rel_path,
            sha256,
        ])



def search_polyhaven(asset_type: str, query: str, limit: int) -> List[Dict[str, Any]]:
    type_map = {"textures": "textures", "models": "models", "hdris": "hdris", "all": "all"}
    ph_type = type_map.get(asset_type, "all")
    url = f"{POLYHAVEN_API}/assets?t={urllib.parse.quote(ph_type)}"
    data = http_get_json(url)

    terms = [t.lower() for t in query.split() if t.strip()]
    matches: List[Dict[str, Any]] = []

    for slug, meta in data.items():
        haystack = " ".join([
            slug.lower(),
            str(meta.get("name", "")).lower(),
            " ".join(str(c).lower() for c in meta.get("categories", [])),
            " ".join(str(t).lower() for t in meta.get("tags", [])),
        ])
        if all(term in haystack for term in terms):
            matches.append({
                "source": "polyhaven",
                "id": slug,
                "name": meta.get("name", slug),
                "type": {0: "hdri", 1: "texture", 2: "model"}.get(meta.get("type"), ph_type),
                "categories": ", ".join(meta.get("categories", [])),
                "downloads": meta.get("download_count", 0),
                "url": f"https://polyhaven.com/a/{slug}",
            })

    matches.sort(key=lambda x: x["downloads"], reverse=True)
    return matches[:limit]


def download_polyhaven(
    asset_id: str,
    resolution: str,
    model_fmt: str,
    out_dir: Path,
    ledger_path: Path,
) -> List[Path]:
    info_url = f"{POLYHAVEN_API}/info/{urllib.parse.quote(asset_id)}"
    files_url = f"{POLYHAVEN_API}/files/{urllib.parse.quote(asset_id)}"

    info = http_get_json(info_url)
    files_tree = http_get_json(files_url)

    asset_type_code = info.get("type", 0)
    asset_type_label = {0: "hdri", 1: "texture", 2: "model"}.get(asset_type_code, "asset")
    target_dir = out_dir / f"polyhaven_{asset_id}_{resolution}"
    downloaded: List[Path] = []

    def walk_and_collect(node: Any) -> List[tuple[str, str]]:
        """Extract (relative_filename, download_url) tuples from a Poly Haven files tree."""
        results: List[tuple[str, str]] = []
        if isinstance(node, dict):
            if "url" in node and isinstance(node["url"], str):
                url_val = node["url"]
                fname = Path(urllib.parse.urlparse(url_val).path).name
                results.append((fname, url_val))
            else:
                for _k, v in node.items():
                    results.extend(walk_and_collect(v))
        elif isinstance(node, list):
            for v in node:
                results.extend(walk_and_collect(v))
        return results

    urls_to_fetch: List[tuple[str, str]] = []

    if asset_type_code == 2:
        fmt_block = files_tree.get(model_fmt)
        if not isinstance(fmt_block, dict):
            avail = ", ".join(sorted(k for k, v in files_tree.items() if isinstance(v, dict)))
            raise RuntimeError(
                f"Model format '{model_fmt}' not available for Poly Haven '{asset_id}'. Available top-level keys: {avail}"
            )
        res_block = fmt_block.get(resolution)
        if not isinstance(res_block, dict):
            avail = ", ".join(sorted(fmt_block.keys()))
            raise RuntimeError(
                f"Resolution '{resolution}' not available for Poly Haven '{asset_id}' ({model_fmt}). Available: {avail}"
            )
        urls_to_fetch.extend(walk_and_collect(res_block.get(model_fmt)))
        urls_to_fetch.extend(walk_and_collect(res_block.get("textures")))
        seen_names = set()
        urls_to_fetch = [(n, u) for n, u in urls_to_fetch if not (n in seen_names or seen_names.add(n))]
        if not urls_to_fetch:
            raise RuntimeError(
                f"Poly Haven '{asset_id}' resolution '{resolution}' ({model_fmt}) exposed no primary model file."
            )
    elif asset_type_code == 1:
        desired_maps = ("Diffuse", "nor_dx", "nor_gl", "Rough", "AO", "arm", "Displacement")
        for map_key in desired_maps:
            map_block = files_tree.get(map_key, {})
            res_block = map_block.get(resolution, {})
            fmt_entry = res_block.get("png") or res_block.get("jpg")
            if fmt_entry and "url" in fmt_entry:
                fname = Path(urllib.parse.urlparse(fmt_entry["url"]).path).name
                urls_to_fetch.append((fname, fmt_entry["url"]))
    else:
        hdri_block = files_tree.get("hdri", {}).get(resolution, {})
        fmt_entry = hdri_block.get("exr") or hdri_block.get("hdr")
        if fmt_entry and "url" in fmt_entry:
            fname = Path(urllib.parse.urlparse(fmt_entry["url"]).path).name
            urls_to_fetch.append((fname, fmt_entry["url"]))

    if not urls_to_fetch:
        raise RuntimeError(
            f"No downloadable files found for Poly Haven '{asset_id}' at resolution '{resolution}' (format='{model_fmt}')."
        )

    for fname, file_url in urls_to_fetch:
        dest = target_dir / fname
        print(f"  [PolyHaven] Downloading {fname} -> {dest}")
        sha = download_file(file_url, dest)
        append_license_ledger(
            ledger_path=ledger_path,
            source="PolyHaven",
            asset_id=asset_id,
            asset_type=asset_type_label,
            file_rel_path=str(dest),
            source_url=file_url,
            sha256=sha,
        )
        downloaded.append(dest)

    return downloaded



def search_ambientcg(asset_type: str, query: str, limit: int) -> List[Dict[str, Any]]:
    type_map = {"textures": "Material", "models": "3DModel", "hdris": "HDRI", "all": ""}
    acg_type = type_map.get(asset_type, "")

    params = {"q": query, "limit": str(limit), "include": "tagData,displayData"}
    if acg_type:
        params["type"] = acg_type

    url = f"{AMBIENTCG_API}?{urllib.parse.urlencode(params)}"
    data = http_get_json(url)
    found = data.get("foundAssets", [])

    matches: List[Dict[str, Any]] = []
    for item in found:
        aid = item.get("assetId", "")
        matches.append({
            "source": "ambientcg",
            "id": aid,
            "name": item.get("displayName", aid),
            "type": item.get("dataType", ""),
            "categories": item.get("displayCategory", ""),
            "downloads": item.get("downloadCount", 0),
            "url": f"https://ambientcg.com/view?id={aid}",
        })
    return matches[:limit]


def download_ambientcg(
    asset_id: str,
    resolution: str,
    out_dir: Path,
    ledger_path: Path,
) -> List[Path]:
    params = {"id": asset_id, "include": "downloadData"}
    url = f"{AMBIENTCG_API}?{urllib.parse.urlencode(params)}"
    data = http_get_json(url)
    found = data.get("foundAssets", [])
    if not found:
        raise RuntimeError(f"AmbientCG asset '{asset_id}' not found.")

    item = found[0]
    data_type = item.get("dataType", "Material")
    dl_folders = item.get("downloadFolders", {}).get("default", {}).get("downloadFiletypeCategories", {})

    packages: Dict[str, str] = {}
    for _cat_name, cat_obj in dl_folders.items():
        for attr_key, dl_obj in cat_obj.get("downloads", {}).items():
            dl_link = dl_obj.get("downloadLink")
            if dl_link:
                packages[attr_key] = dl_link

    if not packages:
        raise RuntimeError(f"No download packages exposed for AmbientCG '{asset_id}'.")

    res_norm = resolution.upper()
    chosen_key: Optional[str] = None
    if res_norm in packages:
        chosen_key = res_norm
    else:
        for k in packages:
            if k.upper().startswith(res_norm):
                chosen_key = k
                break
    if not chosen_key:
        avail = ", ".join(sorted(packages.keys()))
        raise RuntimeError(
            f"Package '{resolution}' not found for AmbientCG '{asset_id}'. Available packages: {avail}"
        )

    file_url = packages[chosen_key]
    fname = Path(urllib.parse.urlparse(file_url).path).name or f"{asset_id}_{chosen_key}.zip"
    target_dir = out_dir / f"ambientcg_{asset_id}_{chosen_key}"
    dest = target_dir / fname

    print(f"  [AmbientCG] Downloading {fname} (package={chosen_key}) -> {dest}")
    sha = download_file(file_url, dest)
    append_license_ledger(
        ledger_path=ledger_path,
        source="AmbientCG",
        asset_id=asset_id,
        asset_type=data_type,
        file_rel_path=str(dest),
        source_url=file_url,
        sha256=sha,
    )
    return [dest]



def main() -> int:
    parser = argparse.ArgumentParser(
        description="Search and download 100% CC0 3D models & PBR textures from Poly Haven and AmbientCG."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_search = sub.add_parser("search", help="Search Poly Haven and/or AmbientCG CC0 catalogs")
    p_search.add_argument("--source", choices=["polyhaven", "ambientcg", "both"], default="both")
    p_search.add_argument("--type", choices=["textures", "models", "hdris", "all"], default="all")
    p_search.add_argument("--query", required=True, help="Search keywords (e.g. 'rusted metal', 'horse', 'brick')")
    p_search.add_argument("--limit", type=int, default=15, help="Max results per source")
    p_search.add_argument("--json", action="store_true", help="Output raw JSON results")

    p_dl = sub.add_parser("download", help="Download a CC0 asset directly into a staging directory")
    p_dl.add_argument("--source", choices=["polyhaven", "ambientcg"], required=True)
    p_dl.add_argument("--id", required=True, help="Asset slug/ID from search output (e.g. 'rusty_metal_02' or 'Metal034')")
    p_dl.add_argument("--res", default="2k", help="Resolution/package tag (e.g. '1k', '2k', '4k', '2K-PNG', '2K-FBX')")
    p_dl.add_argument("--format", default="fbx", choices=["fbx", "gltf", "blend"], help="3D model format (Poly Haven)")
    p_dl.add_argument("--out", type=Path, required=True, help="Target staging directory")
    p_dl.add_argument("--ledger", type=Path, default=None, help="Path to LICENSE_LEDGER.csv (defaults to <out>/LICENSE_LEDGER.csv)")

    args = parser.parse_args()

    try:
        if args.command == "search":
            results: List[Dict[str, Any]] = []
            if args.source in ("polyhaven", "both"):
                results.extend(search_polyhaven(args.type, args.query, args.limit))
            if args.source in ("ambientcg", "both"):
                results.extend(search_ambientcg(args.type, args.query, args.limit))

            if args.json:
                print(json.dumps(results, indent=2))
                return 0

            if not results:
                print(f"No CC0 assets matched query '{args.query}'.")
                return 0

            print(f"{'SOURCE':<11} {'TYPE':<10} {'ID':<28} {'NAME':<30} URL")
            print("-" * 115)
            for r in results:
                print(f"{r['source']:<11} {str(r['type']):<10} {r['id']:<28} {str(r['name'])[:29]:<30} {r['url']}")
            print(f"\nReturned {len(results)} CC0 result(s).")
            return 0

        if args.command == "download":
            ledger = args.ledger or (args.out / "LICENSE_LEDGER.csv")
            if args.source == "polyhaven":
                files = download_polyhaven(args.id, args.res, args.format, args.out, ledger)
            else:
                files = download_ambientcg(args.id, args.res, args.out, ledger)

            print(f"\nSuccessfully staged {len(files)} file(s). Provenance & SHA-256 logged to: {ledger}")
            return 0

    except urllib.error.HTTPError as exc:
        print(f"[HTTP ERROR] {exc.code} {exc.reason} ({exc.url})", file=sys.stderr)
        return 1
    except Exception as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
