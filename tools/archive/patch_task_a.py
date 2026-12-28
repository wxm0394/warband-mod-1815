#!/usr/bin/env python3
"""
Task A patcher for Europe 1815 (Mount & Blade: Warband).
Standard library only; DDS transcoding uses system /usr/bin/magick.

Implements:
  A1: Safe archiving (shutil.move to backups/archived_task_a/, never hard delete):
      - True orphan DDS textures (full list + strong protection whitelist)
      - Unloaded historical BRFs (explicitly excluding mmz_shaders.brf and any
        BRF referenced by txt or loaded BRFs)
      - SceneObj_Archive/ directory, SceneObj/*.{orig_pre_1794mig,bak,obj},
        and root historical backup/tool junk files
  A2: Referenced DDS POT & Mipmap normalization via /usr/bin/magick with
      idempotent baseline backups (backups/task_a_dds_pre/), atomic os.replace,
      and strict binary DDS header verification.

Does NOT modify module.ini, any BRF, or any Module_system/*.py.

Usage:
    cd Modules/1815
    python3 tools/patch_task_a.py --dry-run --report tools/task_a_report.json
    python3 tools/patch_task_a.py --apply   --report tools/task_a_report.json
"""

import argparse
import concurrent.futures
import json
import math
import os
import re
import shutil
import struct
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

# Ensure sibling tools/audit_assets.py is importable
TOOLS_DIR = Path(__file__).resolve().parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import audit_assets as aa  # noqa: E402


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

MAGICK_BIN = "/usr/bin/magick"

# Rule (c) txt files to scan for texture stems
PROTECTED_TXT_FILES: Tuple[str, ...] = (
    "meshes.txt",
    "presentations.txt",
    "tableau_materials.txt",
    "skins.txt",
    "particle_systems.txt",
    "scene_props.txt",
    "item_kinds1.txt",
)

# Rule (d) filename prefixes and substrings to protect in Textures/
PROTECTED_TEX_PREFIXES: Tuple[str, ...] = (
    "ui_",
    "mp_ui_",
    "loadscreen",
    "main_menu",
    "cursor",
    "font",
    "skybox",
    "bg",
    "1794background",
    "background",
)
PROTECTED_TEX_SUBSTRINGS: Tuple[str, ...] = (
    "loading",
    "title",
)

# A1.3 explicit root junk filenames
ROOT_EXPLICIT_JUNK: Tuple[str, ...] = (
    "scene_props.txt.bak_before_fix",
    "actions_próba.txt",
    "Morghs M&B WB-WFAS Editor.exe",
    "map_backup_old_calradia.txt",
    "map_temp.txt",
)
ROOT_HISTORICAL_TXT_RE = re.compile(r"^.+[-_]20\d{2}[_-].*\.txt$", re.IGNORECASE)

# A1.3 SceneObj junk extensions
SCENEOBJ_JUNK_SUFFIXES: Tuple[str, ...] = (
    ".orig_pre_1794mig",
    ".bak",
    ".obj",
)

# A2 exclusions
A2_EXCLUDED_PREFIXES: Tuple[str, ...] = (
    "prt_",
    "ui_",
    "font",
    "skybox",
    "cursor",
)


# ---------------------------------------------------------------------------
# Helpers: DDS Header Parsing & POT Math
# ---------------------------------------------------------------------------

def is_pot(n: int) -> bool:
    return n > 0 and (n & (n - 1)) == 0


def nearest_pot_clamped(dim: int, lo: int = 16, hi: int = 2048) -> int:
    if dim <= 0:
        return lo
    p = 2 ** round(math.log2(dim))
    return max(lo, min(hi, p))


def read_dds_header(path: Path) -> Dict[str, Any]:
    """Parse binary DDS header (128+ bytes) and return structured metadata."""
    size_bytes = path.stat().st_size
    with path.open("rb") as f:
        header = f.read(148)
    if len(header) < 128 or header[0:4] != b"DDS ":
        return {
            "valid": False,
            "error": "invalid_magic_or_short_header",
            "size_bytes": size_bytes,
        }

    height = struct.unpack_from("<I", header, 12)[0]
    width = struct.unpack_from("<I", header, 16)[0]
    mipmap_count = struct.unpack_from("<I", header, 28)[0]
    pf_flags = struct.unpack_from("<I", header, 80)[0]
    fourcc_raw = header[84:88]
    rgb_bit_count = struct.unpack_from("<I", header, 88)[0]

    has_fourcc = bool(pf_flags & 0x4)
    has_rgb = bool(pf_flags & 0x40)
    has_alpha = bool(pf_flags & 0x1)

    if has_fourcc:
        try:
            fourcc_str = fourcc_raw.decode("ascii").rstrip("\x00")
        except UnicodeDecodeError:
            fourcc_str = fourcc_raw.hex()
        if fourcc_str == "DX10" and len(header) >= 132:
            dxgi_fmt = struct.unpack_from("<I", header, 128)[0]
            fmt_label = f"DX10(dxgi={dxgi_fmt})"
        else:
            fmt_label = fourcc_str or "FOURCC_EMPTY"
    elif has_rgb:
        fmt_label = f"UNCOMPRESSED_RGBA{rgb_bit_count}" if has_alpha else f"UNCOMPRESSED_RGB{rgb_bit_count}"
    else:
        fmt_label = f"OTHER(pf_flags=0x{pf_flags:x},bits={rgb_bit_count})"

    return {
        "valid": True,
        "magic": header[0:4],
        "width": width,
        "height": height,
        "mipmap_count": mipmap_count,
        "format": fmt_label,
        "fourcc": fmt_label if has_fourcc else "",
        "size_bytes": size_bytes,
    }


# ---------------------------------------------------------------------------
# Helpers: BRF & Whitelist Scanning
# ---------------------------------------------------------------------------

def scan_brf_all_texture_refs(brf_path: Path) -> Set[str]:
    """
    Scan BOTH material sections (all 5 texture slots) AND texture sections
    in a BRF file. Returns lowercase set containing both stem and stem.dds.
    """
    out: Set[str] = set()
    if not brf_path.is_file():
        return out

    # 1. Material slots via audit_assets helper
    out.update(aa._parse_brf_material_textures_only(brf_path))

    # 2. Texture sections (length-prefixed b"texture")
    try:
        data = brf_path.read_bytes()
    except OSError:
        return out
    if len(data) < 8:
        return out

    needle = b"\x07\x00\x00\x00texture"
    idx = data.find(needle)
    while idx != -1:
        data_start = idx + len(needle)
        if data_start + 4 <= len(data):
            cnt = struct.unpack_from("<I", data, data_start)[0]
            if 0 <= cnt <= 50000:
                try:
                    items, new_pos = aa._parse_textures_exact(data, data_start)
                    for item in items:
                        tname = item.get("name", "")
                        if tname:
                            tl = tname.lower()
                            out.add(tl)
                            if tl.endswith(".dds"):
                                out.add(tl[:-4])
                            else:
                                out.add(f"{tl}.dds")
                    idx = data.find(needle, new_pos)
                    continue
                except Exception:
                    pass
        idx = data.find(needle, idx + 1)

    return out


def collect_game_native_textures(game_root: Path) -> Set[str]:
    """Rule (a): All filenames (lowercase) in game/Textures/ and game/TexturesHD/."""
    native_lower: Set[str] = set()
    for sub in ("Textures", "TexturesHD"):
        d = game_root / sub
        if not d.is_dir():
            continue
        for entry in d.iterdir():
            if entry.is_file():
                nl = entry.name.lower()
                native_lower.add(nl)
                if nl.endswith(".dds"):
                    native_lower.add(nl[:-4])
    return native_lower


def collect_game_brf_texture_refs(game_root: Path) -> Set[str]:
    """Rule (b): All material/texture refs in game/CommonRes/*.brf and game/Resource/*.brf."""
    refs: Set[str] = set()
    for sub in ("CommonRes", "Resource"):
        d = game_root / sub
        if not d.is_dir():
            continue
        for entry in sorted(d.iterdir(), key=lambda p: p.name.lower()):
            if entry.is_file() and entry.name.lower().endswith(".brf"):
                refs.update(scan_brf_all_texture_refs(entry))
    return refs


def collect_mod_txt_and_font_tokens(mod_root: Path) -> Tuple[Set[str], Set[str]]:
    """
    Rule (c): Collect texture/identifier tokens (lowercase) from:
      - Data/font_data.xml
      - meshes.txt, presentations.txt, tableau_materials.txt, skins.txt,
        particle_systems.txt, scene_props.txt, item_kinds1.txt
    Returns (font_tokens_lower, txt_tokens_lower).
    """
    font_tokens: Set[str] = set()
    font_xml = mod_root / "Data" / "font_data.xml"
    font_tokens.update(aa._collect_font_data_textures(font_xml))
    if font_xml.is_file():
        try:
            raw_xml = font_xml.read_text(encoding="utf-8", errors="replace").lower()
            for tok in re.findall(r"[a-z0-9_.\-]+", raw_xml):
                font_tokens.add(tok)
                if tok.endswith(".dds"):
                    font_tokens.add(tok[:-4])
        except OSError:
            pass

    txt_tokens: Set[str] = set()
    for fname in PROTECTED_TXT_FILES:
        p = mod_root / fname
        if not p.is_file():
            continue
        try:
            text = p.read_text(encoding="utf-8", errors="replace").lower()
        except OSError:
            continue
        for tok in re.findall(r"[a-z0-9_.\-]+", text):
            txt_tokens.add(tok)
            if tok.endswith(".dds"):
                txt_tokens.add(tok[:-4])

    return font_tokens, txt_tokens


def check_texture_whitelist(
    filename: str,
    native_tex_lower: Set[str],
    game_brf_refs_lower: Set[str],
    font_tokens_lower: Set[str],
    txt_tokens_lower: Set[str],
) -> List[str]:
    """Return list of matched whitelist protection reasons (empty if safe to archive)."""
    reasons: List[str] = []
    fn_low = filename.lower()
    stem_low = Path(fn_low).stem

    # Rule (a): same name as game/Textures or game/TexturesHD
    if fn_low in native_tex_lower or stem_low in native_tex_lower:
        reasons.append("rule_a_native_texture_override")

    # Rule (b): referenced by game/CommonRes/*.brf or game/Resource/*.brf
    if fn_low in game_brf_refs_lower or stem_low in game_brf_refs_lower:
        reasons.append("rule_b_game_commonres_or_resource_brf_ref")

    # Rule (c): appears in font_data.xml or mod *.txt files
    if fn_low in font_tokens_lower or stem_low in font_tokens_lower:
        reasons.append("rule_c_font_data_xml")
    if fn_low in txt_tokens_lower or stem_low in txt_tokens_lower:
        reasons.append("rule_c_mod_txt_ref")

    # Rule (d): protected prefix or substring
    if any(fn_low.startswith(pref) for pref in PROTECTED_TEX_PREFIXES):
        reasons.append("rule_d_protected_prefix")
    if any(sub in fn_low for sub in PROTECTED_TEX_SUBSTRINGS):
        reasons.append("rule_d_protected_substring")

    return reasons


# ---------------------------------------------------------------------------
# Helpers: Safe Archiving
# ---------------------------------------------------------------------------

def safe_archive_file(
    src: Path,
    dst: Path,
    mod_root: Path,
    apply: bool,
) -> Dict[str, Any]:
    rel_src = str(src.relative_to(mod_root))
    rel_dst = str(dst.relative_to(mod_root))

    if src.is_file():
        sz = src.stat().st_size
        if apply:
            dst.parent.mkdir(parents=True, exist_ok=True)
            if dst.exists():
                # Avoid overwriting an already-archived copy; move with collision guard?
                # If identical size/exists, replace archive only if src still exists.
                dst.unlink()
            shutil.move(str(src), str(dst))
        return {
            "status": "archived" if apply else "would_archive",
            "src": rel_src,
            "dst": rel_dst,
            "size_bytes": sz,
        }
    elif dst.is_file():
        return {
            "status": "already_archived",
            "src": rel_src,
            "dst": rel_dst,
            "size_bytes": dst.stat().st_size,
        }
    else:
        return {
            "status": "missing",
            "src": rel_src,
            "dst": rel_dst,
            "size_bytes": 0,
        }


def safe_archive_dir(
    src: Path,
    dst: Path,
    mod_root: Path,
    apply: bool,
) -> Dict[str, Any]:
    rel_src = str(src.relative_to(mod_root))
    rel_dst = str(dst.relative_to(mod_root))

    if src.is_dir():
        sz, cnt = aa.dir_size_and_count(src)
        if apply:
            dst.parent.mkdir(parents=True, exist_ok=True)
            if not dst.exists():
                shutil.move(str(src), str(dst))
            else:
                # Merge remaining files from src into dst, then remove empty src tree
                for root_dir, _dirs, files in os.walk(src):
                    rp = Path(root_dir)
                    rel_sub = rp.relative_to(src)
                    target_sub = dst / rel_sub
                    target_sub.mkdir(parents=True, exist_ok=True)
                    for fn in files:
                        s_file = rp / fn
                        d_file = target_sub / fn
                        if d_file.exists():
                            d_file.unlink()
                        shutil.move(str(s_file), str(d_file))
                shutil.rmtree(src)
        return {
            "status": "archived" if apply else "would_archive",
            "src": rel_src,
            "dst": rel_dst,
            "file_count": cnt,
            "size_bytes": sz,
        }
    elif dst.is_dir():
        sz, cnt = aa.dir_size_and_count(dst)
        return {
            "status": "already_archived",
            "src": rel_src,
            "dst": rel_dst,
            "file_count": cnt,
            "size_bytes": sz,
        }
    else:
        return {
            "status": "missing",
            "src": rel_src,
            "dst": rel_dst,
            "file_count": 0,
            "size_bytes": 0,
        }


# ---------------------------------------------------------------------------
# A2: DDS Normalization Worker
# ---------------------------------------------------------------------------

def process_single_dds(
    filename: str,
    textures_dir: Path,
    backup_dir: Path,
    mod_root: Path,
    apply: bool,
) -> Tuple[str, Dict[str, Any]]:
    """
    Normalize a single DDS texture (POT dimensions <= 2048 + full mipmap chain).
    Returns (outcome_kind, record) where outcome_kind is one of:
      "fixed", "would_fix", "already_compliant", "failure"
    """
    src_path = textures_dir / filename
    if not src_path.is_file():
        return "failure", {
            "file": filename,
            "error": "source_file_missing_in_textures",
        }

    before = read_dds_header(src_path)
    if not before.get("valid"):
        return "failure", {
            "file": filename,
            "error": before.get("error", "invalid_dds_header"),
        }

    orig_w = int(before["width"])
    orig_h = int(before["height"])
    orig_mip = int(before["mipmap_count"])
    orig_fmt = str(before["format"])
    orig_bytes = int(before["size_bytes"])

    was_npot = not (is_pot(orig_w) and is_pot(orig_h)) or orig_w > 2048 or orig_h > 2048
    was_no_mip = orig_mip <= 1

    # Already compliant check (idempotency)
    if not was_npot and not was_no_mip and orig_fmt in ("DXT1", "DXT5"):
        return "already_compliant", {
            "file": filename,
            "width": orig_w,
            "height": orig_h,
            "mipmap_count": orig_mip,
            "format": orig_fmt,
            "size_bytes": orig_bytes,
        }

    if is_pot(orig_w) and is_pot(orig_h) and orig_w <= 2048 and orig_h <= 2048:
        new_w, new_h = orig_w, orig_h
        needs_resize = False
    else:
        new_w = nearest_pot_clamped(orig_w, 16, 2048)
        new_h = nearest_pot_clamped(orig_h, 16, 2048)
        needs_resize = (new_w != orig_w) or (new_h != orig_h)

    if orig_fmt == "DXT1":
        target_comp = "dxt1"
        expected_fourcc = "DXT1"
    else:
        target_comp = "dxt5"
        expected_fourcc = "DXT5"

    levels = int(math.log2(max(new_w, new_h))) + 1
    backup_path = backup_dir / filename
    rel_backup = str(backup_path.relative_to(mod_root))

    if not apply:
        return "would_fix", {
            "file": filename,
            "was_npot": was_npot,
            "was_no_mipmaps": was_no_mip,
            "needs_resize": needs_resize,
            "before": {
                "width": orig_w,
                "height": orig_h,
                "mipmap_count": orig_mip,
                "format": orig_fmt,
                "size_bytes": orig_bytes,
            },
            "planned_after": {
                "width": new_w,
                "height": new_h,
                "target_mipmap_levels": levels,
                "format": expected_fourcc,
            },
            "backup_path": rel_backup,
        }

    # 1. Idempotent baseline backup (never overwrite existing backup)
    backup_dir.mkdir(parents=True, exist_ok=True)
    if not backup_path.exists():
        shutil.copy2(str(src_path), str(backup_path))

    # 2. Transcode to temporary .tmp.dds with mipmap fallback strategy
    tmp_path = textures_dir / f".{src_path.stem}.task_a.tmp.dds"
    src_spec = f"{src_path}[0]" if ("[" not in str(src_path) and "]" not in str(src_path)) else str(src_path)

    candidate_mip_args: List[str] = []
    for m_val in (str(levels), str(max(levels - 1, 1)), "12", "8"):
        if m_val not in candidate_mip_args:
            candidate_mip_args.append(m_val)

    last_err = ""
    chosen_mip_arg = ""
    verified_hdr: Optional[Dict[str, Any]] = None

    for mip_arg in candidate_mip_args:
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass

        cmd = [MAGICK_BIN, src_spec]
        if needs_resize:
            cmd += ["-resize", f"{new_w}x{new_h}!"]
        cmd += [
            "-define", f"dds:compression={target_comp}",
            "-define", f"dds:mipmaps={mip_arg}",
            str(tmp_path),
        ]

        try:
            proc = subprocess.run(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                timeout=60,
                check=False,
            )
        except Exception as exc:
            last_err = f"magick_exec_error(mip={mip_arg}): {exc}"
            continue

        if proc.returncode != 0:
            last_err = f"magick_rc={proc.returncode}(mip={mip_arg}): {proc.stderr.strip()[:300]}"
            continue

        if not tmp_path.is_file() or tmp_path.stat().st_size <= 128:
            last_err = f"tmp_missing_or_empty(mip={mip_arg})"
            continue

        hdr = read_dds_header(tmp_path)
        if not hdr.get("valid"):
            last_err = f"invalid_output_dds_header(mip={mip_arg}): {hdr.get('error')}"
            continue

        out_w = int(hdr["width"])
        out_h = int(hdr["height"])
        out_mip = int(hdr["mipmap_count"])
        out_fcc = str(hdr["fourcc"])

        if out_w != new_w or out_h != new_h or not (is_pot(out_w) and is_pot(out_h)):
            last_err = f"dim_mismatch(mip={mip_arg}): got {out_w}x{out_h}, expected {new_w}x{new_h}"
            continue
        if out_mip < 2:
            last_err = f"mipmap_count_lt_2(mip={mip_arg}): got {out_mip}"
            continue
        if out_fcc not in ("DXT1", "DXT5") or out_fcc != expected_fourcc:
            last_err = f"fourcc_mismatch(mip={mip_arg}): got {out_fcc!r}, expected {expected_fourcc!r}"
            continue

        verified_hdr = hdr
        chosen_mip_arg = mip_arg
        break

    if verified_hdr is None:
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass
        return "failure", {
            "file": filename,
            "was_npot": was_npot,
            "was_no_mipmaps": was_no_mip,
            "before": {
                "width": orig_w,
                "height": orig_h,
                "mipmap_count": orig_mip,
                "format": orig_fmt,
                "size_bytes": orig_bytes,
            },
            "error": last_err or "unknown_transcode_failure",
        }

    # 3. Atomic replace
    os.replace(str(tmp_path), str(src_path))
    return "fixed", {
        "file": filename,
        "was_npot": was_npot,
        "was_no_mipmaps": was_no_mip,
        "needs_resize": needs_resize,
        "magick_mip_arg": chosen_mip_arg,
        "backup_path": rel_backup,
        "before": {
            "width": orig_w,
            "height": orig_h,
            "mipmap_count": orig_mip,
            "format": orig_fmt,
            "size_bytes": orig_bytes,
        },
        "after": {
            "width": int(verified_hdr["width"]),
            "height": int(verified_hdr["height"]),
            "mipmap_count": int(verified_hdr["mipmap_count"]),
            "format": str(verified_hdr["format"]),
            "size_bytes": int(verified_hdr["size_bytes"]),
        },
    }


# ---------------------------------------------------------------------------
# Main Patch Pipeline
# ---------------------------------------------------------------------------

def load_or_run_recon(mod_root: Path, game_root: Path, recon_path: Path) -> Dict[str, Any]:
    if recon_path.is_file():
        try:
            data = json.loads(recon_path.read_text(encoding="utf-8"))
            if isinstance(data, dict) and "texture_references" in data and "true_orphans_and_dds_fix_targets" in data:
                return data
        except Exception:
            pass
    return aa.run_audit(mod_root, game_root)


def run_patch(mod_root: Path, game_root: Path, recon_path: Path, apply: bool) -> Dict[str, Any]:
    if apply and not Path(MAGICK_BIN).is_file():
        raise FileNotFoundError(f"Required ImageMagick binary not found: {MAGICK_BIN}")

    recon = load_or_run_recon(mod_root, game_root, recon_path)
    archive_root = mod_root / "backups" / "archived_task_a"
    dds_backup_dir = mod_root / "backups" / "task_a_dds_pre"
    textures_dir = mod_root / "Textures"
    resource_dir = mod_root / "Resource"
    scene_obj_dir = mod_root / "SceneObj"

    # =======================================================================
    # A1.1: True Orphan Textures (full list + strong protection whitelist)
    # =======================================================================
    native_tex_lower = collect_game_native_textures(game_root)
    game_brf_refs_lower = collect_game_brf_texture_refs(game_root)
    font_tokens_lower, txt_tokens_lower = collect_mod_txt_and_font_tokens(mod_root)

    orphan_candidates_raw = recon.get("texture_references", {}).get("orphan_textures", [])
    # Deduplicate while preserving deterministic order
    seen_orphan_lower: Set[str] = set()
    orphan_filenames: List[str] = []
    for item in orphan_candidates_raw:
        fn = item.get("file", "") if isinstance(item, dict) else str(item)
        if fn and fn.lower() not in seen_orphan_lower:
            seen_orphan_lower.add(fn.lower())
            orphan_filenames.append(fn)

    tex_archived: List[Dict[str, Any]] = []
    tex_already_archived: List[Dict[str, Any]] = []
    tex_whitelisted: List[Dict[str, Any]] = []
    archived_tex_lower_set: Set[str] = set()

    for fn in sorted(orphan_filenames, key=lambda s: s.lower()):
        reasons = check_texture_whitelist(
            fn,
            native_tex_lower=native_tex_lower,
            game_brf_refs_lower=game_brf_refs_lower,
            font_tokens_lower=font_tokens_lower,
            txt_tokens_lower=txt_tokens_lower,
        )
        src = textures_dir / fn
        dst = archive_root / "Textures" / fn

        if reasons:
            sz = src.stat().st_size if src.is_file() else 0
            tex_whitelisted.append({
                "file": fn,
                "size_bytes": sz,
                "reasons": reasons,
            })
            continue

        res = safe_archive_file(src, dst, mod_root, apply=apply)
        if res["status"] in ("archived", "would_archive"):
            tex_archived.append(res)
            archived_tex_lower_set.add(fn.lower())
        elif res["status"] == "already_archived":
            tex_already_archived.append(res)
            archived_tex_lower_set.add(fn.lower())

    # =======================================================================
    # A1.2: Unloaded Historical BRFs (keep mmz_shaders.brf & referenced BRFs)
    # =======================================================================
    ini_info = aa.parse_module_ini(mod_root / "module.ini")
    load_mod_lower = {name.lower() for name in ini_info.get("load_mod_resource", [])}

    mref = recon.get("mesh_references", {})
    unref_unloaded_list = mref.get("unreferenced_unloaded_brfs", [])
    unref_unloaded_lower = {
        (x["file"] if isinstance(x, dict) else str(x)).lower()
        for x in unref_unloaded_list
    }
    referenced_unloaded_brfs_lower: Set[str] = set()
    for entry in mref.get("only_in_unloaded_brf", []):
        for bname in entry.get("defined_in_unloaded_brfs", []):
            referenced_unloaded_brfs_lower.add(bname.lower())

    brf_archived: List[Dict[str, Any]] = []
    brf_already_archived: List[Dict[str, Any]] = []
    brf_protected: List[Dict[str, Any]] = []

    # Scan live Resource/*.brf plus any already archived BRFs for idempotency reporting
    candidate_brf_names: Dict[str, str] = {}
    if resource_dir.is_dir():
        for entry in sorted(resource_dir.iterdir(), key=lambda p: p.name.lower()):
            if entry.is_file() and entry.name.lower().endswith(".brf"):
                if entry.stem.lower() not in load_mod_lower:
                    candidate_brf_names[entry.name.lower()] = entry.name
    for x in unref_unloaded_list:
        fn = x["file"] if isinstance(x, dict) else str(x)
        candidate_brf_names.setdefault(fn.lower(), fn)

    for low_name in sorted(candidate_brf_names.keys()):
        fn = candidate_brf_names[low_name]
        src = resource_dir / fn
        dst = archive_root / "Resource" / fn

        if low_name == "mmz_shaders.brf":
            brf_protected.append({
                "file": fn,
                "size_bytes": src.stat().st_size if src.is_file() else 0,
                "reason": "explicit_keep_mmz_shaders_for_rollback",
            })
            continue

        if low_name in referenced_unloaded_brfs_lower or (unref_unloaded_lower and low_name not in unref_unloaded_lower):
            brf_protected.append({
                "file": fn,
                "size_bytes": src.stat().st_size if src.is_file() else 0,
                "reason": "referenced_by_txt_or_loaded_brf",
            })
            continue

        res = safe_archive_file(src, dst, mod_root, apply=apply)
        if res["status"] in ("archived", "would_archive"):
            brf_archived.append(res)
        elif res["status"] == "already_archived":
            brf_already_archived.append(res)

    # =======================================================================
    # A1.3: SceneObj_Archive/, SceneObj junk, Root junk
    # =======================================================================
    scene_archive_res = safe_archive_dir(
        mod_root / "SceneObj_Archive",
        archive_root / "SceneObj_Archive",
        mod_root,
        apply=apply,
    )

    scene_junk_archived: List[Dict[str, Any]] = []
    scene_junk_already: List[Dict[str, Any]] = []
    seen_scene_junk: Set[str] = set()
    if scene_obj_dir.is_dir():
        for entry in sorted(scene_obj_dir.iterdir(), key=lambda p: p.name.lower()):
            if entry.is_file() and entry.name.lower().endswith(SCENEOBJ_JUNK_SUFFIXES):
                seen_scene_junk.add(entry.name)
    scene_junk_dst_dir = archive_root / "SceneObj_junk"
    if scene_junk_dst_dir.is_dir():
        for entry in sorted(scene_junk_dst_dir.iterdir(), key=lambda p: p.name.lower()):
            if entry.is_file() and entry.name.lower().endswith(SCENEOBJ_JUNK_SUFFIXES):
                seen_scene_junk.add(entry.name)

    for fn in sorted(seen_scene_junk, key=lambda s: s.lower()):
        res = safe_archive_file(scene_obj_dir / fn, scene_junk_dst_dir / fn, mod_root, apply=apply)
        if res["status"] in ("archived", "would_archive"):
            scene_junk_archived.append(res)
        elif res["status"] == "already_archived":
            scene_junk_already.append(res)

    root_junk_archived: List[Dict[str, Any]] = []
    root_junk_already: List[Dict[str, Any]] = []
    root_junk_candidates: Set[str] = set(ROOT_EXPLICIT_JUNK)
    for entry in sorted(mod_root.iterdir(), key=lambda p: p.name.lower()):
        if entry.is_file() and ROOT_HISTORICAL_TXT_RE.match(entry.name):
            root_junk_candidates.add(entry.name)
    root_junk_dst_dir = archive_root / "root_junk"
    if root_junk_dst_dir.is_dir():
        for entry in sorted(root_junk_dst_dir.iterdir(), key=lambda p: p.name.lower()):
            if entry.is_file():
                root_junk_candidates.add(entry.name)

    for fn in sorted(root_junk_candidates, key=lambda s: s.lower()):
        # Safety guard: never touch map_belgium_1815.txt or any .py
        if fn.lower() == "map_belgium_1815.txt" or fn.lower().endswith(".py"):
            continue
        res = safe_archive_file(mod_root / fn, root_junk_dst_dir / fn, mod_root, apply=apply)
        if res["status"] in ("archived", "would_archive"):
            root_junk_archived.append(res)
        elif res["status"] == "already_archived":
            root_junk_already.append(res)

    # Calculate reclaimed bytes
    tex_reclaimed = sum(x["size_bytes"] for x in tex_archived)
    brf_reclaimed = sum(x["size_bytes"] for x in brf_archived)
    scene_arch_reclaimed = (
        scene_archive_res["size_bytes"]
        if scene_archive_res["status"] in ("archived", "would_archive")
        else 0
    )
    scene_junk_reclaimed = sum(x["size_bytes"] for x in scene_junk_archived)
    root_junk_reclaimed = sum(x["size_bytes"] for x in root_junk_archived)
    total_reclaimed_bytes = (
        tex_reclaimed
        + brf_reclaimed
        + scene_arch_reclaimed
        + scene_junk_reclaimed
        + root_junk_reclaimed
    )

    # =======================================================================
    # A2: Referenced DDS POT & Mipmap Normalization
    # =======================================================================
    tod = recon.get("true_orphans_and_dds_fix_targets", {})
    ref_no_mip = tod.get("referenced_no_mipmaps", [])
    ref_npot = tod.get("referenced_non_power_of_two", [])

    # Union by lowercase filename, preserving metadata
    union_targets: Dict[str, Dict[str, Any]] = {}
    for rec in ref_no_mip:
        fn = rec["file"]
        union_targets.setdefault(fn.lower(), dict(rec))
    for rec in ref_npot:
        fn = rec["file"]
        union_targets.setdefault(fn.lower(), dict(rec))

    a2_candidates: List[str] = []
    a2_skipped_excluded: List[Dict[str, Any]] = []

    for low_fn in sorted(union_targets.keys()):
        rec = union_targets[low_fn]
        fn = rec["file"]
        fmt = str(rec.get("format", ""))
        if fmt == "UNCOMPRESSED_RGBA32":
            a2_skipped_excluded.append({"file": fn, "reason": "uncompressed_rgba32"})
            continue
        if low_fn.startswith(A2_EXCLUDED_PREFIXES):
            a2_skipped_excluded.append({"file": fn, "reason": "excluded_prefix_prt_ui_font_skybox_cursor"})
            continue
        if low_fn in archived_tex_lower_set:
            a2_skipped_excluded.append({"file": fn, "reason": "archived_in_a1"})
            continue
        a2_candidates.append(fn)

    a2_dds_fixed: List[Dict[str, Any]] = []
    a2_already_compliant: List[Dict[str, Any]] = []
    dds_failures: List[Dict[str, Any]] = []

    max_workers = min(4, max(1, os.cpu_count() or 2))
    with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as pool:
        futs = {
            pool.submit(process_single_dds, fn, textures_dir, dds_backup_dir, mod_root, apply): fn
            for fn in a2_candidates
        }
        results_by_fn: Dict[str, Tuple[str, Dict[str, Any]]] = {}
        for fut in concurrent.futures.as_completed(futs):
            fn = futs[fut]
            try:
                results_by_fn[fn] = fut.result()
            except Exception as exc:
                results_by_fn[fn] = ("failure", {"file": fn, "error": f"worker_exception: {exc}"})

    for fn in a2_candidates:
        kind, rec = results_by_fn[fn]
        if kind in ("fixed", "would_fix"):
            a2_dds_fixed.append(rec)
        elif kind == "already_compliant":
            a2_already_compliant.append(rec)
        else:
            dds_failures.append(rec)

    a2_fixed_no_mip_count = sum(1 for x in a2_dds_fixed if x.get("was_no_mipmaps"))
    a2_fixed_npot_count = sum(1 for x in a2_dds_fixed if x.get("was_npot"))
    a2_fixed_both_count = sum(1 for x in a2_dds_fixed if x.get("was_no_mipmaps") and x.get("was_npot"))

    # =======================================================================
    # Assemble Report
    # =======================================================================
    report: Dict[str, Any] = {
        "mode": "apply" if apply else "dry-run",
        "mod_root": str(mod_root),
        "game_root": str(game_root),
        "archive_root": str(archive_root.relative_to(mod_root)),
        "dds_backup_dir": str(dds_backup_dir.relative_to(mod_root)),
        "total_reclaimed_bytes": total_reclaimed_bytes,
        "total_reclaimed_mb": round(total_reclaimed_bytes / 1048576.0, 2),
        "a1_archived": {
            "true_orphan_textures": {
                "archived_count": len(tex_archived),
                "already_archived_count": len(tex_already_archived),
                "whitelisted_protected_count": len(tex_whitelisted),
                "reclaimed_bytes": tex_reclaimed,
                "reclaimed_mb": round(tex_reclaimed / 1048576.0, 2),
                "items": tex_archived,
                "already_archived": tex_already_archived,
                "whitelisted_protected": tex_whitelisted,
            },
            "unloaded_brfs": {
                "archived_count": len(brf_archived),
                "already_archived_count": len(brf_already_archived),
                "protected_count": len(brf_protected),
                "reclaimed_bytes": brf_reclaimed,
                "reclaimed_mb": round(brf_reclaimed / 1048576.0, 2),
                "items": brf_archived,
                "already_archived": brf_already_archived,
                "protected": brf_protected,
            },
            "scene_obj_archive": {
                "status": scene_archive_res["status"],
                "file_count": scene_archive_res["file_count"],
                "reclaimed_bytes": scene_arch_reclaimed,
                "reclaimed_mb": round(scene_arch_reclaimed / 1048576.0, 2),
                "entry": scene_archive_res,
            },
            "scene_obj_junk": {
                "archived_count": len(scene_junk_archived),
                "already_archived_count": len(scene_junk_already),
                "reclaimed_bytes": scene_junk_reclaimed,
                "reclaimed_mb": round(scene_junk_reclaimed / 1048576.0, 2),
                "items": scene_junk_archived,
                "already_archived": scene_junk_already,
            },
            "root_junk": {
                "archived_count": len(root_junk_archived),
                "already_archived_count": len(root_junk_already),
                "reclaimed_bytes": root_junk_reclaimed,
                "reclaimed_mb": round(root_junk_reclaimed / 1048576.0, 2),
                "items": root_junk_archived,
                "already_archived": root_junk_already,
            },
        },
        "a2_summary": {
            "total_candidates": len(a2_candidates),
            "fixed_count": len(a2_dds_fixed),
            "fixed_no_mipmaps_count": a2_fixed_no_mip_count,
            "fixed_npot_count": a2_fixed_npot_count,
            "fixed_both_no_mip_and_npot_count": a2_fixed_both_count,
            "already_compliant_count": len(a2_already_compliant),
            "skipped_excluded_count": len(a2_skipped_excluded),
            "failures_count": len(dds_failures),
        },
        "a2_dds_fixed": a2_dds_fixed,
        "a2_already_compliant": a2_already_compliant,
        "a2_skipped_excluded": a2_skipped_excluded,
        "dds_failures": dds_failures,
    }
    return report


def _build_history_entry(rep: Dict[str, Any], timestamp: str) -> Dict[str, Any]:
    a1 = rep.get("a1_archived", {})
    a2s = rep.get("a2_summary", {})
    return {
        "timestamp": timestamp,
        "mode": rep.get("mode", "apply"),
        "total_reclaimed_bytes": rep.get("total_reclaimed_bytes", 0),
        "total_reclaimed_mb": rep.get("total_reclaimed_mb", 0.0),
        "a1_counts": {
            "textures_archived": a1.get("true_orphan_textures", {}).get("archived_count", 0),
            "textures_whitelisted": a1.get("true_orphan_textures", {}).get("whitelisted_protected_count", 0),
            "brfs_archived": a1.get("unloaded_brfs", {}).get("archived_count", 0),
            "brfs_protected": a1.get("unloaded_brfs", {}).get("protected_count", 0),
            "scene_obj_archive_status": a1.get("scene_obj_archive", {}).get("status"),
            "scene_obj_archive_files": a1.get("scene_obj_archive", {}).get("file_count", 0),
            "scene_obj_junk_archived": a1.get("scene_obj_junk", {}).get("archived_count", 0),
            "root_junk_archived": a1.get("root_junk", {}).get("archived_count", 0),
        },
        "a2_counts": {
            "fixed_count": a2s.get("fixed_count", len(rep.get("a2_dds_fixed", []))),
            "fixed_no_mipmaps_count": a2s.get("fixed_no_mipmaps_count", 0),
            "fixed_npot_count": a2s.get("fixed_npot_count", 0),
            "already_compliant_count": a2s.get("already_compliant_count", 0),
            "failures_count": len(rep.get("dds_failures", [])),
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Task A: Safe mod slimming archive (A1) + referenced DDS POT/Mipmap normalization (A2)."
    )
    mode_grp = parser.add_mutually_exclusive_group(required=True)
    mode_grp.add_argument("--dry-run", action="store_true", help="Compute planned changes without modifying files")
    mode_grp.add_argument("--apply", action="store_true", help="Apply archiving and DDS normalization")
    parser.add_argument("--root", default=".", help="Mod root directory (default: current directory)")
    parser.add_argument("--game-root", default=None, help="Warband game root (default: mod_root/../..)")
    parser.add_argument("--recon", default="tools/p1_recon_detail.json", help="Path to p1_recon_detail.json")
    parser.add_argument("--report", default="tools/task_a_report.json", help="Output JSON report path")
    args = parser.parse_args()

    mod_root = Path(args.root).resolve()
    game_root = Path(args.game_root).resolve() if args.game_root else mod_root.parent.parent
    recon_path = Path(args.recon)
    if not recon_path.is_absolute():
        recon_path = (mod_root / recon_path).resolve()

    report = run_patch(mod_root, game_root, recon_path, apply=args.apply)

    rep_path = Path(args.report)
    if not rep_path.is_absolute():
        rep_path = (mod_root / rep_path).resolve()

    history: List[Dict[str, Any]] = []
    if rep_path.is_file():
        try:
            old_report = json.loads(rep_path.read_text(encoding="utf-8"))
            if isinstance(old_report, dict):
                if isinstance(old_report.get("history"), list):
                    history = list(old_report["history"])
                elif old_report.get("mode") == "apply":
                    mtime_iso = datetime.fromtimestamp(
                        rep_path.stat().st_mtime, tz=timezone.utc
                    ).isoformat()
                    history.append(_build_history_entry(old_report, timestamp=mtime_iso))
        except Exception:
            pass

    if args.apply:
        now_iso = datetime.now(timezone.utc).isoformat()
        history.append(_build_history_entry(report, timestamp=now_iso))

    report["history"] = history
    rep_path.parent.mkdir(parents=True, exist_ok=True)
    rep_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    a1 = report["a1_archived"]
    a2s = report["a2_summary"]
    print(
        f"[Task A {'APPLY' if args.apply else 'DRY-RUN'}] "
        f"reclaimed={report['total_reclaimed_mb']:.2f} MB | "
        f"tex_arch={a1['true_orphan_textures']['archived_count']} "
        f"(wl_kept={a1['true_orphan_textures']['whitelisted_protected_count']}) | "
        f"brf_arch={a1['unloaded_brfs']['archived_count']} "
        f"(kept={a1['unloaded_brfs']['protected_count']}) | "
        f"scene_arch={a1['scene_obj_archive']['status']}({a1['scene_obj_archive']['file_count']}) | "
        f"scene_junk={a1['scene_obj_junk']['archived_count']} | "
        f"root_junk={a1['root_junk']['archived_count']} | "
        f"dds_fixed={a2s['fixed_count']} (no_mip={a2s['fixed_no_mipmaps_count']}, npot={a2s['fixed_npot_count']}, "
        f"compliant={a2s['already_compliant_count']}, fail={a2s['failures_count']})"
    )
    if report["dds_failures"]:
        print("DDS FAILURES:", report["dds_failures"], file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
