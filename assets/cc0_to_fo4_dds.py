#!/usr/bin/env python3
"""
Batch-convert Poly Haven & AmbientCG CC0 PBR texture sets into Fallout 4 DDS textures.

Outputs:
  - <name>_d.dds  -> BC7_UNORM (Diffuse / Albedo, full mipmaps)
  - <name>_n.dds  -> BC5_UNORM (DirectX Tangent-Space Normal; auto-flips Y if OpenGL normal)
  - <name>_s.dds  -> BC5_UNORM (FO4 2-channel Specular/Gloss: R=Specular/Metal, G=1-Roughness)

Resolves texconv.exe dynamically from D:\\Claude\\resolve_tools.py or D:\\Claude\\tools.json.

Catalog reference: F:\\Claude\\Resource Library\\ASSET-SOURCES-200.md (rows 1, 2, 141-150).
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple

try:
    from PIL import Image, ImageOps
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

_REPO_ROOT = str(Path(__file__).resolve().parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)
from config.libnasty_paths import get_path

_TOOLS_ROOT = get_path("tools_root", r"D:\Claude")
DEFAULT_RESOLVER = _TOOLS_ROOT / "resolve_tools.py"
DEFAULT_TOOLS_JSON = _TOOLS_ROOT / "tools.json"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 512), b""):
            h.update(chunk)
    return h.hexdigest().upper()


def resolve_texconv(explicit_path: Optional[Path] = None) -> Path:
    if explicit_path and explicit_path.is_file():
        return explicit_path

    if DEFAULT_RESOLVER.is_file():
        proc = subprocess.run(
            [sys.executable, str(DEFAULT_RESOLVER), "--tool", "texconv"],
            capture_output=True,
            text=True,
            check=False,
        )
        candidate = proc.stdout.strip().splitlines()
        if proc.returncode == 0 and candidate:
            p = Path(candidate[-1].strip().strip('"'))
            if p.is_file():
                return p

    if DEFAULT_TOOLS_JSON.is_file():
        data = json.loads(DEFAULT_TOOLS_JSON.read_text(encoding="utf-8"))
        tool_entry = data.get("tools", {}).get("texconv", {})
        for c in tool_entry.get("candidates", []):
            p = Path(c)
            if p.is_file():
                return p

    found = shutil.which("texconv.exe") or shutil.which("texconv")
    if found:
        return Path(found)

    raise FileNotFoundError(
        "Unable to locate texconv.exe via D:\\Claude\\resolve_tools.py, D:\\Claude\\tools.json, or PATH."
    )


def is_power_of_two(n: int) -> bool:
    return n > 0 and (n & (n - 1)) == 0


def classify_pbr_map(path: Path) -> Optional[str]:
    """
    Classify a Poly Haven or AmbientCG texture filename into:
      'diffuse', 'normal_dx', 'normal_gl', 'roughness', 'metalness', 'arm', 'ao'
    """
    stem = path.stem.lower()

    if re.search(r"(_diff(_\d+k)?$|_color$|_albedo$|_basecolor$)", stem):
        return "diffuse"
    if re.search(r"(_nor_dx(_\d+k)?$|_normaldx$|_normal_dx$)", stem):
        return "normal_dx"
    if re.search(r"(_nor_gl(_\d+k)?$|_normalgl$|_normal_gl$|_normal$)", stem):
        return "normal_gl"
    if re.search(r"(_rough(_\d+k)?$|_roughness$)", stem):
        return "roughness"
    if re.search(r"(_metal(_\d+k)?$|_metalness$|_metallic$)", stem):
        return "metalness"
    if re.search(r"(_arm(_\d+k)?$)", stem):
        return "arm"
    if re.search(r"(_ao(_\d+k)?$|_ambientocclusion$)", stem):
        return "ao"
    return None


def derive_material_base_name(files: List[Path], fallback_name: str) -> str:
    """Strip PBR map suffixes and resolution tags to yield a clean FO4 material base name."""
    for f in files:
        stem = f.stem
        cleaned = re.sub(
            r"(_(diff|color|albedo|basecolor|nor_dx|nor_gl|normaldx|normalgl|normal|rough|roughness|metal|metalness|arm|ao)(_\d+k)?)$",
            "",
            stem,
            flags=re.IGNORECASE,
        )
        cleaned = re.sub(r"(_\d+k-(png|jpg))$", "", cleaned, flags=re.IGNORECASE)
        if cleaned and cleaned != stem:
            return re.sub(r"[^A-Za-z0-9_\-]+", "_", cleaned).strip("_")
    return re.sub(r"[^A-Za-z0-9_\-]+", "_", fallback_name).strip("_")


def check_and_prepare_image(
    src_path: Path,
    tmp_dir: Path,
    target_size: Optional[int] = None,
    flip_green: bool = False,
) -> Path:
    """Validate power-of-two dimensions (resizing if requested) and optionally flip Y normal channel."""
    if not HAS_PIL:
        if flip_green or target_size:
            raise RuntimeError(
                "Pillow (PIL) is required for green-channel flipping, resizing, or _s.dds packing. Install via: py -3 -m pip install Pillow"
            )
        return src_path

    with Image.open(src_path) as img:
        w, h = img.size
        needs_save = False
        work = img

        if target_size:
            if not is_power_of_two(target_size):
                raise ValueError(f"--size {target_size} must be a power of two (e.g., 512, 1024, 2048).")
            if (w, h) != (target_size, target_size):
                work = work.resize((target_size, target_size), Image.Resampling.LANCZOS)
                w, h = work.size
                needs_save = True

        if not (is_power_of_two(w) and is_power_of_two(h)):
            raise ValueError(
                f"Image '{src_path.name}' has non-power-of-two dimensions ({w}x{h}). Pass --size 1024 or --size 2048."
            )

        if flip_green:
            rgb = work.convert("RGB")
            r, g, b = rgb.split()
            g = ImageOps.invert(g)
            work = Image.merge("RGB", (r, g, b))
            needs_save = True

        if not needs_save:
            return src_path

        out_png = tmp_dir / f"prep_{src_path.stem}.png"
        work.save(out_png, format="PNG")
        return out_png


def build_fo4_specular_gloss_png(
    tmp_dir: Path,
    base_name: str,
    roughness_path: Optional[Path],
    metalness_path: Optional[Path],
    arm_path: Optional[Path],
    target_size: Optional[int],
    default_specular: int = 102,
) -> Path:
    """
    Build Fallout 4 _s.dds source texture:
      - Red channel   = Specular reflectance mask (derived from Metalness or dielectric baseline)
      - Green channel = Glossiness / Smoothness (255 - Roughness)
      - Blue channel  = 0
    """
    if not HAS_PIL:
        raise RuntimeError("Pillow (PIL) is required to synthesize Fallout 4 _s.dds maps. Install via: py -3 -m pip install Pillow")

    rough_img: Optional[Image.Image] = None
    metal_img: Optional[Image.Image] = None

    if arm_path and arm_path.is_file():
        with Image.open(arm_path) as arm:
            rgb = arm.convert("RGB")
            _ao, rough_img, metal_img = rgb.split()
    else:
        if roughness_path and roughness_path.is_file():
            with Image.open(roughness_path) as r_in:
                rough_img = r_in.convert("L")
        if metalness_path and metalness_path.is_file():
            with Image.open(metalness_path) as m_in:
                metal_img = m_in.convert("L")

    if rough_img is None and metal_img is None:
        raise RuntimeError(f"No Roughness, Metalness, or ARM map available for '{base_name}' to build _s.dds.")

    ref = rough_img or metal_img
    assert ref is not None
    w, h = ref.size
    if target_size:
        w = h = target_size

    if rough_img is not None:
        if rough_img.size != (w, h):
            rough_img = rough_img.resize((w, h), Image.Resampling.LANCZOS)
        gloss_ch = ImageOps.invert(rough_img)
    else:
        gloss_ch = Image.new("L", (w, h), 128)

    if metal_img is not None:
        if metal_img.size != (w, h):
            metal_img = metal_img.resize((w, h), Image.Resampling.LANCZOS)
        spec_ch = metal_img.point(lambda p: max(default_specular, p))
    else:
        spec_ch = Image.new("L", (w, h), default_specular)

    zero_ch = Image.new("L", (w, h), 0)
    packed = Image.merge("RGB", (spec_ch, gloss_ch, zero_ch))
    out_png = tmp_dir / f"{base_name}_s_src.png"
    packed.save(out_png, format="PNG")
    return out_png


def run_texconv(
    texconv_exe: Path,
    src_image: Path,
    out_dir: Path,
    final_filename: str,
    dxgi_format: str,
    tmp_dir: Path,
) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    cmd = [
        str(texconv_exe),
        "-nologo",
        "-y",
        "-m", "0",
        "-f", dxgi_format,
        "-o", str(tmp_dir),
        str(src_image),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise RuntimeError(
            f"texconv.exe failed (exit={proc.returncode}) on '{src_image.name}':\n{proc.stdout}\n{proc.stderr}"
        )

    produced = tmp_dir / f"{src_image.stem}.dds"
    if not produced.is_file():
        raise RuntimeError(f"texconv.exe succeeded but expected output '{produced}' was not created.")

    dest = out_dir / final_filename
    shutil.move(str(produced), str(dest))
    return dest


def collect_material_folders(input_path: Path, scratch_root: Path) -> List[Tuple[str, List[Path]]]:
    """
    Accept a single material folder, a parent staging folder of material subfolders,
    or AmbientCG .zip packages; extract ZIPs to scratch and return (material_name, image_files).
    """
    IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".tga", ".tif", ".tiff"}
    bundles: List[Tuple[str, List[Path]]] = []

    if input_path.is_file() and input_path.suffix.lower() == ".zip":
        extract_dir = scratch_root / input_path.stem
        with zipfile.ZipFile(input_path, "r") as zf:
            zf.extractall(extract_dir)
        imgs = [p for p in extract_dir.rglob("*") if p.suffix.lower() in IMAGE_EXTS]
        if imgs:
            bundles.append((derive_material_base_name(imgs, input_path.stem), imgs))
        return bundles

    if not input_path.is_dir():
        raise FileNotFoundError(f"Input path does not exist: {input_path}")

    for zpath in sorted(input_path.glob("*.zip")):
        extract_dir = scratch_root / zpath.stem
        with zipfile.ZipFile(zpath, "r") as zf:
            zf.extractall(extract_dir)
        imgs = [p for p in extract_dir.rglob("*") if p.suffix.lower() in IMAGE_EXTS]
        if imgs:
            bundles.append((derive_material_base_name(imgs, zpath.stem), imgs))

    direct_imgs = [p for p in sorted(input_path.iterdir()) if p.is_file() and p.suffix.lower() in IMAGE_EXTS]
    if direct_imgs:
        bundles.append((derive_material_base_name(direct_imgs, input_path.name), direct_imgs))

    for sub in sorted(input_path.iterdir()):
        if sub.is_dir():
            sub_imgs = [p for p in sorted(sub.rglob("*")) if p.is_file() and p.suffix.lower() in IMAGE_EXTS]
            if sub_imgs:
                bundles.append((derive_material_base_name(sub_imgs, sub.name), sub_imgs))

    return bundles


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Batch-convert Poly Haven & AmbientCG CC0 PBR maps into Fallout 4 BC7 _d.dds and BC5 _n.dds/_s.dds."
    )
    parser.add_argument("--in", dest="input_path", type=Path, required=True, help="Staging directory or AmbientCG .zip")
    parser.add_argument("--out", dest="output_dir", type=Path, required=True, help="Destination Data\\Textures\\... folder")
    parser.add_argument("--name", default="", help="Override output material base name (single-material mode)")
    parser.add_argument("--size", type=int, default=None, help="Force power-of-two resolution (e.g. 1024, 2048)")
    parser.add_argument("--srgb", action="store_true", help="Encode _d.dds as BC7_UNORM_SRGB instead of BC7_UNORM")
    parser.add_argument("--texconv", type=Path, default=None, help="Explicit path to texconv.exe (defaults to tools.json)")
    parser.add_argument("--report-csv", type=Path, default=None, help="Optional CSV output ledger of generated DDS files")

    args = parser.parse_args()

    try:
        texconv_exe = resolve_texconv(args.texconv)
        print(f"[INFO] Using texconv.exe: {texconv_exe}")

        with tempfile.TemporaryDirectory(prefix="fo4_dds_batch_") as tmp_str:
            tmp_root = Path(tmp_str)
            bundles = collect_material_folders(args.input_path, tmp_root / "unzipped")

            if not bundles:
                print(f"[WARN] No PBR image files or ZIP packages found under: {args.input_path}")
                return 1

            generated_rows: List[List[str]] = []
            diffuse_fmt = "BC7_UNORM_SRGB" if args.srgb else "BC7_UNORM"

            for idx, (auto_name, files) in enumerate(bundles):
                mat_name = args.name if (args.name and len(bundles) == 1) else auto_name
                classified: Dict[str, Path] = {}
                for f in files:
                    kind = classify_pbr_map(f)
                    if kind and kind not in classified:
                        classified[kind] = f

                print(f"\n[MATERIAL {idx + 1}/{len(bundles)}] {mat_name}")
                work_tmp = tmp_root / f"work_{idx}"
                work_tmp.mkdir(parents=True, exist_ok=True)

                if "diffuse" in classified:
                    prep_d = check_and_prepare_image(classified["diffuse"], work_tmp, target_size=args.size)
                    out_d = run_texconv(texconv_exe, prep_d, args.output_dir, f"{mat_name}_d.dds", diffuse_fmt, work_tmp)
                    sha = sha256_file(out_d)
                    print(f"  -> {out_d.name} ({diffuse_fmt}) SHA256={sha[:16]}...")
                    generated_rows.append([datetime.now(timezone.utc).isoformat(), mat_name, "diffuse", diffuse_fmt, str(out_d), sha])

                if "normal_dx" in classified or "normal_gl" in classified:
                    use_gl = "normal_dx" not in classified
                    norm_src = classified["normal_dx"] if not use_gl else classified["normal_gl"]
                    prep_n = check_and_prepare_image(
                        norm_src, work_tmp, target_size=args.size, flip_green=use_gl
                    )
                    out_n = run_texconv(texconv_exe, prep_n, args.output_dir, f"{mat_name}_n.dds", "BC5_UNORM", work_tmp)
                    sha = sha256_file(out_n)
                    flip_note = " (flipped OpenGL Y->DX)" if use_gl else ""
                    print(f"  -> {out_n.name} (BC5_UNORM{flip_note}) SHA256={sha[:16]}...")
                    generated_rows.append([datetime.now(timezone.utc).isoformat(), mat_name, "normal", "BC5_UNORM", str(out_n), sha])

                if any(k in classified for k in ("roughness", "metalness", "arm")):
                    prep_s = build_fo4_specular_gloss_png(
                        tmp_dir=work_tmp,
                        base_name=mat_name,
                        roughness_path=classified.get("roughness"),
                        metalness_path=classified.get("metalness"),
                        arm_path=classified.get("arm"),
                        target_size=args.size,
                    )
                    out_s = run_texconv(texconv_exe, prep_s, args.output_dir, f"{mat_name}_s.dds", "BC5_UNORM", work_tmp)
                    sha = sha256_file(out_s)
                    print(f"  -> {out_s.name} (BC5_UNORM R=Spec G=Gloss) SHA256={sha[:16]}...")
                    generated_rows.append([datetime.now(timezone.utc).isoformat(), mat_name, "specular_gloss", "BC5_UNORM", str(out_s), sha])

            if args.report_csv and generated_rows:
                args.report_csv.parent.mkdir(parents=True, exist_ok=True)
                write_hdr = not args.report_csv.exists()
                with args.report_csv.open("a", newline="", encoding="utf-8") as cf:
                    w = csv.writer(cf)
                    if write_hdr:
                        w.writerow(["timestamp_utc", "material", "map_type", "dxgi_format", "output_dds", "sha256"])
                    w.writerows(generated_rows)

            print(f"\n[DONE] Generated {len(generated_rows)} Fallout 4 DDS file(s) in {args.output_dir}")
            return 0

    except Exception as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
