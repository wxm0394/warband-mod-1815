#!/usr/bin/env python3
"""
Task C patcher for Europe 1815 (Mount & Blade: Warband).
Standard library only. Idempotent, structured material-section-only BRF patcher
with mandatory byte-for-byte round-trip verification and pre-patch backups.

Usage:
    cd Modules/1815
    python3 tools/patch_task_c.py --dry-run --report tools/task_c_report.json
    python3 tools/patch_task_c.py --apply   --report tools/task_c_report.json
"""

import argparse
import json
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
# Constants & Policy Tables
# ---------------------------------------------------------------------------

MM_BRFS = (
    "mmaustrianhats.brf",
    "mmaustrianuniforms.brf",
    "mmbrituniforms.brf",
    "mmvegyes.brf",
)

UNLOADED_SIX_BRFS = (
    "core_materials.brf",
    "core_pictures.brf",
    "core_textures.brf",
    "core_ui_meshes.brf",
    "env_materials.brf",
    "flora_materials.brf",
)

# C2 Policy:
# (a) Restore high-quality earlier definitions by deleting lower-quality later overrides
#     Format: material_name_lower -> (keep_brf, [delete_from_brfs...])
C2_RESTORE_EARLIER: Dict[str, Tuple[str, List[str]]] = {
    "1794_objects_a": ("props_legacy3.brf", ["props_legacy8.brf"]),
    "linencloth": ("props_legacy3.brf", ["props_legacy8.brf"]),
    "marble_3": ("props_legacy1.brf", ["props_legacy8.brf"]),
    "new_floor1": ("props_legacy2.brf", ["props_legacy8.brf"]),
    "pavementt": ("props_legacy2.brf", ["props_legacy8.brf"]),
    "planks_c": ("props_legacy3.brf", ["props_legacy8.brf"]),
    "planks_cc": ("props_legacy3.brf", ["props_legacy8.brf"]),
    "rus_building_detals_a": ("props_legacy3.brf", ["props_legacy8.brf"]),
    "rus_interier_detals_a": ("props_legacy3.brf", ["props_legacy8.brf"]),
    "rus_planks": ("props_legacy3.brf", ["props_legacy8.brf"]),
    "sillon": ("props_legacy1.brf", ["props_legacy8.brf"]),
    "sillon6": ("props_legacy1.brf", ["props_legacy8.brf"]),
    "sillon8": ("props_legacy1.brf", ["props_legacy8.brf"]),
    "t_cathedral01": ("props_legacy2.brf", ["props_legacy8.brf"]),
    "us_wagon_01": ("props_legacy2.brf", ["props_legacy8.brf"]),
    "cannon_a": ("artillery.brf", ["props_legacy1.brf"]),
    "cavspikes": ("misc_a.brf", ["props_legacy1.brf"]),
    "cannonball": ("artillery.brf", list(MM_BRFS)),
}

# (b) Keep later clean definitions by deleting conflicting earlier definitions
#     Format: material_name_lower -> (keep_brf, [delete_from_brfs...])
C2_KEEP_LATER: Dict[str, Tuple[str, List[str]]] = {
    "wellington_boots": ("mmvegyes.brf", ["misc_a.brf"]),
    "gloves": ("mmvegyes.brf", ["misc_a.brf"]),
    "invisible": ("mmvegyes.brf", ["misc_a.brf"]),
    "calrad_columns": ("props_legacy3.brf", ["props_legacy2.brf"]),
    "wood_new": ("props_legacy1.brf", list(MM_BRFS)),
    "wood_new2": ("props_legacy1.brf", list(MM_BRFS)),
    "wood_new3": ("props_legacy1.brf", list(MM_BRFS)),
    "roof2": ("props_legacy3.brf", list(MM_BRFS)),
    "cannon": ("props_legacy1.brf", list(MM_BRFS)),
    "mm_bark2": ("props_legacy2.brf", list(MM_BRFS)),
    "mm_bark6": ("props_legacy2.brf", list(MM_BRFS)),
    "mmdetails": ("props_legacy3.brf", list(MM_BRFS)),
    "oim_leafs": ("props_legacy2.brf", list(MM_BRFS)),
    "details_windows": ("props_legacy8.brf", list(MM_BRFS)),
}

# (c) Unify shader across all 4 mm* BRFs
C2_UNIFY_SHADER_IN_MM: Dict[str, str] = {
    "british light officer": "specular_shader_skin_bump_high",
    "prussian_pioneer": "specular_shader_skin_bump_high",
}

# (d) Deferred conflicts (different purposes across BRFs; keep untouched and document)
C2_DEFERRED_REASONS: Dict[str, str] = {
    "planks": "Defined in castle_nobump_override.brf (load_order=0, flags=134217728) vs props_legacy3.brf (load_order=42, flags=0); both are nobump_nospec, defer until verifying castle override flag intent.",
    "white": "Used as tex_mul_color_alpha in mm* (UI/alpha) vs standart_shader_nobump_nospec in props_legacy1.brf (3D prop); distinct purposes, needs material rename rather than deletion.",
}

# C1 Explicit fallback mapping for in-game-used materials with missing diffuseA.
# Each entry provides candidate tuples: (diffuseA, optional_bump, optional_specular)
# Script strictly verifies every candidate exists in Mod/game Textures AND is registered
# in a loaded BRF texture section (or CommonRes textures) before applying.
C1_FALLBACK_CANDIDATES: Dict[str, List[Tuple[str, Optional[str], Optional[str]]]] = {
    "british artillery": [
        ("British Infantry", "British Infantry_n", None),
        ("British Guard", "British Guard_n", None),
    ],
    "british artillery officer": [
        ("British Guard Officer", "British Guard Officer_n", "British Guard Officer_s"),
        ("British KGL Officer", "British KGL Officer_n", "British KGL Officer_s"),
    ],
    "british artillery train": [
        ("British Infantry", "British Infantry_n", None),
    ],
    "british artillery train_nocol": [
        ("British Infantry", "British Infantry_n", None),
    ],
    "british highland officer": [
        ("British Highlander", "gb_highlander_ranker_n", "gb_highlander_ranker_s"),
        ("British KGL Officer", "British KGL Officer_n", "British KGL Officer_s"),
    ],
    "british officer_envmap": [
        ("British KGL Officer", "British KGL Officer_n", "British KGL Officer_s"),
        ("British Guard Officer", "British Guard Officer_n", "British Guard Officer_s"),
    ],
    "british light bugler": [
        ("British Light", "British Light_n", None),
    ],
    "british light officer": [
        ("British KGL Officer", "British KGL Officer_n", "British KGL Officer_s"),
        ("British Guard Officer", "British Guard Officer_n", "British Guard Officer_s"),
    ],
    "british officer": [
        ("British KGL Officer", "British KGL Officer_n", "British KGL Officer_s"),
        ("British Guard Officer", "British Guard Officer_n", "British Guard Officer_s"),
    ],
    "gb_highlander_drummer": [
        ("British Highlander", "gb_highlander_ranker_n", "gb_highlander_ranker_s"),
    ],
    "gb_95th_bugler": [
        ("gb_95th_ranker", "gb_95th_ranker_n", "gb_95th_ranker_s"),
    ],
    "gb_95th_pants_rolled": [
        ("gb_95th_pants_grey", "gb_95th_pants_n", "gb_95th_pants_s"),
        ("gb_95th_pants_green", "gb_95th_pants_n", "gb_95th_pants_s"),
    ],
    "gb_blues_officer": [
        ("gb_blues_ranker", "gb_blues_ranker_n", "gb_blues_ranker_s"),
    ],
    "gb_highlander_officer_equip": [
        ("gb_highlander_ranker_equip", "gb_highlander_ranker_equip_n", "gb_highlander_ranker_equip_s"),
    ],
    "gb_highlander_officer_feet": [
        ("gb_highlander_ranker_feet", "gb_highlander_ranker_feet_n", "gb_highlander_ranker_feet_s"),
    ],
    "gb_highlander_ranker_feet_white": [
        ("gb_highlander_ranker_feet", "gb_highlander_ranker_feet_n", "gb_highlander_ranker_feet_s"),
    ],
    "gb_iniskilling_officer": [
        ("gb_iniskilling_ranker", "gb_iniskilling_ranker_n", "gb_iniskilling_ranker_s"),
    ],
    "kgl_hussar_officer_pants": [
        ("kgl_hussar_pants", None, None),
    ],
    "rocket_artillery": [
        ("British Infantry", "British Infantry_n", None),
        ("British Guard", "British Guard_n", None),
    ],
    "austrian_artillery_officer": [
        ("austrian_jaeger_officer", None, None),
        ("austrian_14_officer", "austrian_14_officer_n", "austrian_14_officer_s"),
    ],
    "austrian_artillery_ranker": [
        ("austrian_jaeger", None, None),
        ("austrian_14", "austrian_14_n", "austrian_14_s"),
    ],
    "austrian_artillery_train": [
        ("austrian_jaeger", None, None),
        ("austrian_14", "austrian_14_n", "austrian_14_s"),
    ],
    "schwarzenberg_pants": [
        ("austrian_jaeger_pants", None, None),
        ("austrian_14_pants", "austrian_14_pants_n", "austrian_14_pants_s"),
        ("austrian_hungarian_pants", None, None),
    ],
    "legacy_map_town2_scene": [
        ("stone_wall_4", None, None),
        ("planks", None, None),
    ],
    "bricks1": [
        ("stone_wall_4", None, None),
        ("planks", None, None),
    ],
    "fort_stones": [
        ("stone_wall_4", None, None),
        ("planks", None, None),
    ],
    "material_12": [
        ("planks", None, None),
        ("stone_wall_4", None, None),
    ],
    "material_14": [
        ("planks", None, None),
        ("stone_wall_4", None, None),
    ],
}


# ---------------------------------------------------------------------------
# Exact Material Section Parser / Serializer (with raw 16-byte float preservation)
# ---------------------------------------------------------------------------

VALID_NEXT_TAGS = aa.SECTION_TAGS | {b"end"}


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


def parse_materials_lossless(data: bytes, offset: int, is_warband: bool) -> Tuple[List[Dict[str, Any]], int, bool]:
    """
    Parse a BRF material section preserving exact raw trailing 16 bytes
    for guaranteed byte-for-byte round-trip serialization.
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


def parse_brf_material_sections_from_bytes(data: bytes) -> List[Dict[str, Any]]:
    """
    Locate and parse all 'material' sections from raw BRF bytes without touching any other section.
    Each section dict has: start, end, has_specular, materials.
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
                _items, new_pos = aa._parse_textures_exact(data, data_start)
                min_offset = new_pos
                continue
            except Exception:
                pass
        elif sec_name == "shader":
            try:
                _items, new_pos = aa._parse_shaders_exact(data, data_start)
                min_offset = new_pos
                continue
            except Exception:
                pass
        elif sec_name == "material":
            try:
                mats, end_pos, has_spec = parse_materials_lossless(data, data_start, is_warband)
                sections.append({
                    "start": data_start,
                    "end": end_pos,
                    "has_specular": has_spec,
                    "materials": mats,
                })
                min_offset = end_pos
            except Exception:
                # False-positive 'material' byte sequence inside mesh/body binary blob; skip
                pass
            continue
        else:
            min_offset = sec_end
    return sections


def load_brf_material_sections(brf_path: Path) -> Tuple[bytes, List[Dict[str, Any]]]:
    """
    Read a BRF file and parse all 'material' sections without touching any other section.
    Returns (raw_bytes, list_of_section_dicts).
    """
    data = brf_path.read_bytes()
    return data, parse_brf_material_sections_from_bytes(data)


def extract_non_material_chunks(data: bytes, sections: List[Dict[str, Any]]) -> List[bytes]:
    """Return ordered byte slices outside all material sections (before, between, after)."""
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
    expected_sec_count: int,
    baseline_bytes: bytes,
) -> None:
    """
    Full post-write BRF verification:
      1. Trailing 'end' marker intact.
      2. Re-parse via parse_materials_lossless and round-trip serialize every material section.
      3. Material section count & total material count match expected.
      4. All non-material byte chunks match the backup baseline byte-for-byte.
    Raises ValueError on any mismatch.
    """
    if not written_bytes.endswith(b"\x03\x00\x00\x00end"):
        raise ValueError("EOF 'end' sentinel missing or corrupted")

    re_secs = parse_brf_material_sections_from_bytes(written_bytes)
    if len(re_secs) != expected_sec_count:
        raise ValueError(
            f"section_count_mismatch:actual={len(re_secs)},expected={expected_sec_count}"
        )

    for idx, sec in enumerate(re_secs):
        reserialized = serialize_materials_lossless(sec["materials"], sec["has_specular"])
        orig_slice = written_bytes[sec["start"]:sec["end"]]
        if reserialized != orig_slice:
            raise ValueError(
                f"post_write_roundtrip_mismatch:sec={idx},orig_len={len(orig_slice)},new_len={len(reserialized)}"
            )

    actual_mat_count = sum(len(s["materials"]) for s in re_secs)
    if actual_mat_count != expected_mat_count:
        raise ValueError(
            f"material_count_mismatch:actual={actual_mat_count},expected={expected_mat_count}"
        )

    base_secs = parse_brf_material_sections_from_bytes(baseline_bytes)
    written_chunks = extract_non_material_chunks(written_bytes, re_secs)
    base_chunks = extract_non_material_chunks(baseline_bytes, base_secs)
    if len(written_chunks) != len(base_chunks):
        raise ValueError(
            f"non_material_chunk_count_mismatch:actual={len(written_chunks)},baseline={len(base_chunks)}"
        )
    for idx, (wc, bc) in enumerate(zip(written_chunks, base_chunks)):
        if wc != bc:
            raise ValueError(
                f"non_material_bytes_mismatch:chunk={idx},actual_len={len(wc)},baseline_len={len(bc)}"
            )


def rebuild_brf_bytes(raw: bytes, sections: List[Dict[str, Any]]) -> bytes:
    """Splice modified material sections back into raw BRF bytes without altering other bytes."""
    buf = bytearray(raw)
    for sec in sorted(sections, key=lambda s: s["start"], reverse=True):
        new_chunk = serialize_materials_lossless(sec["materials"], sec["has_specular"])
        buf[sec["start"]:sec["end"]] = new_chunk
    return bytes(buf)


# ---------------------------------------------------------------------------
# Shader Downgrade Helper (Guarantees no bump shader with bump="none")
# ---------------------------------------------------------------------------

def downgrade_shader_for_slots(shader: str, has_bump: bool, has_spec: bool) -> str:
    sl = shader.lower()
    is_skin = "skin" in sl and "noskin" not in sl
    uses_bump = ("bump" in sl and "nobump" not in sl) or ("dot3" in sl)
    uses_spec = (
        ("specular" in sl and "nospec" not in sl)
        or ("specmap" in sl and "nospec" not in sl)
        or sl in ("iron_shader", "iron_shader_skin")
    )

    if (uses_bump and not has_bump) or (uses_spec and not has_spec):
        if is_skin:
            if has_bump and has_spec:
                return "specular_shader_skin_bump_high"
            if has_bump and not has_spec:
                return "standart_shader_skin_bump_nospec_high"
            if not has_bump and has_spec:
                return "specular_shader_skin"
            return "standart_shader_skin_nobump_nospec"
        else:
            if has_bump and has_spec:
                return "specular_shader_noskin_bump_high"
            if has_bump and not has_spec:
                return "standart_shader_bump_nospec_high"
            if not has_bump and has_spec:
                return "specular_shader"
            return "standart_shader_nobump_nospec"
    return shader


# ---------------------------------------------------------------------------
# Texture Existence & Registration Indexing
# ---------------------------------------------------------------------------

def build_texture_indexes(mod_root: Path, game_root: Path, loaded_brfs: List[Dict[str, Any]], load_native_list: List[str]) -> Tuple[Set[str], Set[str]]:
    """
    Returns:
      dds_stems_lower: lowercase stems (without .dds) existing in Mod/Textures, game/Textures, game/TexturesHD
      registered_tex_stems_lower: lowercase stems registered in loaded Mod BRF texture sections or CommonRes textures BRFs
    """
    dds_stems_lower: Set[str] = set()
    for d in (mod_root / "Textures", game_root / "Textures", game_root / "TexturesHD"):
        if not d.is_dir():
            continue
        for entry in d.iterdir():
            if entry.is_file() and entry.name.lower().endswith(".dds"):
                dds_stems_lower.add(entry.stem.lower())

    registered_tex_stems_lower: Set[str] = set()
    for b in loaded_brfs:
        for t in b.get("textures", []):
            registered_tex_stems_lower.add(Path(t).stem.lower())

    # Also collect registered textures from CommonRes/textures.brf, textures_face_gen.brf, core_textures.brf
    commonres = game_root / "CommonRes"
    native_tex_brfs = {"textures", "textures_face_gen", "core_textures"}
    for rname in load_native_list:
        if "tex" in rname.lower():
            native_tex_brfs.add(rname.lower())
    if commonres.is_dir():
        for entry in commonres.iterdir():
            if entry.is_file() and entry.name.lower().endswith(".brf") and entry.stem.lower() in native_tex_brfs:
                try:
                    data = entry.read_bytes()
                    needle = b"\x07\x00\x00\x00texture"
                    idx = data.find(needle)
                    while idx != -1:
                        try:
                            titems, new_pos = aa._parse_textures_exact(data, idx + len(needle))
                            for ti in titems:
                                registered_tex_stems_lower.add(Path(ti["name"]).stem.lower())
                            idx = data.find(needle, new_pos)
                            continue
                        except Exception:
                            pass
                        idx = data.find(needle, idx + 1)
                except OSError:
                    pass

    return dds_stems_lower, registered_tex_stems_lower


def tex_exists(tval: str, dds_stems_lower: Set[str]) -> bool:
    if not tval or tval.lower() in ("none", "0"):
        return True
    return Path(tval).stem.lower() in dds_stems_lower


def tex_registered(tval: str, reg_stems_lower: Set[str]) -> bool:
    if not tval or tval.lower() in ("none", "0"):
        return True
    return Path(tval).stem.lower() in reg_stems_lower


def sanitize_material_slots(
    mat: Dict[str, Any],
    dds_stems_lower: Set[str],
    allow_shader_downgrade: bool = True,
) -> List[str]:
    """Ensure bump/specular slots don't point to missing textures; downgrade shader if cleared."""
    notes: List[str] = []
    if mat["bump"].lower() not in ("none", "0", "") and not tex_exists(mat["bump"], dds_stems_lower):
        notes.append(f"cleared_missing_bump:{mat['bump']}")
        mat["bump"] = "none"
    if mat["specular"].lower() not in ("none", "0", "") and not tex_exists(mat["specular"], dds_stems_lower):
        notes.append(f"cleared_missing_spec:{mat['specular']}")
        mat["specular"] = "none"

    if allow_shader_downgrade:
        has_bump = mat["bump"].lower() not in ("none", "0", "")
        has_spec = mat["specular"].lower() not in ("none", "0", "")
        new_shader = downgrade_shader_for_slots(mat["shader"], has_bump=has_bump, has_spec=has_spec)
        if new_shader != mat["shader"]:
            notes.append(f"shader:{mat['shader']}->{new_shader}")
            mat["shader"] = new_shader
    return notes


# ---------------------------------------------------------------------------
# In-Game Mesh -> Material Reverse Lookup
# ---------------------------------------------------------------------------

def collect_in_game_used_materials(
    mod_root: Path,
    loaded_brfs: List[Dict[str, Any]],
) -> Tuple[Set[str], Dict[str, List[str]]]:
    """
    Cross-reference txt/sco referenced meshes with loaded BRF mesh->material pairs.
    Returns (in_game_material_names_lower, mat_lower -> sample mesh/source strings).
    """
    resource_dir = mod_root / "Resource"
    scene_obj_dir = mod_root / "SceneObj"

    all_known_meshes_lower: Set[str] = set()
    # Extract exact (mesh_name, material_name) pairs from loaded BRFs
    mat_to_meshes: Dict[str, Set[str]] = defaultdict(set)
    for b in loaded_brfs:
        brf_path = resource_dir / b["file"]
        data = brf_path.read_bytes()
        markers = aa._find_section_markers(data)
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
            if sec_name == "mesh":
                m_names, m_mats = aa._extract_names_from_mesh_section(data, data_start, sec_end)
                for mn, mt in zip(m_names, m_mats):
                    all_known_meshes_lower.add(mn.lower())
                    all_known_meshes_lower.add(aa.mesh_base_name(mn).lower())
                    mat_to_meshes[mt.lower()].add(mn)
                min_offset = sec_end
            else:
                min_offset = sec_end

    merged_refs: Dict[str, Set[str]] = defaultdict(set)
    item_refs = aa.collect_item_kinds_meshes(mod_root / "item_kinds1.txt")
    prop_refs, prop_to_mesh = aa.collect_scene_props_meshes(mod_root / "scene_props.txt")
    icon_refs = aa.collect_map_icons_meshes(mod_root / "map_icons.txt")
    mesh_txt_refs = aa.collect_meshes_txt_meshes(mod_root / "meshes.txt")
    psys_refs = aa.collect_particle_systems_meshes(mod_root / "particle_systems.txt")
    skin_refs = aa.collect_skins_meshes(mod_root / "skins.txt")
    sco_refs, _sco_cnt = aa.collect_sco_references(scene_obj_dir, prop_to_mesh, all_known_meshes_lower)

    for d in (item_refs, prop_refs, icon_refs, mesh_txt_refs, psys_refs, skin_refs, sco_refs):
        for k, v in d.items():
            merged_refs[k].update(v)

    ref_mesh_base_map: Dict[str, List[str]] = defaultdict(list)
    for k, srcs in merged_refs.items():
        sample = sorted(srcs)[:3]
        ref_mesh_base_map[k.lower()].extend(sample)
        ref_mesh_base_map[aa.mesh_base_name(k).lower()].extend(sample)

    in_game_mats_lower: Set[str] = set()
    mat_sources: Dict[str, List[str]] = {}
    for mat_l, meshes in mat_to_meshes.items():
        hits: List[str] = []
        for mn in sorted(meshes):
            src = ref_mesh_base_map.get(mn.lower()) or ref_mesh_base_map.get(aa.mesh_base_name(mn).lower())
            if src:
                hits.append(f"{mn}<-{src[0]}")
                if len(hits) >= 5:
                    break
        if hits:
            in_game_mats_lower.add(mat_l)
            mat_sources[mat_l] = hits

    return in_game_mats_lower, mat_sources


# ---------------------------------------------------------------------------
# Main Patcher Orchestrator
# ---------------------------------------------------------------------------

def run_patch(mod_root: Path, game_root: Path, apply: bool) -> Dict[str, Any]:
    resource_dir = mod_root / "Resource"
    backup_pre_dir = mod_root / "backups" / "task_c_pre"
    archive_unloaded_dir = mod_root / "backups" / "archived_unloaded_brfs"

    ini_info = aa.parse_module_ini(mod_root / "module.ini")
    load_mod_list = ini_info["load_mod_resource"]
    load_native_list = ini_info["load_resource"]
    load_mod_lower = {x.lower() for x in load_mod_list}

    loaded_brfs: List[Dict[str, Any]] = []
    for entry in sorted(resource_dir.iterdir(), key=lambda p: p.name.lower()):
        if entry.is_file() and entry.name.lower().endswith(".brf") and entry.stem.lower() in load_mod_lower:
            loaded_brfs.append(aa.parse_brf_file(entry))

    dds_stems_lower, reg_tex_stems_lower = build_texture_indexes(mod_root, game_root, loaded_brfs, load_native_list)
    in_game_mats_lower, in_game_mat_sources = collect_in_game_used_materials(mod_root, loaded_brfs)

    # Load lossless material sections for all loaded BRFs & run MANDATORY round-trip check
    brf_raw: Dict[str, bytes] = {}
    brf_sections: Dict[str, List[Dict[str, Any]]] = {}
    brf_orig_mat_counts: Dict[str, int] = {}
    roundtrip_failures: List[Dict[str, Any]] = []

    for b in loaded_brfs:
        fname = b["file"]
        bpath = resource_dir / fname
        try:
            raw, secs = load_brf_material_sections(bpath)
        except Exception as exc:
            roundtrip_failures.append({"file": fname, "error": f"parse_error:{exc}"})
            continue

        # Verify lossless material count matches audit_assets parsed count
        parsed_cnt = sum(len(s["materials"]) for s in secs)
        expected_cnt = len(b.get("materials", []))
        if parsed_cnt != expected_cnt:
            roundtrip_failures.append({
                "file": fname,
                "error": f"material_count_mismatch:lossless={parsed_cnt},audit={expected_cnt}",
            })
            continue

        # Byte-for-byte round-trip verification BEFORE any mutation
        rt_ok = True
        for idx, sec in enumerate(secs):
            reserialized = serialize_materials_lossless(sec["materials"], sec["has_specular"])
            orig_slice = raw[sec["start"]:sec["end"]]
            if reserialized != orig_slice:
                roundtrip_failures.append({
                    "file": fname,
                    "section_index": idx,
                    "error": f"roundtrip_mismatch:orig_len={len(orig_slice)},new_len={len(reserialized)}",
                })
                rt_ok = False
        if rt_ok:
            brf_raw[fname] = raw
            brf_sections[fname] = secs
            brf_orig_mat_counts[fname] = sum(len(s["materials"]) for s in secs)

    report: Dict[str, Any] = {
        "mode": "apply" if apply else "dry_run",
        "mod_root": str(mod_root),
        "game_root": str(game_root),
        "roundtrip_failures": roundtrip_failures,
        "brfs_modified": [],
        "c1_in_game_used": [],
        "c1_unused_in_game": [],
        "c1_nwe_all_fixes": [],
        "c2_resolved": [],
        "c2_deferred": [],
        "c3_archived": [],
    }

    if roundtrip_failures:
        # Hard safety gate: abort immediately if any BRF fails lossless round-trip
        return report

    brf_change_logs: Dict[str, List[str]] = defaultdict(list)

    def get_all_mats(fname: str) -> List[Dict[str, Any]]:
        out: List[Dict[str, Any]] = []
        for s in brf_sections.get(fname, []):
            out.extend(s["materials"])
        return out

    def delete_mat_from_brf(fname: str, mat_name_lower: str, reason: str) -> int:
        removed = 0
        for s in brf_sections.get(fname, []):
            before = len(s["materials"])
            s["materials"] = [m for m in s["materials"] if m["name"].lower() != mat_name_lower]
            removed += before - len(s["materials"])
        if removed:
            brf_change_logs[fname].append(f"DELETE material '{mat_name_lower}' (x{removed}) [{reason}]")
        return removed

    # -----------------------------------------------------------------------
    # Step 1: C2 Cross-BRF Conflict Resolution
    # -----------------------------------------------------------------------

    # Special case: 1794_Objects_a has 2 copies inside props_legacy3.brf (1 high-quality, 1 nobump duplicate)
    if "props_legacy3.brf" in brf_sections:
        for s in brf_sections["props_legacy3.brf"]:
            objs = [m for m in s["materials"] if m["name"].lower() == "1794_objects_a"]
            if len(objs) > 1:
                # Keep only the one with bump/spec (or first high-quality one)
                kept_one = False
                new_list = []
                for m in s["materials"]:
                    if m["name"].lower() == "1794_objects_a":
                        if not kept_one and m["bump"].lower() != "none":
                            new_list.append(m)
                            kept_one = True
                        else:
                            brf_change_logs["props_legacy3.brf"].append(
                                "DELETE intra-file duplicate low-quality '1794_Objects_a'"
                            )
                    else:
                        new_list.append(m)
                s["materials"] = new_list

    # C2a: Restore earlier high-quality definitions (delete later low-quality overrides)
    for mat_l, (keep_brf, del_brfs) in sorted(C2_RESTORE_EARLIER.items()):
        keep_mats = [m for m in get_all_mats(keep_brf) if m["name"].lower() == mat_l]
        if not keep_mats:
            report["c2_deferred"].append({
                "material": mat_l,
                "reason": f"keep_brf {keep_brf} does not contain {mat_l}",
            })
            continue
        # Verify diffuseA exists; sanitize missing bump/spec if any
        km = keep_mats[0]
        if not tex_exists(km["diffuseA"], dds_stems_lower):
            report["c2_deferred"].append({
                "material": km["name"],
                "reason": f"keep_brf {keep_brf} diffuseA '{km['diffuseA']}' missing on disk",
            })
            continue
        if mat_l == "cannonball" and keep_brf == "artillery.brf":
            # Special rule for cannonball: unconditionally enforce specular_shader
            # (diffuseA already verified above; specular_shader is valid with bump/specular=none).
            san_notes = sanitize_material_slots(km, dds_stems_lower, allow_shader_downgrade=False)
            if san_notes:
                brf_change_logs[keep_brf].append(f"SANITIZE kept '{km['name']}': {', '.join(san_notes)}")
            if km["shader"] != "specular_shader":
                old_sh = km["shader"]
                km["shader"] = "specular_shader"
                brf_change_logs[keep_brf].append(
                    f"PATCH 'cannonball' shader: {old_sh} -> specular_shader"
                )
                san_notes.append(f"forced_shader:{old_sh}->specular_shader")
        else:
            san_notes = sanitize_material_slots(km, dds_stems_lower)
            if san_notes:
                brf_change_logs[keep_brf].append(f"SANITIZE kept '{km['name']}': {', '.join(san_notes)}")

        deleted_from: List[str] = []
        for db in del_brfs:
            if delete_mat_from_brf(db, mat_l, f"C2_restore_keep:{keep_brf}"):
                deleted_from.append(db)

        report["c2_resolved"].append({
            "material": km["name"],
            "action": "restore_earlier_high_quality",
            "kept_in": keep_brf,
            "deleted_from": deleted_from,
            "sanitize_notes": san_notes,
        })

    # C2b: Keep later clean definitions (delete conflicting earlier definitions)
    for mat_l, (keep_brf, del_brfs) in sorted(C2_KEEP_LATER.items()):
        keep_mats = [m for m in get_all_mats(keep_brf) if m["name"].lower() == mat_l]
        if not keep_mats:
            report["c2_deferred"].append({
                "material": mat_l,
                "reason": f"keep_brf {keep_brf} does not contain {mat_l}",
            })
            continue
        km = keep_mats[0]
        if not tex_exists(km["diffuseA"], dds_stems_lower):
            report["c2_deferred"].append({
                "material": km["name"],
                "reason": f"keep_brf {keep_brf} diffuseA '{km['diffuseA']}' missing on disk",
            })
            continue
        san_notes = sanitize_material_slots(km, dds_stems_lower)
        if san_notes:
            brf_change_logs[keep_brf].append(f"SANITIZE kept '{km['name']}': {', '.join(san_notes)}")

        deleted_from = []
        for db in del_brfs:
            if delete_mat_from_brf(db, mat_l, f"C2_keep_later:{keep_brf}"):
                deleted_from.append(db)

        report["c2_resolved"].append({
            "material": km["name"],
            "action": "keep_later_clean",
            "kept_in": keep_brf,
            "deleted_from": deleted_from,
            "sanitize_notes": san_notes,
        })

    # C2b-additions: Delete duplicate Additions from materials_face_gen.brf (keep hats_a.brf)
    hats_additions = [m for m in get_all_mats("hats_a.brf") if m["name"].lower() == "additions"]
    assert hats_additions, "Expected 'Additions' material in hats_a.brf"
    for req_tex in ("Additions", "Additions_n", "Additions_s"):
        assert tex_exists(req_tex, dds_stems_lower), f"Expected texture '{req_tex}.dds' on disk"
    skins_path = mod_root / "skins.txt"
    skins_text = skins_path.read_text(encoding="utf-8", errors="ignore") if skins_path.is_file() else ""
    assert "additions" not in skins_text.lower(), "Unexpected 'Additions' reference found in skins.txt"

    additions_km = hats_additions[0]
    additions_san = sanitize_material_slots(additions_km, dds_stems_lower)
    if additions_san:
        brf_change_logs["hats_a.brf"].append(
            f"SANITIZE kept '{additions_km['name']}': {', '.join(additions_san)}"
        )
    additions_deleted: List[str] = []
    if delete_mat_from_brf("materials_face_gen.brf", "additions", "C2_keep_hats_a:hats_a.brf"):
        additions_deleted.append("materials_face_gen.brf")
    report["c2_resolved"].append({
        "material": additions_km["name"],
        "action": "delete_duplicate_keep_hats_a",
        "kept_in": "hats_a.brf",
        "deleted_from": additions_deleted,
        "sanitize_notes": additions_san,
        "verified": {
            "hats_a_has_material": True,
            "textures_exist": ["Additions", "Additions_n", "Additions_s"],
            "skins_txt_references_additions": False,
        },
    })

    # C2c: Unify shader across all 4 mm* BRFs
    for mat_l, target_shader in sorted(C2_UNIFY_SHADER_IN_MM.items()):
        patched_brfs: List[str] = []
        for mmf in MM_BRFS:
            for m in get_all_mats(mmf):
                if m["name"].lower() == mat_l and m["shader"] != target_shader:
                    old_sh = m["shader"]
                    m["shader"] = target_shader
                    patched_brfs.append(mmf)
                    brf_change_logs[mmf].append(f"PATCH '{m['name']}' shader: {old_sh} -> {target_shader} [C2_unify_mm]")
        report["c2_resolved"].append({
            "material": mat_l,
            "action": "unify_mm_shader",
            "target_shader": target_shader,
            "patched_brfs": patched_brfs,
        })

    # C2d: Record deferred items
    for mat_l, reason in sorted(C2_DEFERRED_REASONS.items()):
        report["c2_deferred"].append({
            "material": mat_l,
            "reason": reason,
        })

    # -----------------------------------------------------------------------
    # Step 2: C1 nwe_scene_props.brf `all` / `all_n` Cleanup
    # -----------------------------------------------------------------------
    if "nwe_scene_props.brf" in brf_sections:
        for m in get_all_mats("nwe_scene_props.brf"):
            changed = False
            notes: List[str] = []
            if m["specular"].lower() == "all":
                m["specular"] = "none"
                notes.append("specular:all->none")
                changed = True
            if m["bump"].lower() == "all_n":
                m["bump"] = "none"
                notes.append("bump:all_n->none")
                changed = True
            if changed:
                san = sanitize_material_slots(m, dds_stems_lower)
                notes.extend(san)
                brf_change_logs["nwe_scene_props.brf"].append(
                    f"FIX_NWE '{m['name']}': {', '.join(notes)}"
                )
                report["c1_nwe_all_fixes"].append({
                    "material": m["name"],
                    "notes": notes,
                    "final_shader": m["shader"],
                    "final_bump": m["bump"],
                    "final_specular": m["specular"],
                })

    # -----------------------------------------------------------------------
    # Step 3: C1 Missing diffuseA Fallback (ONLY for in-game-used materials)
    # -----------------------------------------------------------------------
    # Collect all remaining loaded materials with missing diffuseA
    missing_diff_by_mat: Dict[str, List[Tuple[str, Dict[str, Any]]]] = defaultdict(list)
    for fname in sorted(brf_sections.keys()):
        for m in get_all_mats(fname):
            da = m["diffuseA"]
            if da and da.lower() not in ("none", "0") and not tex_exists(da, dds_stems_lower):
                missing_diff_by_mat[m["name"].lower()].append((fname, m))

    for mat_l in sorted(missing_diff_by_mat.keys()):
        entries = missing_diff_by_mat[mat_l]
        display_name = entries[0][1]["name"]
        orig_da = entries[0][1]["diffuseA"]
        brfs_list = sorted({fn for fn, _ in entries})

        if mat_l not in in_game_mats_lower:
            report["c1_unused_in_game"].append({
                "material": display_name,
                "missing_diffuseA": orig_da,
                "brfs": brfs_list,
                "action": "skipped_not_in_game",
            })
            continue

        # In-game used! Find first verified fallback candidate
        candidates = C1_FALLBACK_CANDIDATES.get(mat_l, [])
        chosen: Optional[Tuple[str, Optional[str], Optional[str]]] = None
        for cand_da, cand_b, cand_s in candidates:
            if tex_exists(cand_da, dds_stems_lower) and tex_registered(cand_da, reg_tex_stems_lower):
                chosen = (cand_da, cand_b, cand_s)
                break

        if not chosen:
            report["c1_in_game_used"].append({
                "material": display_name,
                "missing_diffuseA": orig_da,
                "brfs": brfs_list,
                "in_game_sources": in_game_mat_sources.get(mat_l, []),
                "status": "skipped_no_verified_fallback",
            })
            continue

        cand_da, cand_b, cand_s = chosen
        # Verify optional bump / specular too
        use_bump = cand_b if (cand_b and tex_exists(cand_b, dds_stems_lower) and tex_registered(cand_b, reg_tex_stems_lower)) else None
        use_spec = cand_s if (cand_s and tex_exists(cand_s, dds_stems_lower) and tex_registered(cand_s, reg_tex_stems_lower)) else None

        per_brf_notes: Dict[str, List[str]] = {}
        for fn, m in entries:
            mnotes: List[str] = [f"diffuseA:{m['diffuseA']}->{cand_da}"]
            m["diffuseA"] = cand_da
            if m["bump"].lower() not in ("none", "0", "") and not tex_exists(m["bump"], dds_stems_lower):
                new_b = use_bump or "none"
                mnotes.append(f"bump:{m['bump']}->{new_b}")
                m["bump"] = new_b
            if m["specular"].lower() not in ("none", "0", "") and not tex_exists(m["specular"], dds_stems_lower):
                new_s = use_spec or "none"
                mnotes.append(f"specular:{m['specular']}->{new_s}")
                m["specular"] = new_s
            mnotes.extend(sanitize_material_slots(m, dds_stems_lower))
            brf_change_logs[fn].append(f"C1_FALLBACK '{m['name']}': {', '.join(mnotes)}")
            per_brf_notes[fn] = mnotes

        report["c1_in_game_used"].append({
            "material": display_name,
            "missing_diffuseA": orig_da,
            "fallback_diffuseA": cand_da,
            "fallback_bump": use_bump or "none",
            "fallback_specular": use_spec or "none",
            "brfs": brfs_list,
            "in_game_sources": in_game_mat_sources.get(mat_l, []),
            "status": "patched",
            "notes": per_brf_notes,
        })

    # -----------------------------------------------------------------------
    # Step 4: Write Modified BRFs (with idempotent backup & post-write sanity check)
    # -----------------------------------------------------------------------
    for fname in sorted(brf_sections.keys()):
        raw = brf_raw[fname]
        new_raw = rebuild_brf_bytes(raw, brf_sections[fname])
        after_count = sum(len(s["materials"]) for s in brf_sections[fname])
        before_count = brf_orig_mat_counts[fname]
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
                expected_mat_count=after_count,
                expected_sec_count=len(brf_sections[fname]),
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
            "materials_before": before_count,
            "materials_after": after_count,
            "bytes_before": len(raw),
            "bytes_after": len(new_raw),
            "backup_created": backed_up,
            "post_write_verified": True,
            "changes": brf_change_logs[fname],
        })

    # -----------------------------------------------------------------------
    # Step 5: C3 Archive 6 Unloaded core/env/flora BRFs (Idempotent)
    # -----------------------------------------------------------------------
    for fname in UNLOADED_SIX_BRFS:
        src = resource_dir / fname
        dst = archive_unloaded_dir / fname
        if src.is_file():
            if apply:
                archive_unloaded_dir.mkdir(parents=True, exist_ok=True)
                shutil.move(str(src), str(dst))
                status = "archived"
            else:
                status = "would_archive"
        elif dst.is_file():
            status = "already_archived"
        else:
            status = "missing_both"
        report["c3_archived"].append({
            "file": fname,
            "src": str(src),
            "dst": str(dst),
            "status": status,
        })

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
            base_raw, base_secs = load_brf_material_sections(bak_file)
            base_cnt = sum(len(s["materials"]) for s in base_secs)
            if cur_file.is_file():
                cur_raw, cur_secs = load_brf_material_sections(cur_file)
                cur_cnt = sum(len(s["materials"]) for s in cur_secs)
                cur_bytes: Optional[int] = len(cur_raw)
            else:
                cur_cnt = None
                cur_bytes = None
            final_state_brfs.append({
                "file": fname,
                "baseline_materials": base_cnt,
                "current_materials": cur_cnt,
                "delta": (cur_cnt - base_cnt) if cur_cnt is not None else None,
                "baseline_bytes": len(base_raw),
                "current_bytes": cur_bytes,
            })
    report["final_state"] = {
        "backup_dir": str(backup_pre_dir),
        "brf_count": len(final_state_brfs),
        "brfs": final_state_brfs,
    }

    return report


def _build_history_entry(rep: Dict[str, Any], timestamp: str) -> Dict[str, Any]:
    return {
        "timestamp": timestamp,
        "mode": rep.get("mode", "apply"),
        "roundtrip_failures_count": len(rep.get("roundtrip_failures", [])),
        "brfs_modified": [
            {
                "file": item["file"],
                "materials_before": item["materials_before"],
                "materials_after": item["materials_after"],
                "changes_count": len(item.get("changes", [])),
                "changes": item.get("changes", []),
            }
            for item in rep.get("brfs_modified", [])
        ],
        "c1_nwe_fixes": {
            "count": len(rep.get("c1_nwe_all_fixes", [])),
            "materials": [x["material"] for x in rep.get("c1_nwe_all_fixes", [])],
        },
        "c2_resolved": {
            "count": len(rep.get("c2_resolved", [])),
            "with_edits": [
                x["material"]
                for x in rep.get("c2_resolved", [])
                if x.get("deleted_from") or x.get("patched_brfs") or x.get("sanitize_notes")
            ],
            "deferred_count": len(rep.get("c2_deferred", [])),
            "deferred_materials": [x["material"] for x in rep.get("c2_deferred", [])],
        },
        "c3_archived": {
            "archived_now": [x["file"] for x in rep.get("c3_archived", []) if x.get("status") == "archived"],
            "already_archived": [x["file"] for x in rep.get("c3_archived", []) if x.get("status") == "already_archived"],
            "total_archived": sum(
                1 for x in rep.get("c3_archived", [])
                if x.get("status") in ("archived", "already_archived")
            ),
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Task C structured BRF patcher and unloaded BRF archiver.")
    mode_grp = parser.add_mutually_exclusive_group(required=True)
    mode_grp.add_argument("--dry-run", action="store_true", help="Compute changes without writing files")
    mode_grp.add_argument("--apply", action="store_true", help="Apply changes with backups")
    parser.add_argument("--root", default=".", help="Mod root directory (default: current directory)")
    parser.add_argument("--game-root", default=None, help="Warband game root (default: mod_root/../..)")
    parser.add_argument("--report", default="tools/task_c_report.json", help="Output JSON report path")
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

    print(
        f"[Task C {'APPLY' if args.apply else 'DRY-RUN'}] "
        f"roundtrip_failures={len(report['roundtrip_failures'])} | "
        f"brfs_modified={len(report['brfs_modified'])} | "
        f"c1_in_game={len(report['c1_in_game_used'])} (unused={len(report['c1_unused_in_game'])}) | "
        f"c1_nwe_fixes={len(report['c1_nwe_all_fixes'])} | "
        f"c2_resolved={len(report['c2_resolved'])} (deferred={len(report['c2_deferred'])}) | "
        f"c3_archived={sum(1 for x in report['c3_archived'] if x['status'] in ('archived', 'already_archived', 'would_archive'))}/6"
    )
    if report["roundtrip_failures"]:
        print("ROUNDTRIP FAILURES:", report["roundtrip_failures"], file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
