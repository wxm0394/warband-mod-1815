#!/usr/bin/env python3
"""
Task B patcher for Europe 1815 (Mount & Blade: Warband).
Standard library only. Idempotent, structured material/texture-section-only BRF patcher
with mandatory byte-for-byte round-trip verification and pre-patch backups.

Implements:
  B1: Linux native OpenGL shader mapping (validated against CommonRes/core_shaders.brf
      and GLShaders/techniques.xml) + disabling mmz_shaders in module.ini.
  B2: Renaming 22 existing space-containing DDS textures to underscore equivalents
      and synchronizing all loaded BRF texture and material sections.
  B3: Deduplicating 100% byte-identical cross-BRF (and intra-BRF) materials in
      module.ini load order while preserving all conflicting materials (planks, white).

Usage:
    cd Modules/1815
    python3 tools/patch_task_b.py --dry-run --report tools/task_b_report.json
    python3 tools/patch_task_b.py --apply   --report tools/task_b_report.json
"""

import argparse
import json
import os
import re
import shutil
import struct
import sys
from collections import defaultdict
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

VALID_NEXT_TAGS = aa.SECTION_TAGS | {b"end"}

MMZ_DISABLED_LINE = "#load_mod_resource = mmz_shaders # disabled for Linux OpenGL compatibility (Task B)"

# Canonical 22 space-containing textures that have real .dds files in Modules/1815/Textures/
B2_KNOWN_SPACE_TEXTURE_STEMS: Tuple[str, ...] = (
    "British Guard",
    "British Guard Officer",
    "British Guard Officer_n",
    "British Guard Officer_s",
    "British Guard drummer",
    "British Guard drummer_n",
    "British Guard drummer_s",
    "British Guard_n",
    "British Highlander",
    "British Infantry",
    "British Infantry drummer",
    "British Infantry drummer_n",
    "British Infantry drummer_s",
    "British Infantry_n",
    "British KGL",
    "British KGL Officer",
    "British KGL Officer_n",
    "British KGL Officer_s",
    "British KGL drummer",
    "British KGL_n",
    "British Light",
    "British Light_n",
)

FLORA_MOVE_SHADERS: Set[str] = {
    "plume_shader",
    "plume_shader_instanced",
    "flora_shader_topleftmove",
    "flora_shader_topmove",
    "flora_shader_bottomleftmove",
    "flora_shader_bottommove",
    "flora_shader_toprightmove",
    "flora_shader_topleftrightmove",
    "flora_shader_bottomrightmove",
    "flora_shader_flowermove",
    "flora_shader_leftmove",
    "flora_shader_sprucemove",
}

SKIN_BUMP_SPEC_SHADERS: Set[str] = {
    "specular_shader_skin_bump_colorspec_high",
    "envmap_shader_skin_bump_colorspec",
    "envmap_shader_skin_bump",
}

NOSKIN_BUMP_SPEC_SHADERS: Set[str] = {
    "envmap_shader_noskin_bump_colorspec",
    "envmap_shader_noskin_bump",
}

PARALLAX_NOSPEC_SHADERS: Set[str] = {
    "standart_shader_bumpparallax_nospec_high_noterraincolor",
    "standart_shader_bumpparallax_nospec_high_instanced",
    "standart_shader_bumpparallaxfloor_nospec_high_noterraincolor",
}

NOBUMP_NOSPEC_SHADERS: Set[str] = {
    "standart_shader_nobump_nospec_noterraincolor",
    "standart_shader_nobump_nospec_high",
    "standart_shader_nobump_nospec_noterraincolor_instanced",
}

FLAG_SHADERS: Set[str] = {
    "flag_shader",
    "ctf_pennon_shader",
}


# ---------------------------------------------------------------------------
# Lossless BRF Texture & Material Section Parser / Serializer
# ---------------------------------------------------------------------------

def _pack_str(s: str) -> bytes:
    raw = s.encode("latin-1")
    return struct.pack("<I", len(raw)) + raw


def _is_aligned_next(data: bytes, pos: int) -> bool:
    if pos == len(data):
        return True
    if pos + 4 > len(data):
        return False
    tlen = struct.unpack_from("<I", data, pos)[0]
    if 3 <= tlen <= 16 and pos + 4 + tlen <= len(data):
        return data[pos + 4:pos + 4 + tlen] in VALID_NEXT_TAGS
    return False


def parse_textures_lossless(data: bytes, offset: int) -> Tuple[List[Dict[str, Any]], int]:
    """
    Parse a BRF texture section (len_str(name) + uint32(flags)) with end-boundary alignment check.
    Returns (textures_list, end_offset).
    """
    r = aa.BrfReader(data)
    r.pos = offset
    count = r.read_u32()
    items: List[Dict[str, Any]] = []
    for _ in range(count):
        name = r.read_str()
        flags = r.read_u32()
        items.append({"name": name, "flags": flags})
    if not _is_aligned_next(data, r.pos):
        raise ValueError(f"Texture section end misaligned at {r.pos}")
    return items, r.pos


def serialize_textures_lossless(textures: List[Dict[str, Any]]) -> bytes:
    out = bytearray(struct.pack("<I", len(textures)))
    for t in textures:
        out.extend(_pack_str(t["name"]))
        out.extend(struct.pack("<I", t["flags"]))
    return bytes(out)


def parse_materials_lossless(data: bytes, offset: int, is_warband: bool) -> Tuple[List[Dict[str, Any]], int, bool]:
    """
    Parse a BRF material section preserving exact raw trailing 16 bytes
    for guaranteed byte-for-byte round-trip serialization.
    Handles both Warband (with specular) and M&B 1.011 (without specular) layouts.
    Returns (materials_list, end_offset, has_specular).
    """
    def _try(has_specular: bool) -> Tuple[List[Dict[str, Any]], int, bool]:
        r = aa.BrfReader(data)
        r.pos = offset
        count = r.read_u32()
        mats: List[Dict[str, Any]] = []
        for _ in range(count):
            name = r.read_str()
            flags = r.read_u32()
            shader = r.read_str()
            diffuse_a = r.read_str()
            diffuse_b = r.read_str()
            bump = r.read_str()
            enviro = r.read_str()
            specular = r.read_str() if has_specular else "none"
            if r.pos + 16 > r.n:
                raise ValueError("EOF reading material trailing floats")
            trailing = data[r.pos:r.pos + 16]
            r.pos += 16
            mats.append({
                "name": name,
                "flags": flags,
                "shader": shader,
                "diffuseA": diffuse_a,
                "diffuseB": diffuse_b,
                "bump": bump,
                "enviro": enviro,
                "specular": specular,
                "trailing_bytes": trailing,
            })
        if not _is_aligned_next(data, r.pos):
            raise ValueError(f"Material section end misaligned at {r.pos}")
        return mats, r.pos, has_specular

    order = (True, False) if is_warband else (False, True)
    last_err: Optional[Exception] = None
    for hs in order:
        try:
            return _try(hs)
        except Exception as exc:
            last_err = exc
    raise last_err or ValueError("material parse failed")


def serialize_materials_lossless(mats: List[Dict[str, Any]], has_specular: bool) -> bytes:
    out = bytearray(struct.pack("<I", len(mats)))
    for m in mats:
        out.extend(_pack_str(m["name"]))
        out.extend(struct.pack("<I", m["flags"]))
        out.extend(_pack_str(m["shader"]))
        out.extend(_pack_str(m["diffuseA"]))
        out.extend(_pack_str(m["diffuseB"]))
        out.extend(_pack_str(m["bump"]))
        out.extend(_pack_str(m["enviro"]))
        if has_specular:
            out.extend(_pack_str(m["specular"]))
        tb = m["trailing_bytes"]
        if len(tb) != 16:
            raise ValueError(f"Invalid trailing_bytes length {len(tb)} for {m['name']}")
        out.extend(tb)
    return bytes(out)


def parse_brf_editable_sections_from_bytes(data: bytes) -> List[Dict[str, Any]]:
    """
    Locate and parse all 'texture' and 'material' sections from raw BRF bytes
    without touching any other section. Filters false-positive markers inside
    mesh/body binary blobs via structural parsing and end-boundary alignment.
    """
    if len(data) < 8:
        return []
    is_warband = data[:10] == b"\x06\x00\x00\x00rfver "
    markers = aa._find_section_markers(data)
    sections: List[Dict[str, Any]] = []
    min_offset = 0
    for i, (m_off, sec_name, data_start) in enumerate(markers):
        if m_off < min_offset:
            continue
        if sec_name == "end":
            break
        sec_end = len(data)
        for j in range(i + 1, len(markers)):
            if markers[j][0] > data_start:
                sec_end = markers[j][0]
                break
        if sec_name == "texture":
            try:
                texs, end_pos = parse_textures_lossless(data, data_start)
                sections.append({
                    "kind": "texture",
                    "start": data_start,
                    "end": end_pos,
                    "textures": texs,
                })
                min_offset = end_pos
            except Exception:
                # False-positive 'texture' sequence inside binary blob; skip
                pass
            continue
        elif sec_name == "shader":
            try:
                _items, new_pos = aa._parse_shaders_exact(data, data_start)
                min_offset = new_pos
            except Exception:
                pass
            continue
        elif sec_name == "material":
            try:
                mats, end_pos, has_spec = parse_materials_lossless(data, data_start, is_warband)
                sections.append({
                    "kind": "material",
                    "start": data_start,
                    "end": end_pos,
                    "has_specular": has_spec,
                    "materials": mats,
                })
                min_offset = end_pos
            except Exception:
                # False-positive 'material' sequence inside binary blob; skip
                pass
            continue
        else:
            min_offset = sec_end
    return sections


def load_brf_editable_sections(brf_path: Path) -> Tuple[bytes, List[Dict[str, Any]]]:
    data = brf_path.read_bytes()
    return data, parse_brf_editable_sections_from_bytes(data)


def serialize_editable_section(sec: Dict[str, Any]) -> bytes:
    if sec["kind"] == "material":
        return serialize_materials_lossless(sec["materials"], sec["has_specular"])
    if sec["kind"] == "texture":
        return serialize_textures_lossless(sec["textures"])
    raise ValueError(f"Unknown section kind: {sec['kind']}")


def rebuild_brf_bytes(raw: bytes, sections: List[Dict[str, Any]]) -> bytes:
    """Splice modified texture & material sections back into raw BRF bytes without altering other bytes."""
    buf = bytearray(raw)
    for sec in sorted(sections, key=lambda s: s["start"], reverse=True):
        new_chunk = serialize_editable_section(sec)
        buf[sec["start"]:sec["end"]] = new_chunk
    return bytes(buf)


def extract_non_editable_chunks(data: bytes, sections: List[Dict[str, Any]]) -> List[bytes]:
    """Return ordered byte slices outside all texture and material sections."""
    chunks: List[bytes] = []
    pos = 0
    for sec in sorted(sections, key=lambda s: s["start"]):
        chunks.append(data[pos:sec["start"]])
        pos = sec["end"]
    chunks.append(data[pos:])
    return chunks


def verify_brf_post_write(
    written_bytes: bytes,
    expected_mat_count: int,
    expected_tex_count: int,
    expected_mat_sec_count: int,
    expected_tex_sec_count: int,
    baseline_bytes: bytes,
) -> None:
    """
    Full post-write BRF verification:
      1. Trailing 7-byte 'end' sentinel intact.
      2. Re-parse material & texture sections and verify byte-for-byte round-trip.
      3. Material/texture section counts & total entry counts match expected.
      4. All non-modified byte chunks match the backups/task_b_pre/ baseline byte-for-byte.
    Raises ValueError on any mismatch.
    """
    if not written_bytes.endswith(b"\x03\x00\x00\x00end"):
        raise ValueError("EOF 'end' sentinel missing or corrupted")

    re_secs = parse_brf_editable_sections_from_bytes(written_bytes)
    re_mat_secs = [s for s in re_secs if s["kind"] == "material"]
    re_tex_secs = [s for s in re_secs if s["kind"] == "texture"]

    if len(re_mat_secs) != expected_mat_sec_count:
        raise ValueError(
            f"material_section_count_mismatch:actual={len(re_mat_secs)},expected={expected_mat_sec_count}"
        )
    if len(re_tex_secs) != expected_tex_sec_count:
        raise ValueError(
            f"texture_section_count_mismatch:actual={len(re_tex_secs)},expected={expected_tex_sec_count}"
        )

    for idx, sec in enumerate(re_secs):
        reserialized = serialize_editable_section(sec)
        orig_slice = written_bytes[sec["start"]:sec["end"]]
        if reserialized != orig_slice:
            raise ValueError(
                f"post_write_roundtrip_mismatch:sec={idx},kind={sec['kind']},"
                f"orig_len={len(orig_slice)},new_len={len(reserialized)}"
            )

    actual_mat_count = sum(len(s["materials"]) for s in re_mat_secs)
    if actual_mat_count != expected_mat_count:
        raise ValueError(
            f"material_count_mismatch:actual={actual_mat_count},expected={expected_mat_count}"
        )

    actual_tex_count = sum(len(s["textures"]) for s in re_tex_secs)
    if actual_tex_count != expected_tex_count:
        raise ValueError(
            f"texture_count_mismatch:actual={actual_tex_count},expected={expected_tex_count}"
        )

    base_secs = parse_brf_editable_sections_from_bytes(baseline_bytes)
    written_chunks = extract_non_editable_chunks(written_bytes, re_secs)
    base_chunks = extract_non_editable_chunks(baseline_bytes, base_secs)
    if len(written_chunks) != len(base_chunks):
        raise ValueError(
            f"non_editable_chunk_count_mismatch:actual={len(written_chunks)},baseline={len(base_chunks)}"
        )
    for idx, (wc, bc) in enumerate(zip(written_chunks, base_chunks)):
        if wc != bc:
            raise ValueError(
                f"non_editable_bytes_mismatch:chunk={idx},actual_len={len(wc)},baseline_len={len(bc)}"
            )


# ---------------------------------------------------------------------------
# B1: Native OpenGL Shader Validation & Mapping
# ---------------------------------------------------------------------------

def load_native_shader_registry(game_root: Path, mod_root: Path) -> Dict[str, Any]:
    """
    Parse CommonRes/core_shaders.brf and GLShaders/techniques.xml, plus mmz_shaders.brf
    for exclusive-shader verification.
    """
    core_shaders_path = game_root / "CommonRes" / "core_shaders.brf"
    gl_tech_path = game_root / "GLShaders" / "techniques.xml"
    if not core_shaders_path.is_file():
        raise FileNotFoundError(f"Missing core_shaders.brf at {core_shaders_path}")
    if not gl_tech_path.is_file():
        raise FileNotFoundError(f"Missing GLShaders/techniques.xml at {gl_tech_path}")

    gl_techniques, gl_techniques_lower = aa._parse_gl_techniques(gl_tech_path)
    core_parsed = aa.parse_brf_file(core_shaders_path)
    core_by_lower: Dict[str, Dict[str, Any]] = {}
    for s in core_parsed.get("shaders_detail", []):
        core_by_lower[s["name"].lower()] = s

    mmz_only_lower: Set[str] = set()
    mmz_path = mod_root / "Resource" / "mmz_shaders.brf"
    if mmz_path.is_file():
        mmz_parsed = aa.parse_brf_file(mmz_path)
        for s in mmz_parsed.get("shaders_detail", []):
            sl = s["name"].lower()
            if sl not in core_by_lower:
                mmz_only_lower.add(sl)

    return {
        "core_by_lower": core_by_lower,
        "gl_techniques": gl_techniques,
        "gl_techniques_lower": gl_techniques_lower,
        "mmz_only_lower": mmz_only_lower,
    }


def _slot_present(val: str) -> bool:
    return bool(val) and val.lower() not in ("none", "0")


def validate_native_gl_shader(shader_name: str, registry: Dict[str, Any]) -> str:
    """Verify shader_name exists in core_shaders.brf and its technique is supported in GLShaders/techniques.xml."""
    core_by_lower = registry["core_by_lower"]
    gl_tech_lower = registry["gl_techniques_lower"]
    entry = core_by_lower.get(shader_name.lower())
    if not entry:
        raise ValueError(f"Target shader '{shader_name}' not found in CommonRes/core_shaders.brf")
    tech = entry.get("technique", "")
    if not tech or tech.lower() not in gl_tech_lower:
        raise ValueError(
            f"Target shader '{shader_name}' technique '{tech}' not supported in GLShaders/techniques.xml"
        )
    return entry["name"]


def assert_shader_slot_safety(target_shader: str, has_bump: bool, has_spec: bool) -> None:
    tl = target_shader.lower()
    requires_bump = ("bump" in tl and "nobump" not in tl) or ("dot3" in tl)
    requires_specmap = (
        ("specmap" in tl and "nospec" not in tl)
        or ("specular" in tl and "bump" in tl and "nospec" not in tl)
    )
    if requires_bump and not has_bump:
        raise ValueError(f"Slot safety violation: shader '{target_shader}' requires bump but bump is none")
    if requires_specmap and not has_spec:
        raise ValueError(f"Slot safety violation: shader '{target_shader}' requires specular map but specular is none")


def map_non_native_shader(
    mat: Dict[str, Any],
    registry: Dict[str, Any],
) -> Tuple[str, str]:
    """
    Map a non-native / mmz-only material shader to a validated native OpenGL-compatible shader.
    Returns (target_shader, rule_tag).
    """
    orig = mat["shader"]
    sl = orig.lower()
    has_bump = _slot_present(mat["bump"])
    has_spec = _slot_present(mat["specular"])
    has_enviro = _slot_present(mat["enviro"])

    core_by_lower = registry["core_by_lower"]
    gl_tech_lower = registry["gl_techniques_lower"]

    rule_tag = "explicit_rule"

    if sl in SKIN_BUMP_SPEC_SHADERS:
        if has_bump and has_spec:
            cand = "specular_shader_skin_bump_high"
        elif has_bump:
            cand = "standart_shader_skin_bump_nospec_high"
        elif has_spec:
            cand = "specular_shader_skin"
        else:
            cand = "standart_shader_skin_nobump_nospec"
    elif sl in NOSKIN_BUMP_SPEC_SHADERS:
        if has_bump and has_spec:
            cand = "specular_shader_noskin_bump_high"
        elif has_bump:
            cand = "standart_shader_bump_nospec_high"
        elif has_spec:
            cand = "specular_shader"
        else:
            cand = "standart_shader_nobump_nospec"
    elif sl == "envmap_shader_colorspec":
        if has_enviro:
            cand = "envmap_shader"
        elif has_spec:
            cand = "specular_shader"
        else:
            cand = "standart_shader_nobump_nospec"
    elif sl == "specular_shader_colorspec":
        cand = "specular_shader"
    elif sl in PARALLAX_NOSPEC_SHADERS:
        cand = "standart_shader_bump_nospec_high" if has_bump else "standart_shader_nobump_nospec"
    elif sl == "dot3_alpha_parallax":
        dot3_entry = core_by_lower.get("dot3_alpha")
        dot3_ok = bool(
            dot3_entry and dot3_entry.get("technique", "").lower() in gl_tech_lower
        )
        if dot3_ok and has_bump:
            cand = "dot3_alpha"
        elif has_bump:
            cand = "standart_shader_bump_nospec_high"
        else:
            cand = "standart_shader_nobump_nospec"
    elif sl in NOBUMP_NOSPEC_SHADERS:
        cand = "standart_shader_nobump_nospec"
    elif sl in FLORA_MOVE_SHADERS:
        cand = "flora_shader"
    elif sl in FLAG_SHADERS:
        cand = "standart_shader_bump_nospec_high" if has_bump else "standart_shader_nobump_nospec"
    else:
        rule_tag = "generic_fallback"
        if "flora" in sl or "plume" in sl:
            cand = "flora_shader"
        else:
            is_skin = ("skin" in sl) and ("noskin" not in sl)
            if is_skin:
                if has_bump and has_spec:
                    cand = "specular_shader_skin_bump_high"
                elif has_bump:
                    cand = "standart_shader_skin_bump_nospec_high"
                elif has_spec:
                    cand = "specular_shader_skin"
                else:
                    cand = "standart_shader_skin_nobump_nospec"
            else:
                if has_bump and has_spec:
                    cand = "specular_shader_noskin_bump_high"
                elif has_bump:
                    cand = "standart_shader_bump_nospec_high"
                elif has_spec:
                    cand = "specular_shader"
                else:
                    cand = "standart_shader_nobump_nospec"

    canonical = validate_native_gl_shader(cand, registry)
    assert_shader_slot_safety(canonical, has_bump=has_bump, has_spec=has_spec)
    return canonical, rule_tag


def disable_mmz_shaders_in_module_ini(
    mod_root: Path,
    backup_pre_dir: Path,
    apply: bool,
) -> Dict[str, Any]:
    """
    Idempotently comment out `load_mod_resource = mmz_shaders` in module.ini.
    Never deletes Resource/mmz_shaders.brf.
    """
    ini_path = mod_root / "module.ini"
    if not ini_path.is_file():
        return {"status": "missing_module_ini", "path": str(ini_path)}

    raw_text = ini_path.read_text(encoding="utf-8", errors="replace")
    lines = raw_text.splitlines(keepends=True)
    active_pattern = re.compile(r"^\s*load_mod_resource\s*=\s*mmz_shaders\s*(?:#.*)?$", re.IGNORECASE)

    found_active = False
    found_commented = False
    new_lines: List[str] = []

    for line in lines:
        stripped = line.rstrip("\r\n")
        eol = line[len(stripped):]
        if active_pattern.match(stripped):
            found_active = True
            new_lines.append(MMZ_DISABLED_LINE + eol)
        else:
            if re.match(r"^\s*#\s*load_mod_resource\s*=\s*mmz_shaders\b", stripped, re.IGNORECASE):
                found_commented = True
            new_lines.append(line)

    if not found_active:
        return {
            "status": "already_disabled" if found_commented else "not_present",
            "path": str(ini_path),
            "mmz_brf_preserved": (mod_root / "Resource" / "mmz_shaders.brf").is_file(),
        }

    new_text = "".join(new_lines)
    bak_created = False
    if apply:
        backup_pre_dir.mkdir(parents=True, exist_ok=True)
        bak_ini = backup_pre_dir / "module.ini"
        if not bak_ini.exists():
            shutil.copy2(ini_path, bak_ini)
            bak_created = True
        ini_path.write_text(new_text, encoding="utf-8")

    return {
        "status": "disabled" if apply else "would_disable",
        "path": str(ini_path),
        "backup_created": bak_created,
        "replacement_line": MMZ_DISABLED_LINE,
        "mmz_brf_preserved": (mod_root / "Resource" / "mmz_shaders.brf").is_file(),
    }


# ---------------------------------------------------------------------------
# B2: Space-Containing Texture Rename & BRF Sync
# ---------------------------------------------------------------------------

def _split_dds_suffix(name: str) -> Tuple[str, str]:
    if name.lower().endswith(".dds"):
        return name[:-4], name[-4:]
    return name, ""


def discover_b2_rename_targets(
    mod_root: Path,
    brf_sections: Dict[str, List[Dict[str, Any]]],
) -> List[Tuple[str, str]]:
    """
    Build the exact ordered list of (old_stem, new_stem) targets for B2:
    Includes the canonical 22 space-containing British textures plus any other
    space-containing .dds file actually present in Modules/1815/Textures/ and
    referenced by a loaded Mod BRF. Never includes missing-on-disk references.
    """
    textures_dir = mod_root / "Textures"
    actual_dds_by_lower: Dict[str, str] = {}
    if textures_dir.is_dir():
        for entry in textures_dir.iterdir():
            if entry.is_file() and entry.name.lower().endswith(".dds"):
                actual_dds_by_lower[entry.stem.lower()] = entry.stem

    referenced_stems_lower: Set[str] = set()
    for secs in brf_sections.values():
        for sec in secs:
            if sec["kind"] == "texture":
                for t in sec["textures"]:
                    st, _ = _split_dds_suffix(t["name"])
                    if st:
                        referenced_stems_lower.add(st.lower())
            elif sec["kind"] == "material":
                for m in sec["materials"]:
                    for slot in ("diffuseA", "diffuseB", "bump", "enviro", "specular"):
                        v = m[slot]
                        if _slot_present(v):
                            st, _ = _split_dds_suffix(v)
                            referenced_stems_lower.add(st.lower())

    targets_by_lower: Dict[str, Tuple[str, str]] = {}
    for stem in B2_KNOWN_SPACE_TEXTURE_STEMS:
        targets_by_lower[stem.lower()] = (stem, stem.replace(" ", "_"))

    # Also catch any additional space-containing DDS that actually exists on disk and is referenced
    for st_l, actual_stem in sorted(actual_dds_by_lower.items()):
        if " " in actual_stem and st_l in referenced_stems_lower and st_l not in targets_by_lower:
            targets_by_lower[st_l] = (actual_stem, actual_stem.replace(" ", "_"))

    return [targets_by_lower[k] for k in sorted(targets_by_lower.keys())]


# ---------------------------------------------------------------------------
# B3: Material Byte-Level Signature
# ---------------------------------------------------------------------------

def material_byte_signature(m: Dict[str, Any]) -> Tuple[Any, ...]:
    return (
        m["flags"],
        m["shader"],
        m["diffuseA"],
        m["diffuseB"],
        m["bump"],
        m["enviro"],
        m["specular"],
        m["trailing_bytes"],
    )


# ---------------------------------------------------------------------------
# Main Patcher Orchestrator
# ---------------------------------------------------------------------------

def run_patch(mod_root: Path, game_root: Path, apply: bool) -> Dict[str, Any]:
    resource_dir = mod_root / "Resource"
    textures_dir = mod_root / "Textures"
    backup_pre_dir = mod_root / "backups" / "task_b_pre"

    ini_info = aa.parse_module_ini(mod_root / "module.ini")
    load_mod_list = ini_info["load_mod_resource"]
    load_order_map: Dict[str, int] = {
        res_name.lower(): idx for idx, res_name in enumerate(load_mod_list)
    }

    # Exclude mmz_shaders.brf from editable Mod BRFs (it is disabled in B1 and preserved untouched)
    editable_load_mod_lower = {
        x.lower() for x in load_mod_list if x.lower() != "mmz_shaders"
    }

    loaded_brfs: List[Dict[str, Any]] = []
    for entry in sorted(resource_dir.iterdir(), key=lambda p: p.name.lower()):
        if entry.is_file() and entry.name.lower().endswith(".brf") and entry.stem.lower() in editable_load_mod_lower:
            loaded_brfs.append(aa.parse_brf_file(entry))

    # Sort by module.ini load order
    loaded_brfs.sort(key=lambda b: (load_order_map.get(b["stem"].lower(), 999999), b["file"].lower()))

    registry = load_native_shader_registry(game_root, mod_root)

    # Load lossless texture & material sections for all loaded BRFs & run MANDATORY round-trip check
    brf_raw: Dict[str, bytes] = {}
    brf_sections: Dict[str, List[Dict[str, Any]]] = {}
    brf_orig_counts: Dict[str, Tuple[int, int, int, int]] = {}  # (mats, texs, mat_secs, tex_secs)
    roundtrip_failures: List[Dict[str, Any]] = []

    for b in loaded_brfs:
        fname = b["file"]
        bpath = resource_dir / fname
        try:
            raw, secs = load_brf_editable_sections(bpath)
        except Exception as exc:
            roundtrip_failures.append({"file": fname, "error": f"parse_error:{exc}"})
            continue

        mat_secs = [s for s in secs if s["kind"] == "material"]
        tex_secs = [s for s in secs if s["kind"] == "texture"]

        parsed_mat_cnt = sum(len(s["materials"]) for s in mat_secs)
        expected_mat_cnt = len(b.get("materials", []))
        if parsed_mat_cnt != expected_mat_cnt:
            roundtrip_failures.append({
                "file": fname,
                "error": f"material_count_mismatch:lossless={parsed_mat_cnt},audit={expected_mat_cnt}",
            })
            continue

        parsed_tex_cnt = sum(len(s["textures"]) for s in tex_secs)
        expected_tex_cnt = len(b.get("textures_detail", b.get("textures", [])))
        if parsed_tex_cnt != expected_tex_cnt:
            roundtrip_failures.append({
                "file": fname,
                "error": f"texture_count_mismatch:lossless={parsed_tex_cnt},audit={expected_tex_cnt}",
            })
            continue

        # Byte-for-byte round-trip verification BEFORE any mutation
        rt_ok = True
        for idx, sec in enumerate(secs):
            reserialized = serialize_editable_section(sec)
            orig_slice = raw[sec["start"]:sec["end"]]
            if reserialized != orig_slice:
                roundtrip_failures.append({
                    "file": fname,
                    "section_index": idx,
                    "section_kind": sec["kind"],
                    "error": f"roundtrip_mismatch:orig_len={len(orig_slice)},new_len={len(reserialized)}",
                })
                rt_ok = False
        if rt_ok:
            brf_raw[fname] = raw
            brf_sections[fname] = secs
            brf_orig_counts[fname] = (parsed_mat_cnt, parsed_tex_cnt, len(mat_secs), len(tex_secs))

    report: Dict[str, Any] = {
        "mode": "apply" if apply else "dry_run",
        "mod_root": str(mod_root),
        "game_root": str(game_root),
        "roundtrip_failures": roundtrip_failures,
        "brfs_modified": [],
        "b1_shader_mapping": {
            "core_shaders_count": len(registry["core_by_lower"]),
            "gl_techniques_count": len(registry["gl_techniques"]),
            "materials_mapped_count": 0,
            "by_shader_transition": {},
            "fallback_mapped": [],
            "remaining_non_native_count": 0,
            "remaining_mmz_only_count": 0,
            "mmz_shaders_ini": {},
        },
        "b2_space_textures": {
            "rename_map": {},
            "files": [],
            "renamed_count": 0,
            "already_renamed_count": 0,
            "would_rename_count": 0,
            "brf_texture_entries_updated": 0,
            "brf_material_slots_updated": 0,
            "affected_brfs": [],
        },
        "b3_dedup_materials": {
            "unique_material_names_deduped": 0,
            "total_duplicates_removed": 0,
            "removed_by_brf": {},
            "conflicts_preserved": [],
            "dedup_details": [],
        },
    }

    if roundtrip_failures:
        return report

    brf_change_logs: Dict[str, List[str]] = defaultdict(list)

    # -----------------------------------------------------------------------
    # Step 1 (B1): Linux Native OpenGL Shader Mapping
    # -----------------------------------------------------------------------
    core_by_lower = registry["core_by_lower"]
    mmz_only_lower = registry["mmz_only_lower"]
    gl_tech_lower = registry["gl_techniques_lower"]

    shader_transitions: Dict[str, int] = defaultdict(int)
    fallback_mapped: List[Dict[str, Any]] = []
    b1_mapped_total = 0

    for b in loaded_brfs:
        fname = b["file"]
        for sec in brf_sections[fname]:
            if sec["kind"] != "material":
                continue
            for m in sec["materials"]:
                sh = m["shader"]
                if not sh:
                    continue
                sh_l = sh.lower()
                is_native = sh_l in core_by_lower
                is_gl_direct = sh_l in gl_tech_lower
                is_mmz_only = sh_l in mmz_only_lower

                if (not is_native and not is_gl_direct) or is_mmz_only:
                    target_sh, rule_tag = map_non_native_shader(m, registry)
                    m["shader"] = target_sh
                    b1_mapped_total += 1
                    shader_transitions[f"{sh} -> {target_sh}"] += 1
                    brf_change_logs[fname].append(
                        f"B1_SHADER '{m['name']}': {sh} -> {target_sh} ({rule_tag})"
                    )
                    if rule_tag != "explicit_rule":
                        fallback_mapped.append({
                            "brf": fname,
                            "material": m["name"],
                            "from_shader": sh,
                            "to_shader": target_sh,
                            "bump": m["bump"],
                            "specular": m["specular"],
                        })

    # Verify zero remaining non-native or mmz-only shaders across all loaded BRFs
    rem_non_native = 0
    rem_mmz_only = 0
    for b in loaded_brfs:
        fname = b["file"]
        for sec in brf_sections[fname]:
            if sec["kind"] != "material":
                continue
            for m in sec["materials"]:
                sh_l = m["shader"].lower()
                if not sh_l:
                    continue
                if sh_l not in core_by_lower and sh_l not in gl_tech_lower:
                    rem_non_native += 1
                if sh_l in mmz_only_lower:
                    rem_mmz_only += 1

    if rem_non_native > 0 or rem_mmz_only > 0:
        roundtrip_failures.append({
            "phase": "b1_verify",
            "error": f"remaining_non_native={rem_non_native},remaining_mmz_only={rem_mmz_only}",
        })
        return report

    report["b1_shader_mapping"]["materials_mapped_count"] = b1_mapped_total
    report["b1_shader_mapping"]["by_shader_transition"] = dict(sorted(shader_transitions.items()))
    report["b1_shader_mapping"]["fallback_mapped"] = fallback_mapped
    report["b1_shader_mapping"]["remaining_non_native_count"] = rem_non_native
    report["b1_shader_mapping"]["remaining_mmz_only_count"] = rem_mmz_only

    # -----------------------------------------------------------------------
    # Step 2 (B2): 22 Space-Containing DDS Renames + BRF Sync
    # -----------------------------------------------------------------------
    rename_targets = discover_b2_rename_targets(mod_root, brf_sections)
    rename_stem_map_lower: Dict[str, Tuple[str, str]] = {}
    b2_file_records: List[Dict[str, Any]] = []
    b2_rename_map: Dict[str, str] = {}

    # Pre-check for any dual-existence collision BEFORE renaming anything
    for old_stem, new_stem in rename_targets:
        old_path = textures_dir / f"{old_stem}.dds"
        new_path = textures_dir / f"{new_stem}.dds"
        if old_path.exists() and new_path.exists():
            roundtrip_failures.append({
                "phase": "b2_rename_collision",
                "error": f"Both '{old_path.name}' and '{new_path.name}' exist in Textures/; aborting to prevent overwrite",
            })
            return report

    renamed_cnt = 0
    already_renamed_cnt = 0
    would_rename_cnt = 0

    for old_stem, new_stem in rename_targets:
        old_fn = f"{old_stem}.dds"
        new_fn = f"{new_stem}.dds"
        old_path = textures_dir / old_fn
        new_path = textures_dir / new_fn

        if old_path.exists() and not new_path.exists():
            if apply:
                os.rename(old_path, new_path)
                status = "renamed"
                renamed_cnt += 1
            else:
                status = "would_rename"
                would_rename_cnt += 1
            rename_stem_map_lower[old_stem.lower()] = (old_stem, new_stem)
            b2_rename_map[old_fn] = new_fn
        elif not old_path.exists() and new_path.exists():
            status = "already_renamed"
            already_renamed_cnt += 1
            rename_stem_map_lower[old_stem.lower()] = (old_stem, new_stem)
            b2_rename_map[old_fn] = new_fn
        else:
            status = "missing_both"

        b2_file_records.append({
            "old_file": old_fn,
            "new_file": new_fn,
            "old_stem": old_stem,
            "new_stem": new_stem,
            "status": status,
        })

    tex_entries_updated = 0
    mat_slots_updated = 0
    b2_affected_brfs: Set[str] = set()

    for b in loaded_brfs:
        fname = b["file"]
        for sec in brf_sections[fname]:
            if sec["kind"] == "texture":
                for t in sec["textures"]:
                    st, ext = _split_dds_suffix(t["name"])
                    hit = rename_stem_map_lower.get(st.lower())
                    if hit:
                        new_name = hit[1] + ext
                        if t["name"] != new_name:
                            old_name = t["name"]
                            t["name"] = new_name
                            tex_entries_updated += 1
                            b2_affected_brfs.add(fname)
                            brf_change_logs[fname].append(
                                f"B2_TEX_REG: '{old_name}' -> '{new_name}'"
                            )
            elif sec["kind"] == "material":
                for m in sec["materials"]:
                    for slot in ("diffuseA", "diffuseB", "bump", "enviro", "specular"):
                        val = m[slot]
                        if not _slot_present(val):
                            continue
                        st, ext = _split_dds_suffix(val)
                        hit = rename_stem_map_lower.get(st.lower())
                        if hit:
                            new_val = hit[1] + ext
                            if val != new_val:
                                m[slot] = new_val
                                mat_slots_updated += 1
                                b2_affected_brfs.add(fname)
                                brf_change_logs[fname].append(
                                    f"B2_MAT_SLOT '{m['name']}'.{slot}: '{val}' -> '{new_val}'"
                                )

    report["b2_space_textures"] = {
        "rename_map": b2_rename_map,
        "files": b2_file_records,
        "renamed_count": renamed_cnt,
        "already_renamed_count": already_renamed_cnt,
        "would_rename_count": would_rename_cnt,
        "brf_texture_entries_updated": tex_entries_updated,
        "brf_material_slots_updated": mat_slots_updated,
        "affected_brfs": sorted(b2_affected_brfs),
    }

    # -----------------------------------------------------------------------
    # Step 3 (B3): Deduplicate 100% Byte-Identical Cross-BRF / Intra-BRF Materials
    # -----------------------------------------------------------------------
    # Occurrences in strict module.ini load order, then section order, then intra-section order
    # Tuple: (fname, sec_idx, mat_idx, mat_dict)
    mat_occs_by_lower: Dict[str, List[Tuple[str, int, int, Dict[str, Any]]]] = defaultdict(list)
    for b in loaded_brfs:
        fname = b["file"]
        for sec_idx, sec in enumerate(brf_sections[fname]):
            if sec["kind"] != "material":
                continue
            for mat_idx, m in enumerate(sec["materials"]):
                mat_occs_by_lower[m["name"].lower()].append((fname, sec_idx, mat_idx, m))

    to_delete_indices: Dict[Tuple[str, int], Set[int]] = defaultdict(set)
    removed_by_brf: Dict[str, int] = defaultdict(int)
    conflicts_preserved: List[Dict[str, Any]] = []
    dedup_details: List[Dict[str, Any]] = []

    for mat_l in sorted(mat_occs_by_lower.keys()):
        occs = mat_occs_by_lower[mat_l]
        if len(occs) <= 1:
            continue
        sigs = {material_byte_signature(m) for _, _, _, m in occs}
        if len(sigs) > 1:
            # Conflict material: NEVER touch or delete any copy (e.g. planks, white)
            conflicts_preserved.append({
                "material": occs[0][3]["name"],
                "occurrence_count": len(occs),
                "distinct_signatures": len(sigs),
                "brfs": [o[0] for o in occs],
            })
            continue

        # 100% byte-identical across all occurrences: keep earliest (occs[0]), delete rest
        keep_fname, _, _, keep_mat = occs[0]
        del_brfs: List[str] = []
        for fname, sec_idx, mat_idx, m in occs[1:]:
            to_delete_indices[(fname, sec_idx)].add(mat_idx)
            removed_by_brf[fname] += 1
            del_brfs.append(fname)
            brf_change_logs[fname].append(
                f"B3_DEDUP_DELETE '{m['name']}' (identical to earliest in {keep_fname})"
            )
        dedup_details.append({
            "material": keep_mat["name"],
            "kept_in": keep_fname,
            "removed_from": del_brfs,
            "removed_count": len(del_brfs),
        })

    # Apply deletions in place
    for (fname, sec_idx), idx_set in to_delete_indices.items():
        sec = brf_sections[fname][sec_idx]
        sec["materials"] = [
            m for i, m in enumerate(sec["materials"]) if i not in idx_set
        ]

    report["b3_dedup_materials"] = {
        "unique_material_names_deduped": len(dedup_details),
        "total_duplicates_removed": sum(removed_by_brf.values()),
        "removed_by_brf": dict(sorted(removed_by_brf.items())),
        "conflicts_preserved": conflicts_preserved,
        "dedup_details": dedup_details,
    }

    # -----------------------------------------------------------------------
    # Step 4: Write Modified BRFs (Idempotent Backup + Strict Post-Write Verification)
    # -----------------------------------------------------------------------
    for b in loaded_brfs:
        fname = b["file"]
        raw = brf_raw[fname]
        secs = brf_sections[fname]
        new_raw = rebuild_brf_bytes(raw, secs)

        before_mat, before_tex, orig_mat_secs, orig_tex_secs = brf_orig_counts[fname]
        after_mat = sum(len(s["materials"]) for s in secs if s["kind"] == "material")
        after_tex = sum(len(s["textures"]) for s in secs if s["kind"] == "texture")

        if new_raw == raw:
            continue

        bpath = resource_dir / fname
        bak_path = backup_pre_dir / fname
        backed_up = False
        if apply:
            backup_pre_dir.mkdir(parents=True, exist_ok=True)
            if not bak_path.exists():
                shutil.copy2(bpath, bak_path)
                backed_up = True
            bpath.write_bytes(new_raw)
            written_bytes = bpath.read_bytes()
            baseline_bytes = bak_path.read_bytes()
        else:
            written_bytes = new_raw
            baseline_bytes = bak_path.read_bytes() if bak_path.is_file() else raw

        try:
            verify_brf_post_write(
                written_bytes=written_bytes,
                expected_mat_count=after_mat,
                expected_tex_count=after_tex,
                expected_mat_sec_count=orig_mat_secs,
                expected_tex_sec_count=orig_tex_secs,
                baseline_bytes=baseline_bytes,
            )
        except Exception as exc:
            restored = False
            if apply and bak_path.is_file():
                shutil.copy2(bak_path, bpath)
                restored = True
            roundtrip_failures.append({
                "file": fname,
                "phase": "post_write_verify",
                "error": f"post_write_verify_failed:{exc}",
                "restored_from_backup": restored,
            })
            continue

        report["brfs_modified"].append({
            "file": fname,
            "materials_before": before_mat,
            "materials_after": after_mat,
            "textures_before": before_tex,
            "textures_after": after_tex,
            "bytes_before": len(raw),
            "bytes_after": len(new_raw),
            "backup_created": backed_up,
            "post_write_verified": True,
            "changes_count": len(brf_change_logs[fname]),
            "changes": brf_change_logs[fname],
        })

    if roundtrip_failures:
        return report

    # -----------------------------------------------------------------------
    # Step 5: Disable mmz_shaders in module.ini (only after BRF writes succeed)
    # -----------------------------------------------------------------------
    report["b1_shader_mapping"]["mmz_shaders_ini"] = disable_mmz_shaders_in_module_ini(
        mod_root=mod_root,
        backup_pre_dir=backup_pre_dir,
        apply=apply,
    )

    # -----------------------------------------------------------------------
    # Step 6: Final State Comparison Against Baseline Backups
    # -----------------------------------------------------------------------
    final_state_brfs: List[Dict[str, Any]] = []
    if backup_pre_dir.is_dir():
        for bak_file in sorted(backup_pre_dir.iterdir(), key=lambda p: p.name.lower()):
            if not (bak_file.is_file() and bak_file.name.lower().endswith(".brf")):
                continue
            fname = bak_file.name
            cur_file = resource_dir / fname
            base_raw, base_secs = load_brf_editable_sections(bak_file)
            base_mats = sum(len(s["materials"]) for s in base_secs if s["kind"] == "material")
            base_texs = sum(len(s["textures"]) for s in base_secs if s["kind"] == "texture")
            if cur_file.is_file():
                cur_raw, cur_secs = load_brf_editable_sections(cur_file)
                cur_mats: Optional[int] = sum(len(s["materials"]) for s in cur_secs if s["kind"] == "material")
                cur_texs: Optional[int] = sum(len(s["textures"]) for s in cur_secs if s["kind"] == "texture")
                cur_bytes: Optional[int] = len(cur_raw)
            else:
                cur_mats = None
                cur_texs = None
                cur_bytes = None
            final_state_brfs.append({
                "file": fname,
                "baseline_materials": base_mats,
                "current_materials": cur_mats,
                "materials_delta": (cur_mats - base_mats) if cur_mats is not None else None,
                "baseline_textures": base_texs,
                "current_textures": cur_texs,
                "baseline_bytes": len(base_raw),
                "current_bytes": cur_bytes,
            })

    report["final_state"] = {
        "backup_dir": str(backup_pre_dir),
        "brf_count": len(final_state_brfs),
        "brfs": final_state_brfs,
        "mmz_shaders_ini_status": report["b1_shader_mapping"]["mmz_shaders_ini"].get("status"),
        "b2_rename_map": b2_rename_map,
    }

    return report


def _build_history_entry(rep: Dict[str, Any], timestamp: str) -> Dict[str, Any]:
    b1 = rep.get("b1_shader_mapping", {})
    b2 = rep.get("b2_space_textures", {})
    b3 = rep.get("b3_dedup_materials", {})
    return {
        "timestamp": timestamp,
        "mode": rep.get("mode", "apply"),
        "roundtrip_failures_count": len(rep.get("roundtrip_failures", [])),
        "brfs_modified": [
            {
                "file": item["file"],
                "materials_before": item["materials_before"],
                "materials_after": item["materials_after"],
                "textures_before": item["textures_before"],
                "textures_after": item["textures_after"],
                "changes_count": item.get("changes_count", len(item.get("changes", []))),
            }
            for item in rep.get("brfs_modified", [])
        ],
        "b1_materials_mapped_count": b1.get("materials_mapped_count", 0),
        "b1_by_shader_transition": b1.get("by_shader_transition", {}),
        "b1_mmz_shaders_ini_status": b1.get("mmz_shaders_ini", {}).get("status"),
        "b2_renamed_count": b2.get("renamed_count", 0),
        "b2_already_renamed_count": b2.get("already_renamed_count", 0),
        "b2_brf_texture_entries_updated": b2.get("brf_texture_entries_updated", 0),
        "b2_brf_material_slots_updated": b2.get("brf_material_slots_updated", 0),
        "b2_affected_brfs": b2.get("affected_brfs", []),
        "b3_unique_material_names_deduped": b3.get("unique_material_names_deduped", 0),
        "b3_total_duplicates_removed": b3.get("total_duplicates_removed", 0),
        "b3_removed_by_brf": b3.get("removed_by_brf", {}),
        "b3_conflicts_preserved": [c["material"] for c in b3.get("conflicts_preserved", [])],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Task B structured BRF patcher (B1 shaders, B2 space textures, B3 dedup).")
    mode_grp = parser.add_mutually_exclusive_group(required=True)
    mode_grp.add_argument("--dry-run", action="store_true", help="Compute changes without writing files")
    mode_grp.add_argument("--apply", action="store_true", help="Apply changes with backups")
    parser.add_argument("--root", default=".", help="Mod root directory (default: current directory)")
    parser.add_argument("--game-root", default=None, help="Warband game root (default: mod_root/../..)")
    parser.add_argument("--report", default="tools/task_b_report.json", help="Output JSON report path")
    args = parser.parse_args()

    mod_root = Path(args.root).resolve()
    game_root = Path(args.game_root).resolve() if args.game_root else mod_root.parent.parent

    report = run_patch(mod_root, game_root, apply=args.apply)
    rep_path = Path(args.report)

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

    b1 = report["b1_shader_mapping"]
    b2 = report["b2_space_textures"]
    b3 = report["b3_dedup_materials"]
    print(
        f"[Task B {'APPLY' if args.apply else 'DRY-RUN'}] "
        f"roundtrip_failures={len(report['roundtrip_failures'])} | "
        f"brfs_modified={len(report['brfs_modified'])} | "
        f"b1_mapped={b1['materials_mapped_count']} (mmz_ini={b1['mmz_shaders_ini'].get('status')}) | "
        f"b2_renamed={b2['renamed_count']} (already={b2['already_renamed_count']}, "
        f"tex_reg={b2['brf_texture_entries_updated']}, mat_slots={b2['brf_material_slots_updated']}) | "
        f"b3_dedup={b3['unique_material_names_deduped']} names / {b3['total_duplicates_removed']} copies "
        f"(conflicts_preserved={len(b3['conflicts_preserved'])})"
    )
    if report["roundtrip_failures"]:
        print("ROUNDTRIP FAILURES:", report["roundtrip_failures"], file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
