#!/usr/bin/env python3
"""
Asset audit script for Mount & Blade: Warband mod directory.
Standard library only. Run from the mod root directory:
    python3 tools/audit_assets.py --out .mcp-trash/audit_assets.json
"""

import argparse
import hashlib
import json
import os
import re
import struct
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def is_power_of_two(n: int) -> bool:
    return n > 0 and (n & (n - 1)) == 0


def fmt_bytes(n: int) -> str:
    units = ["B", "KiB", "MiB", "GiB"]
    val = float(n)
    for u in units:
        if val < 1024.0 or u == units[-1]:
            return f"{val:.2f} {u}"
        val /= 1024.0
    return f"{n} B"


def dir_size_and_count(path: Path) -> Tuple[int, int]:
    if not path.exists():
        return 0, 0
    total_bytes = 0
    total_files = 0
    for root, _dirs, files in os.walk(path):
        for fn in files:
            fp = os.path.join(root, fn)
            try:
                total_bytes += os.path.getsize(fp)
                total_files += 1
            except OSError:
                pass
    return total_bytes, total_files


def mesh_base_name(name: str) -> str:
    """Strip Warband multi-mesh / LOD suffixes (.1, .2, .lod1, .cast_shadow, etc.)."""
    if "." in name:
        return name.split(".", 1)[0]
    return name


# ---------------------------------------------------------------------------
# 1. DDS Scanner
# ---------------------------------------------------------------------------

def scan_dds(textures_dir: Path) -> Dict[str, Any]:
    results: Dict[str, Any] = {
        "total_dds_files": 0,
        "total_dds_bytes": 0,
        "invalid_dds": [],
        "oversized_gt_2048": [],
        "non_power_of_two": [],
        "no_mipmaps": [],
        "non_dxt135": [],
        "top_30_by_size": [],
    }
    if not textures_dir.is_dir():
        return results

    all_records: List[Dict[str, Any]] = []
    valid_dxt = {"DXT1", "DXT3", "DXT5"}

    for entry in sorted(textures_dir.iterdir(), key=lambda p: p.name.lower()):
        if not entry.is_file() or not entry.name.lower().endswith(".dds"):
            continue
        try:
            size_bytes = entry.stat().st_size
            with entry.open("rb") as f:
                header = f.read(148)
        except OSError as exc:
            results["invalid_dds"].append({"file": entry.name, "error": str(exc)})
            continue

        results["total_dds_files"] += 1
        results["total_dds_bytes"] += size_bytes

        if len(header) < 128 or header[0:4] != b"DDS ":
            results["invalid_dds"].append({
                "file": entry.name,
                "size_bytes": size_bytes,
                "error": "invalid_magic_or_short_header",
            })
            continue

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

        rec = {
            "file": entry.name,
            "width": width,
            "height": height,
            "mipmap_count": mipmap_count,
            "format": fmt_label,
            "size_bytes": size_bytes,
        }
        all_records.append(rec)

        if width > 2048 or height > 2048:
            results["oversized_gt_2048"].append(rec)
        if not (is_power_of_two(width) and is_power_of_two(height)):
            results["non_power_of_two"].append(rec)
        if mipmap_count <= 1:
            results["no_mipmaps"].append(rec)
        if fmt_label not in valid_dxt:
            results["non_dxt135"].append(rec)

    all_records.sort(key=lambda r: r["size_bytes"], reverse=True)
    results["top_30_by_size"] = all_records[:30]
    return results


# ---------------------------------------------------------------------------
# 2. module.ini + BRF Parser
# ---------------------------------------------------------------------------

def parse_module_ini(ini_path: Path) -> Dict[str, Any]:
    load_mod: List[str] = []
    load_native: List[str] = []
    if not ini_path.is_file():
        return {"load_mod_resource": load_mod, "load_resource": load_native}

    with ini_path.open("r", encoding="utf-8", errors="replace") as f:
        for raw_line in f:
            line = raw_line.split("#", 1)[0].strip()
            if not line or "=" not in line:
                continue
            key, val = line.split("=", 1)
            key = key.strip().lower()
            val = val.strip()
            if not val:
                continue
            if key == "load_mod_resource":
                load_mod.append(val)
            elif key == "load_resource":
                load_native.append(val)

    return {
        "load_mod_resource": load_mod,
        "load_resource": load_native,
    }


SECTION_TAGS = {
    b"texture",
    b"material",
    b"shader",
    b"mesh",
    b"body",
    b"skeleton",
    b"skeleton_anim",
}


class BrfReader:
    def __init__(self, data: bytes) -> None:
        self.data = data
        self.n = len(data)
        self.pos = 0

    def remaining(self) -> int:
        return self.n - self.pos

    def read_u32(self) -> int:
        if self.pos + 4 > self.n:
            raise ValueError("EOF reading u32")
        val = struct.unpack_from("<I", self.data, self.pos)[0]
        self.pos += 4
        return val

    def read_i32(self) -> int:
        if self.pos + 4 > self.n:
            raise ValueError("EOF reading i32")
        val = struct.unpack_from("<i", self.data, self.pos)[0]
        self.pos += 4
        return val

    def read_f32(self) -> float:
        if self.pos + 4 > self.n:
            raise ValueError("EOF reading f32")
        val = struct.unpack_from("<f", self.data, self.pos)[0]
        self.pos += 4
        return val

    def read_str(self, max_len: int = 256) -> str:
        length = self.read_u32()
        if length > max_len or self.pos + length > self.n:
            raise ValueError(f"Invalid string length {length} at {self.pos}")
        raw = self.data[self.pos:self.pos + length]
        self.pos += length
        return raw.decode("latin-1")

    def skip(self, count: int) -> None:
        if count < 0 or self.pos + count > self.n:
            raise ValueError(f"Invalid skip {count} at {self.pos}")
        self.pos += count


def _find_section_markers(data: bytes) -> List[Tuple[int, str, int]]:
    """
    Locate valid length-prefixed section headers in a BRF buffer.
    Returns list of (marker_offset, section_name, data_start_offset).
    """
    markers: List[Tuple[int, str, int]] = []
    n = len(data)
    all_tags = list(SECTION_TAGS) + [b"end"]
    for tag in all_tags:
        needle = struct.pack("<I", len(tag)) + tag
        start = 0
        while True:
            idx = data.find(needle, start)
            if idx == -1:
                break
            after = idx + len(needle)
            if tag == b"end":
                # 'end' is typically at the very end of the file
                if after == n:
                    markers.append((idx, "end", after))
            else:
                if after + 4 <= n:
                    count = struct.unpack_from("<I", data, after)[0]
                    if 0 <= count <= 50000:
                        markers.append((idx, tag.decode("ascii"), after))
            start = idx + 1
    markers.sort(key=lambda t: t[0])
    return markers


def _parse_textures_exact(data: bytes, offset: int) -> Tuple[List[Dict[str, Any]], int]:
    r = BrfReader(data)
    r.pos = offset
    count = r.read_u32()
    items: List[Dict[str, Any]] = []
    for _ in range(count):
        name = r.read_str()
        flags = r.read_u32()
        items.append({"name": name, "flags": flags})
    return items, r.pos


def _parse_materials_exact(data: bytes, offset: int, is_warband: bool) -> Tuple[List[Dict[str, Any]], int]:
    def _try(has_specular: bool) -> Tuple[List[Dict[str, Any]], int]:
        r = BrfReader(data)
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
            # Trailing floats: spec_r, spec_g, spec_b, coeff (4 floats = 16 bytes)
            spec_r = round(r.read_f32(), 6)
            spec_g = round(r.read_f32(), 6)
            spec_b = round(r.read_f32(), 6)
            coeff = round(r.read_f32(), 6)
            mats.append({
                "name": name,
                "flags": flags,
                "shader": shader,
                "diffuseA": diffuse_a,
                "diffuseB": diffuse_b,
                "bump": bump,
                "enviro": enviro,
                "specular": specular,
                "spec_r": spec_r,
                "spec_g": spec_g,
                "spec_b": spec_b,
                "coeff": coeff,
            })
        return mats, r.pos

    order = (True, False) if is_warband else (False, True)
    last_err: Optional[Exception] = None
    for has_spec in order:
        try:
            return _try(has_spec)
        except Exception as exc:
            last_err = exc
    raise last_err or ValueError("material parse failed")


def _parse_shaders_exact(data: bytes, offset: int) -> Tuple[List[Dict[str, Any]], int]:
    """
    Parse BRF shader section (OpenBRF BrfShader::Load layout):
      name: str, flags: u32, requirements: u32, technique: str,
      fallback_count: u32 -> fallback_count * str (or direct fallback: str in legacy format),
      opt_count: u32 -> opt_count * 16 bytes (map:i32, colorOp:u32, alphaOp:u32, flags:u32).
    Validates section boundary alignment after parsing all entries.
    """
    valid_next_tags = SECTION_TAGS | {b"end"}

    def _is_aligned(pos: int) -> bool:
        if pos == len(data):
            return True
        if pos + 4 > len(data):
            return False
        tlen = struct.unpack_from("<I", data, pos)[0]
        if 3 <= tlen <= 16 and pos + 4 + tlen <= len(data):
            return data[pos + 4:pos + 4 + tlen] in valid_next_tags
        return False

    def _try_variant(has_fallback_count: bool) -> Tuple[List[Dict[str, Any]], int]:
        r = BrfReader(data)
        r.pos = offset
        count = r.read_u32()
        shaders: List[Dict[str, Any]] = []
        for _ in range(count):
            name = r.read_str()
            flags = r.read_u32()
            req = r.read_u32()
            tech = r.read_str()
            if has_fallback_count:
                fb_count = r.read_u32()
                if fb_count > 16:
                    raise ValueError(f"Invalid shader fallback count {fb_count} at {r.pos - 4}")
                fallbacks = [r.read_str() for _ in range(fb_count)]
                fallback = fallbacks[0] if fallbacks else ""
            else:
                fb = r.read_str()
                fallbacks = [fb] if fb else []
                fallback = fb
            num_acc = r.read_u32()
            if num_acc > 64 or r.pos + num_acc * 16 > r.n:
                raise ValueError(f"Too many shader accesses ({num_acc}) at {r.pos - 4}")
            r.skip(num_acc * 16)
            shaders.append({
                "name": name,
                "flags": flags,
                "requires": req,
                "technique": tech,
                "fallback": fallback,
                "fallbacks": fallbacks,
                "num_accesses": num_acc,
            })
        if not _is_aligned(r.pos):
            raise ValueError(f"Shader section end misaligned at {r.pos}")
        return shaders, r.pos

    last_err: Optional[Exception] = None
    for has_fb_cnt in (True, False):
        try:
            return _try_variant(has_fb_cnt)
        except Exception as exc:
            last_err = exc
    raise last_err or ValueError("shader parse failed")


def _parse_meshes_exact(data: bytes, offset: int, is_warband: bool) -> Tuple[List[str], int]:
    """
    Structural parser for Warband/M&B mesh section.
    """
    r = BrfReader(data)
    r.pos = offset
    count = r.read_u32()
    names: List[str] = []
    for _ in range(count):
        name = r.read_str()
        _flags = r.read_u32()
        _material = r.read_str()
        # positions: vec3[]
        n_pos = r.read_u32()
        r.skip(n_pos * 12)
        # riggings: list of (bone_idx_list? no: each rigging has bone_index, weight? Actually Warband stores rigging as list of bone_list)
        n_rig = r.read_u32()
        if n_rig > 0:
            # Each rigging entry: u32 bone_index, u32 n_weights, n_weights * (u32 pos_idx, f32 weight)
            for _ri in range(n_rig):
                _bone_idx = r.read_u32()
                n_w = r.read_u32()
                r.skip(n_w * 8)
        # frames (morph targets)
        n_frames = r.read_u32()
        for _fi in range(n_frames):
            _time = r.read_u32()
            nf_pos = r.read_u32()
            r.skip(nf_pos * 12)
            nf_norm = r.read_u32()
            r.skip(nf_norm * 12)
        # vertices: each vertex has pos_idx(u32), color(u32), normal(3*f32), tangent(3*f32 if warband?), uv(2*f32), uv2(2*f32 if ...)
        # Since vertex stride varies across M&B 1.011 vs Warband (with/without tangent/uv2),
        # we raise to fall back to exact-stride detection or section heuristic if needed.
        n_verts = r.read_u32()
        if is_warband:
            # Warband vertex: index(4) + color(4) + normal(12) + tangent(12) + binormal(1)? No:
            # OpenBRF Warband vertex: index(4) + color(4) + normal(12) + tang(12) + bino_sign(1)?
            # Actually in OpenBRF BrfMesh::Load:
            # index(4), col(4), norm(12), tang(12) [if flags/version], ta(8), tb(8) -> varies by version!
            raise ValueError("use_mesh_heuristic")
        names.append(name)
    return names, r.pos


def _extract_names_from_mesh_section(data: bytes, start: int, end: int) -> Tuple[List[str], List[str]]:
    """
    Extract mesh names (and referenced materials) from a 'mesh' section slice [start:end].
    In BRF mesh records, every mesh begins with:
      u32 name_len + name_ascii + u32 flags + u32 mat_len + mat_ascii + u32 n_pos
    where flags has reasonable bits and n_pos is a plausible vertex position count (0..500000).
    """
    if start + 4 > end:
        return [], []
    expected_count = struct.unpack_from("<I", data, start)[0]
    mesh_names: List[str] = []
    mesh_materials: List[str] = []

    # Valid Warband identifier pattern (ASCII printable, no control chars)
    ident_re = re.compile(rb"^[A-Za-z0-9_.\- /+#]{1,120}$")

    pos = start + 4
    # First item is guaranteed to start right at start + 4
    def try_read_mesh_header(p: int) -> Optional[Tuple[str, str, int]]:
        if p + 4 > end:
            return None
        name_len = struct.unpack_from("<I", data, p)[0]
        if not (1 <= name_len <= 120) or p + 4 + name_len + 8 > end:
            return None
        raw_name = data[p + 4:p + 4 + name_len]
        if not ident_re.match(raw_name):
            return None
        # Reject pure numbers or whitespace-only
        if raw_name.strip() == b"" or raw_name.isdigit():
            return None
        p2 = p + 4 + name_len
        flags = struct.unpack_from("<I", data, p2)[0]
        # Mesh flags in Warband are bitmasks; usually < 0x00100000 or standard bits
        # Keep permissive check, rely on material + n_pos check
        mat_len = struct.unpack_from("<I", data, p2 + 4)[0]
        if not (1 <= mat_len <= 120) or p2 + 8 + mat_len + 4 > end:
            return None
        raw_mat = data[p2 + 8:p2 + 8 + mat_len]
        if not ident_re.match(raw_mat) or raw_mat.strip() == b"":
            return None
        p3 = p2 + 8 + mat_len
        n_pos = struct.unpack_from("<I", data, p3)[0]
        # Verify n_pos is plausible and fits in remaining slice
        if n_pos > 500000 or p3 + 4 + n_pos * 12 > end:
            return None
        # Extra check: after n_pos * 12 bytes comes n_rig (u32), usually 0..200
        if p3 + 4 + n_pos * 12 + 4 <= end:
            n_rig = struct.unpack_from("<I", data, p3 + 4 + n_pos * 12)[0]
            if n_rig > 256:
                return None
        return raw_name.decode("latin-1"), raw_mat.decode("latin-1"), p3 + 4 + n_pos * 12

    # Try exact start first
    first = try_read_mesh_header(pos)
    if first:
        mesh_names.append(first[0])
        mesh_materials.append(first[1])
        pos = first[2]

    # Scan forward for remaining mesh headers in the section using C-level regex
    cand_re = re.compile(rb"[\x01-\x78]\x00\x00\x00[A-Za-z0-9_.\- /+#]")
    cur_pos = pos
    for m in cand_re.finditer(data, pos, end):
        if len(mesh_names) >= expected_count:
            break
        p = m.start()
        if p < cur_pos or p >= end - 16:
            continue
        hit = try_read_mesh_header(p)
        if hit:
            mesh_names.append(hit[0])
            mesh_materials.append(hit[1])
            cur_pos = hit[2]

    return mesh_names, mesh_materials


def _extract_names_from_body_section(data: bytes, start: int, end: int) -> List[str]:
    """
    In BRF 'body' sections, each body starts with:
      u32 name_len + name_ascii + (u32 'composite' or primitive tag: 'manifold'/'capsule'/'sphere'/'face')
    """
    if start + 4 > end:
        return []
    expected_count = struct.unpack_from("<I", data, start)[0]
    ident_re = re.compile(rb"^[A-Za-z0-9_.\-]{1,120}$")
    body_tags = {b"composite", b"manifold", b"capsule", b"sphere", b"face"}
    names: List[str] = []
    cand_re = re.compile(rb"[\x01-\x78]\x00\x00\x00[A-Za-z0-9_.\-]")
    cur_pos = start + 4
    for m in cand_re.finditer(data, cur_pos, end):
        if len(names) >= expected_count:
            break
        pos = m.start()
        if pos < cur_pos or pos >= end - 12:
            continue
        nlen = struct.unpack_from("<I", data, pos)[0]
        if 1 <= nlen <= 120 and pos + 4 + nlen + 8 <= end:
            raw = data[pos + 4:pos + 4 + nlen]
            if ident_re.match(raw) and raw not in body_tags:
                p2 = pos + 4 + nlen
                tlen = struct.unpack_from("<I", data, p2)[0]
                if 4 <= tlen <= 16 and p2 + 4 + tlen <= end:
                    tag = data[p2 + 4:p2 + 4 + tlen]
                    if tag in body_tags:
                        names.append(raw.decode("latin-1"))
                        cur_pos = p2 + 4 + tlen
    return names


def _extract_names_from_skel_or_anim_section(data: bytes, start: int, end: int, kind: str) -> List[str]:
    if start + 4 > end:
        return []
    expected_count = struct.unpack_from("<I", data, start)[0]
    if expected_count == 0:
        return []
    ident_re = re.compile(rb"^[A-Za-z][A-Za-z0-9_.\-]{1,120}$")
    names: List[str] = []
    pos = start + 4
    # First entry always starts at start + 4
    if pos + 4 <= end:
        nlen = struct.unpack_from("<I", data, pos)[0]
        if 1 <= nlen <= 120 and pos + 4 + nlen <= end:
            raw = data[pos + 4:pos + 4 + nlen]
            if ident_re.match(raw):
                names.append(raw.decode("latin-1"))
                pos += 4 + nlen
    if expected_count == 1:
        return names
    # For multiple entries, scan for plausible length-prefixed identifiers
    while pos < end - 8 and len(names) < expected_count:
        nlen = struct.unpack_from("<I", data, pos)[0]
        if 3 <= nlen <= 80 and pos + 4 + nlen <= end:
            raw = data[pos + 4:pos + 4 + nlen]
            if ident_re.match(raw):
                names.append(raw.decode("latin-1"))
                pos += 4 + nlen
                continue
        pos += 1
    return names


def parse_brf_file(brf_path: Path) -> Dict[str, Any]:
    data = brf_path.read_bytes()
    info: Dict[str, Any] = {
        "file": brf_path.name,
        "stem": brf_path.stem,
        "size_bytes": len(data),
        "meshes": [],
        "mesh_materials": [],
        "mesh_material_counts": {},
        "materials": [],
        "textures": [],
        "textures_detail": [],
        "shaders": [],
        "shaders_detail": [],
        "bodies": [],
        "skeletons": [],
        "skeleton_anims": [],
        "section_counts": {},
        "parse_notes": [],
    }
    if len(data) < 8:
        info["parse_notes"].append("empty_or_too_small")
        return info

    is_warband = data[:10] == b"\x06\x00\x00\x00rfver "
    markers = _find_section_markers(data)
    if not markers:
        info["parse_notes"].append("no_section_markers_found")
        return info

    # Walk sections cleanly, advancing cursor past structurally-parsed sections
    # so false-positive markers inside binary blobs are skipped.
    min_offset = 0
    for i, (m_off, sec_name, data_start) in enumerate(markers):
        if m_off < min_offset:
            continue
        if sec_name == "end":
            break

        # Find end boundary (next marker with offset > data_start)
        sec_end = len(data)
        for j in range(i + 1, len(markers)):
            if markers[j][0] > data_start:
                sec_end = markers[j][0]
                break

        declared_count = struct.unpack_from("<I", data, data_start)[0]
        info["section_counts"][sec_name] = declared_count

        if sec_name == "texture":
            try:
                tex_items, new_pos = _parse_textures_exact(data, data_start)
                info["textures_detail"].extend(tex_items)
                info["textures"].extend(t["name"] for t in tex_items)
                min_offset = new_pos
                continue
            except Exception as exc:
                info["parse_notes"].append(f"texture_fallback:{exc}")
        elif sec_name == "material":
            try:
                mats, new_pos = _parse_materials_exact(data, data_start, is_warband)
                info["materials"].extend(mats)
                min_offset = new_pos
                continue
            except Exception as exc:
                info["parse_notes"].append(f"material_fallback:{exc}")
        elif sec_name == "shader":
            try:
                sh_items, new_pos = _parse_shaders_exact(data, data_start)
                info["shaders_detail"].extend(sh_items)
                info["shaders"].extend(s["name"] for s in sh_items)
                min_offset = new_pos
                continue
            except Exception as exc:
                info["parse_notes"].append(f"shader_fallback:{exc}")
        elif sec_name == "mesh":
            # Find true end: next top-level section marker (prefer 'end' or known section)
            m_names, m_mats = _extract_names_from_mesh_section(data, data_start, sec_end)
            info["meshes"].extend(m_names)
            info["mesh_materials"].extend(m_mats)
            for mm in m_mats:
                mm_l = mm.lower()
                info["mesh_material_counts"][mm_l] = info["mesh_material_counts"].get(mm_l, 0) + 1
            if len(m_names) != declared_count:
                info["parse_notes"].append(
                    f"mesh_heuristic_count_diff:extracted={len(m_names)},declared={declared_count}"
                )
            min_offset = sec_end
        elif sec_name == "body":
            b_names = _extract_names_from_body_section(data, data_start, sec_end)
            info["bodies"].extend(b_names)
            if len(b_names) != declared_count:
                info["parse_notes"].append(
                    f"body_heuristic_count_diff:extracted={len(b_names)},declared={declared_count}"
                )
            min_offset = sec_end
        elif sec_name == "skeleton":
            s_names = _extract_names_from_skel_or_anim_section(data, data_start, sec_end, "skeleton")
            info["skeletons"].extend(s_names)
            min_offset = sec_end
        elif sec_name == "skeleton_anim":
            a_names = _extract_names_from_skel_or_anim_section(data, data_start, sec_end, "skeleton_anim")
            info["skeleton_anims"].extend(a_names)
            min_offset = sec_end

    # Deduplicate mesh_materials while preserving order
    info["mesh_materials"] = sorted(set(info["mesh_materials"]))
    return info


# ---------------------------------------------------------------------------
# 3. Reference Collectors
# ---------------------------------------------------------------------------

def collect_item_kinds_meshes(path: Path) -> Dict[str, Set[str]]:
    refs: Dict[str, Set[str]] = defaultdict(set)
    if not path.is_file():
        return refs
    with path.open("r", encoding="utf-8", errors="replace") as f:
        for line in f:
            s = line.strip()
            if not s.startswith("itm_"):
                continue
            toks = s.split()
            if len(toks) < 6:
                continue
            itm_id = toks[0]
            try:
                num_meshes = int(toks[3])
            except ValueError:
                continue
            idx = 4
            for _ in range(num_meshes):
                if idx + 1 >= len(toks):
                    break
                mname = toks[idx]
                if mname and mname != "0":
                    refs[mname].add(f"item_kinds1.txt:{itm_id}")
                idx += 2
    return refs


def collect_scene_props_meshes(path: Path) -> Tuple[Dict[str, Set[str]], Dict[str, str]]:
    """Returns (mesh_refs, prop_id_to_mesh_map)."""
    refs: Dict[str, Set[str]] = defaultdict(set)
    prop_to_mesh: Dict[str, str] = {}
    if not path.is_file():
        return refs, prop_to_mesh
    with path.open("r", encoding="utf-8", errors="replace") as f:
        for line in f:
            s = line.strip()
            if not s.startswith("spr_"):
                continue
            toks = s.split()
            if len(toks) < 5:
                continue
            spr_id = toks[0]
            mesh_name = toks[3]
            if mesh_name and mesh_name != "0":
                refs[mesh_name].add(f"scene_props.txt:{spr_id}")
                prop_to_mesh[spr_id[4:]] = mesh_name  # strip 'spr_'
    return refs, prop_to_mesh


def collect_map_icons_meshes(path: Path) -> Dict[str, Set[str]]:
    refs: Dict[str, Set[str]] = defaultdict(set)
    if not path.is_file():
        return refs
    with path.open("r", encoding="utf-8", errors="replace") as f:
        lines = f.readlines()
    for line in lines[2:]:
        s = line.strip()
        if not s:
            continue
        toks = s.split()
        # Icon header: <id> <flags_int> <mesh_name> <scale_float> <sound_int> <ox> <oy> <oz> <num_triggers>
        if len(toks) >= 9 and not toks[0].lstrip("-").replace(".", "", 1).isdigit():
            try:
                int(toks[1])
                float(toks[3])
            except ValueError:
                continue
            icon_id = toks[0]
            mesh_name = toks[2]
            if mesh_name and mesh_name != "0":
                refs[mesh_name].add(f"map_icons.txt:{icon_id}")
    return refs


def collect_meshes_txt_meshes(path: Path) -> Dict[str, Set[str]]:
    refs: Dict[str, Set[str]] = defaultdict(set)
    if not path.is_file():
        return refs
    with path.open("r", encoding="utf-8", errors="replace") as f:
        for line in f:
            s = line.strip()
            if not s.startswith("mesh_"):
                continue
            toks = s.split()
            if len(toks) >= 3:
                mname = toks[2]
                if mname and mname != "0":
                    refs[mname].add(f"meshes.txt:{toks[0]}")
    return refs


def collect_particle_systems_meshes(path: Path) -> Dict[str, Set[str]]:
    refs: Dict[str, Set[str]] = defaultdict(set)
    if not path.is_file():
        return refs
    with path.open("r", encoding="utf-8", errors="replace") as f:
        for line in f:
            s = line.strip()
            if not s.startswith("psys_"):
                continue
            toks = s.split()
            if len(toks) >= 3:
                mname = toks[2]
                if mname and mname != "0":
                    refs[mname].add(f"particle_systems.txt:{toks[0]}")
    return refs


def collect_skins_meshes(path: Path) -> Dict[str, Set[str]]:
    refs: Dict[str, Set[str]] = defaultdict(set)
    if not path.is_file():
        return refs
    tokens = path.read_text(encoding="utf-8", errors="replace").split()
    # Header: skins_file version 1 <num_skins>
    if len(tokens) < 4 or tokens[0] != "skins_file":
        return refs
    i = 3
    try:
        num_skins = int(tokens[i])
        i += 1
    except (ValueError, IndexError):
        return refs

    for _ in range(num_skins):
        if i + 5 >= len(tokens):
            break
        skin_name = tokens[i]
        # skin_name, flags
        i += 2
        # body, calf, hand
        for m in tokens[i:i + 3]:
            if m and m != "0":
                refs[m].add(f"skins.txt:{skin_name}")
        i += 3
        # head_mesh, num_face_keys
        head_mesh = tokens[i]
        if head_mesh and head_mesh != "0":
            refs[head_mesh].add(f"skins.txt:{skin_name}")
        i += 1
        num_face_keys = int(tokens[i])
        i += 1
        # Each face key has 6 tokens: key_id, comp_id, unknown, min, max, label
        i += num_face_keys * 6
        # hair meshes
        num_hair = int(tokens[i])
        i += 1
        for m in tokens[i:i + num_hair]:
            if m and m != "0":
                refs[m].add(f"skins.txt:{skin_name}:hair")
        i += num_hair
        # beard meshes
        num_beard = int(tokens[i])
        i += 1
        for m in tokens[i:i + num_beard]:
            if m and m != "0":
                refs[m].add(f"skins.txt:{skin_name}:beard")
        i += num_beard
        # Skip hair materials
        n_hm = int(tokens[i]); i += 1 + n_hm
        # Skip beard materials
        n_bm = int(tokens[i]); i += 1 + n_bm
        # Skip face textures
        n_ft = int(tokens[i]); i += 1
        for _ft in range(n_ft):
            # tex_name, color, n_hair_mats, n_hair_colors
            i += 2
            nhm = int(tokens[i]); i += 1
            nhc = int(tokens[i]); i += 1
            i += nhm + nhc
        # Skip voices
        n_voices = int(tokens[i]); i += 1 + n_voices * 2
        # Skip skeleton + scale + blood particles (2)
        i += 4
        # Skip constraints
        n_con = int(tokens[i]); i += 1
        for _c in range(n_con):
            # val, comp, n_pairs, pairs*(float, int)
            i += 2
            npairs = int(tokens[i]); i += 1
            i += npairs * 2
    return refs


def collect_sco_references(
    scene_obj_dir: Path,
    prop_to_mesh: Dict[str, str],
    all_known_meshes_lower: Set[str],
) -> Tuple[Dict[str, Set[str]], int]:
    """
    Extract prop/mesh strings from binary SceneObj/*.sco files.
    Warband .sco stores length-prefixed ASCII strings (u32 len + bytes) for scene_prop / flora / item names.
    """
    refs: Dict[str, Set[str]] = defaultdict(set)
    sco_count = 0
    if not scene_obj_dir.is_dir():
        return refs, sco_count

    sco_cand_re = re.compile(rb"[\x02-\x50]\x00\x00\x00([A-Za-z][A-Za-z0-9_.\-]{1,79})")

    for entry in sorted(scene_obj_dir.iterdir(), key=lambda p: p.name.lower()):
        if not entry.is_file() or not entry.name.lower().endswith(".sco"):
            continue
        sco_count += 1
        try:
            data = entry.read_bytes()
        except OSError:
            continue

        # Parse length-prefixed ASCII strings inside .sco using C-level regex
        found_names: Set[str] = set()
        for m in sco_cand_re.finditer(data):
            slen = m.group(0)[0]
            cand = m.group(1)
            if len(cand) >= slen:
                found_names.add(cand[:slen].decode("ascii"))

        for name in found_names:
            if name in prop_to_mesh:
                mesh_name = prop_to_mesh[name]
                refs[mesh_name].add(f"SceneObj/{entry.name}:prop={name}")
            elif name.lower() in all_known_meshes_lower:
                refs[name].add(f"SceneObj/{entry.name}:direct")

    return refs, sco_count


# ---------------------------------------------------------------------------
# 5. Sounds Audit
# ---------------------------------------------------------------------------

def audit_sounds(sounds_txt: Path, sounds_dir: Path) -> Dict[str, Any]:
    res: Dict[str, Any] = {
        "sounds_txt_entries": 0,
        "sounds_dir_files": 0,
        "exact_matches": 0,
        "case_mismatches": [],
        "missing_in_mod_sounds": [],
        "unreferenced_mod_sounds": [],
    }
    actual_files: List[str] = []
    if sounds_dir.is_dir():
        actual_files = sorted(p.name for p in sounds_dir.iterdir() if p.is_file())
    res["sounds_dir_files"] = len(actual_files)
    actual_set = set(actual_files)
    actual_lower_map: Dict[str, List[str]] = defaultdict(list)
    for fn in actual_files:
        actual_lower_map[fn.lower()].append(fn)

    referenced: List[str] = []
    if sounds_txt.is_file():
        lines = sounds_txt.read_text(encoding="utf-8", errors="replace").splitlines()
        if len(lines) >= 2:
            try:
                num_files = int(lines[1].strip())
            except ValueError:
                num_files = 0
            for ln in lines[2:2 + num_files]:
                toks = ln.strip().split()
                if toks:
                    referenced.append(toks[0])

    res["sounds_txt_entries"] = len(referenced)
    ref_lower_set = {r.lower() for r in referenced}

    for fn in referenced:
        if fn in actual_set:
            res["exact_matches"] += 1
        elif fn.lower() in actual_lower_map:
            res["case_mismatches"].append({
                "referenced": fn,
                "actual_files": actual_lower_map[fn.lower()],
            })
        else:
            res["missing_in_mod_sounds"].append(fn)

    res["unreferenced_mod_sounds"] = [
        fn for fn in actual_files if fn.lower() not in ref_lower_set
    ]
    return res


# ---------------------------------------------------------------------------
# 6. Extended Cross-Audit Helpers (P1 Recon)
# ---------------------------------------------------------------------------

MATERIAL_COMPARE_FIELDS = (
    "flags",
    "shader",
    "diffuseA",
    "diffuseB",
    "bump",
    "enviro",
    "specular",
    "spec_r",
    "spec_g",
    "spec_b",
    "coeff",
)

SHADER_COMPARE_FIELDS = ("flags", "requires", "technique", "fallback")


def _index_dds_dir(d: Path) -> Tuple[Set[str], Dict[str, str], Dict[str, List[str]], Dict[str, List[str]]]:
    exact_names: Set[str] = set()
    exact_stems: Dict[str, str] = {}
    lower_names: Dict[str, List[str]] = defaultdict(list)
    lower_stems: Dict[str, List[str]] = defaultdict(list)
    if not d.is_dir():
        return exact_names, exact_stems, lower_names, lower_stems
    for entry in sorted(d.iterdir(), key=lambda p: p.name.lower()):
        if not entry.is_file() or not entry.name.lower().endswith(".dds"):
            continue
        fn = entry.name
        stem = Path(fn).stem
        exact_names.add(fn)
        exact_stems[stem] = fn
        lower_names[fn.lower()].append(fn)
        lower_stems[stem.lower()].append(fn)
    return exact_names, exact_stems, lower_names, lower_stems


def _parse_brf_material_textures_only(brf_path: Path) -> Set[str]:
    """Fast scan of material texture slots in a BRF (skips mesh/body/skeleton heuristics)."""
    out: Set[str] = set()
    if not brf_path.is_file():
        return out
    try:
        data = brf_path.read_bytes()
    except OSError:
        return out
    if len(data) < 8:
        return out
    needle = b"\x08\x00\x00\x00material"
    idx = data.find(needle)
    if idx == -1:
        return out
    is_warband = data[:10] == b"\x06\x00\x00\x00rfver "
    while idx != -1:
        data_start = idx + len(needle)
        if data_start + 4 <= len(data):
            cnt = struct.unpack_from("<I", data, data_start)[0]
            if 0 <= cnt <= 50000:
                try:
                    mats, new_pos = _parse_materials_exact(data, data_start, is_warband)
                    for m in mats:
                        for slot in ("diffuseA", "diffuseB", "bump", "enviro", "specular"):
                            tv = m.get(slot, "")
                            if tv and tv.lower() not in ("none", "0"):
                                tl = tv.lower()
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


def _collect_font_data_textures(font_xml: Path) -> Set[str]:
    refs: Set[str] = set()
    if not font_xml.is_file():
        return refs
    refs.add("font.dds")
    refs.add("font")
    try:
        txt = font_xml.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return refs
    for m in re.finditer(r"([A-Za-z0-9_.\-]+\.dds)", txt, re.IGNORECASE):
        fn = m.group(1).lower()
        refs.add(fn)
        refs.add(fn[:-4])
    for m in re.finditer(r'page\s*=\s*"(\d+)"', txt):
        pg = m.group(1)
        refs.add(f"font_{pg}.dds")
        refs.add(f"font_{pg}")
    return refs


def _parse_gl_techniques(techniques_xml: Path) -> Tuple[Set[str], Dict[str, str]]:
    exact: Set[str] = set()
    lower_map: Dict[str, str] = {}
    if not techniques_xml.is_file():
        return exact, lower_map
    try:
        tree = ET.parse(techniques_xml)
        for elem in tree.getroot().iter("technique"):
            name = elem.attrib.get("name", "").strip()
            if name:
                exact.add(name)
                lower_map[name.lower()] = name
    except Exception:
        txt = techniques_xml.read_text(encoding="utf-8", errors="replace")
        for m in re.finditer(r'<technique\s+name="([^"]+)"', txt):
            name = m.group(1).strip()
            if name:
                exact.add(name)
                lower_map[name.lower()] = name
    return exact, lower_map


def _suggest_shader_mapping(
    shader_name: str,
    mmz_entry: Optional[Dict[str, Any]],
    core_shaders_lower: Set[str],
    gl_tech_lower: Dict[str, str],
) -> str:
    known_map = {
        "iron_shader": "specular_shader",
        "iron_shader_skin": "specular_shader_skin",
        "bump_static": "bumpmap_interior",
        "earthenvmap": "envmap_shader",
    }
    sl = shader_name.lower()
    if sl in known_map:
        return known_map[sl]
    if mmz_entry:
        tech = mmz_entry.get("technique", "")
        if tech and tech.lower() in gl_tech_lower:
            return f"technique_exists_in_GLShaders:{gl_tech_lower[tech.lower()]}"
        fb = mmz_entry.get("fallback", "")
        if fb and (fb.lower() in core_shaders_lower or fb.lower() in gl_tech_lower):
            return fb
    has_skin = "skin" in sl and "noskin" not in sl
    has_bump = "bump" in sl and "nobump" not in sl
    has_specmap = "specmap" in sl or ("spec" in sl and "nospec" not in sl)
    if "particle" in sl or "smoke" in sl:
        return "soft_particle_add" if "add" in sl else "soft_particle_modulate"
    if "flora" in sl or "tree" in sl or "leaf" in sl:
        return "flora_shader"
    if "grass" in sl:
        return "grass_shader"
    if "water" in sl:
        return "water_shader"
    if "hair" in sl:
        return "hair_shader"
    if "face" in sl:
        return "faceshader_high_specular"
    if "env" in sl or "metal" in sl or "iron" in sl:
        return "specular_shader_skin" if has_skin else "envmap_shader"
    if has_skin:
        if has_bump:
            return "standart_skin_bump_specmap_high" if has_specmap else "standart_skin_bump_nospec"
        return "standart_skin_nobump_specmap" if has_specmap else "standart_skin_nobump_nospec"
    if has_bump:
        return "standart_noskin_bump_specmap_high" if has_specmap else "standart_noskin_bump_nospec"
    return "standart_noskin_nobump_specmap" if has_specmap else "standart_noskin_nobump_nospec"


def _is_ui_or_skybox_dds(filename: str) -> bool:
    low = filename.lower()
    return (
        low.startswith("skybox_")
        or low.startswith("font")
        or low.startswith("ui")
        or low.startswith("cursor")
        or low.startswith("loadscreen")
    )


def _file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _compare_brf_pair(mod_parsed: Dict[str, Any], target_parsed: Dict[str, Any], target_label: str) -> Dict[str, Any]:
    mod_meshes_l = {m.lower(): m for m in mod_parsed["meshes"]}
    tgt_meshes_l = {m.lower(): m for m in target_parsed["meshes"]}

    mod_mats_l = {m["name"].lower(): m for m in mod_parsed["materials"]}
    tgt_mats_l = {m["name"].lower(): m for m in target_parsed["materials"]}

    mod_tex_l = {t["name"].lower(): t for t in mod_parsed["textures_detail"]}
    tgt_tex_l = {t["name"].lower(): t for t in target_parsed["textures_detail"]}

    mod_sh_l = {s["name"].lower(): s for s in mod_parsed["shaders_detail"]}
    tgt_sh_l = {s["name"].lower(): s for s in target_parsed["shaders_detail"]}

    only_in_mod = {
        "meshes": sorted(mod_meshes_l[k] for k in mod_meshes_l if k not in tgt_meshes_l),
        "materials": sorted(mod_mats_l[k]["name"] for k in mod_mats_l if k not in tgt_mats_l),
        "textures": sorted(mod_tex_l[k]["name"] for k in mod_tex_l if k not in tgt_tex_l),
        "shaders": sorted(mod_sh_l[k]["name"] for k in mod_sh_l if k not in tgt_sh_l),
    }
    only_in_target_count = {
        "meshes": sum(1 for k in tgt_meshes_l if k not in mod_meshes_l),
        "materials": sum(1 for k in tgt_mats_l if k not in mod_mats_l),
        "textures": sum(1 for k in tgt_tex_l if k not in mod_tex_l),
        "shaders": sum(1 for k in tgt_sh_l if k not in mod_sh_l),
    }

    param_diffs: List[Dict[str, Any]] = []
    for k in sorted(set(mod_mats_l.keys()) & set(tgt_mats_l.keys())):
        mm = mod_mats_l[k]
        tm = tgt_mats_l[k]
        diffs = [f for f in MATERIAL_COMPARE_FIELDS if mm.get(f) != tm.get(f)]
        if diffs:
            param_diffs.append({
                "kind": "material",
                "compared_against": target_label,
                "name": mm["name"],
                "diff_fields": diffs,
                "mod": mm,
                "target": tm,
            })
    for k in sorted(set(mod_tex_l.keys()) & set(tgt_tex_l.keys())):
        mt = mod_tex_l[k]
        tt = tgt_tex_l[k]
        if mt.get("flags") != tt.get("flags"):
            param_diffs.append({
                "kind": "texture",
                "compared_against": target_label,
                "name": mt["name"],
                "diff_fields": ["flags"],
                "mod": mt,
                "target": tt,
            })
    for k in sorted(set(mod_sh_l.keys()) & set(tgt_sh_l.keys())):
        ms = mod_sh_l[k]
        ts = tgt_sh_l[k]
        diffs = [f for f in SHADER_COMPARE_FIELDS if ms.get(f) != ts.get(f)]
        if diffs:
            param_diffs.append({
                "kind": "shader",
                "compared_against": target_label,
                "name": ms["name"],
                "diff_fields": diffs,
                "mod": ms,
                "target": ts,
            })

    return {
        "target": target_label,
        "only_in_mod": only_in_mod,
        "only_in_target_count": only_in_target_count,
        "param_diffs": param_diffs,
    }


# ---------------------------------------------------------------------------
# Main Audit Orchestrator
# ---------------------------------------------------------------------------

def run_audit(root: Path, game_root: Optional[Path] = None) -> Dict[str, Any]:
    if game_root is None:
        game_root = root.parent.parent
    textures_dir = root / "Textures"
    resource_dir = root / "Resource"
    scene_obj_dir = root / "SceneObj"
    sounds_dir = root / "Sounds"

    # 1. DDS Scan
    dds_report = scan_dds(textures_dir)

    # 2. module.ini + BRF Parse
    ini_info = parse_module_ini(root / "module.ini")
    load_mod_list = ini_info["load_mod_resource"]
    load_native_list = ini_info["load_resource"]
    load_mod_lower = {x.lower() for x in load_mod_list}
    load_native_lower = {x.lower() for x in load_native_list}

    brf_records: List[Dict[str, Any]] = []
    loaded_brfs: List[Dict[str, Any]] = []
    unloaded_brfs: List[Dict[str, Any]] = []

    if resource_dir.is_dir():
        for entry in sorted(resource_dir.iterdir(), key=lambda p: p.name.lower()):
            if not entry.is_file() or not entry.name.lower().endswith(".brf"):
                continue
            parsed = parse_brf_file(entry)
            stem_l = entry.stem.lower()
            if stem_l in load_mod_lower:
                parsed["load_status"] = "loaded_mod"
                loaded_brfs.append(parsed)
            elif stem_l in load_native_lower:
                # Note: load_resource loads from CommonRes, not mod Resource/, unless engine fallback
                parsed["load_status"] = "load_resource_only_in_ini"
                unloaded_brfs.append(parsed)
            else:
                parsed["load_status"] = "unloaded"
                unloaded_brfs.append(parsed)
            brf_records.append(parsed)

    # Build lookup maps from BRFs
    loaded_meshes_exact: Dict[str, Set[str]] = defaultdict(set)
    loaded_meshes_base_lower: Dict[str, Set[str]] = defaultdict(set)
    for b in loaded_brfs:
        for m in b["meshes"]:
            loaded_meshes_exact[m].add(b["file"])
            loaded_meshes_base_lower[mesh_base_name(m).lower()].add(b["file"])
            loaded_meshes_base_lower[m.lower()].add(b["file"])

    unloaded_meshes_base_lower: Dict[str, Set[str]] = defaultdict(set)
    for b in unloaded_brfs:
        for m in b["meshes"]:
            unloaded_meshes_base_lower[mesh_base_name(m).lower()].add(b["file"])
            unloaded_meshes_base_lower[m.lower()].add(b["file"])

    all_known_meshes_lower = set(loaded_meshes_base_lower.keys()) | set(unloaded_meshes_base_lower.keys())

    # 3. Reference Reverse Lookup
    merged_refs: Dict[str, Set[str]] = defaultdict(set)

    def merge(d: Dict[str, Set[str]]) -> None:
        for k, v in d.items():
            merged_refs[k].update(v)

    item_refs = collect_item_kinds_meshes(root / "item_kinds1.txt")
    prop_refs, prop_to_mesh = collect_scene_props_meshes(root / "scene_props.txt")
    icon_refs = collect_map_icons_meshes(root / "map_icons.txt")
    mesh_txt_refs = collect_meshes_txt_meshes(root / "meshes.txt")
    psys_refs = collect_particle_systems_meshes(root / "particle_systems.txt")
    skin_refs = collect_skins_meshes(root / "skins.txt")
    sco_refs, sco_file_count = collect_sco_references(scene_obj_dir, prop_to_mesh, all_known_meshes_lower)

    for d in (item_refs, prop_refs, icon_refs, mesh_txt_refs, psys_refs, skin_refs, sco_refs):
        merge(d)

    # Classify referenced meshes
    missing_maybe_native: List[Dict[str, Any]] = []
    only_in_unloaded_brf: List[Dict[str, Any]] = []
    found_in_loaded_count = 0

    referenced_unloaded_brf_files: Set[str] = set()

    for mname in sorted(merged_refs.keys()):
        m_low = mname.lower()
        m_base_low = mesh_base_name(mname).lower()
        in_loaded = (m_low in loaded_meshes_base_lower) or (m_base_low in loaded_meshes_base_lower)
        if in_loaded:
            found_in_loaded_count += 1
            continue
        unloaded_hits = unloaded_meshes_base_lower.get(m_low, set()) | unloaded_meshes_base_lower.get(m_base_low, set())
        sources_list = sorted(merged_refs[mname])
        if unloaded_hits:
            referenced_unloaded_brf_files.update(unloaded_hits)
            only_in_unloaded_brf.append({
                "mesh": mname,
                "defined_in_unloaded_brfs": sorted(unloaded_hits),
                "sources_count": len(sources_list),
                "sources_sample": sources_list[:10],
            })
        else:
            missing_maybe_native.append({
                "mesh": mname,
                "maybe_native": True,
                "sources_count": len(sources_list),
                "sources_sample": sources_list[:10],
            })

    # Also check if any loaded BRF mesh references a material defined only in an unloaded BRF
    loaded_mat_names_lower: Set[str] = set()
    for b in loaded_brfs:
        for mat in b["materials"]:
            loaded_mat_names_lower.add(mat["name"].lower())
    loaded_mesh_mats_lower: Set[str] = set()
    for b in loaded_brfs:
        for mm in b["mesh_materials"]:
            loaded_mesh_mats_lower.add(mm.lower())

    unloaded_brfs_mat_referenced: Set[str] = set()
    for b in unloaded_brfs:
        for mat in b["materials"]:
            if mat["name"].lower() in loaded_mesh_mats_lower and mat["name"].lower() not in loaded_mat_names_lower:
                unloaded_brfs_mat_referenced.add(b["file"])

    unreferenced_unloaded_brfs: List[Dict[str, Any]] = []
    for b in unloaded_brfs:
        if b["file"] not in referenced_unloaded_brf_files and b["file"] not in unloaded_brfs_mat_referenced:
            unreferenced_unloaded_brfs.append({
                "file": b["file"],
                "load_status": b["load_status"],
                "size_bytes": b["size_bytes"],
                "mesh_count": len(b["meshes"]),
                "material_count": len(b["materials"]),
                "texture_count": len(b["textures"]),
            })

    # 4. Texture References vs Textures/
    actual_tex_files: List[str] = []
    if textures_dir.is_dir():
        actual_tex_files = sorted(
            p.name for p in textures_dir.iterdir()
            if p.is_file() and p.name.lower().endswith(".dds")
        )
    actual_tex_exact_stems = {Path(fn).stem: fn for fn in actual_tex_files}
    actual_tex_exact_names = set(actual_tex_files)
    actual_tex_lower_map: Dict[str, List[str]] = defaultdict(list)
    actual_tex_lower_stem_map: Dict[str, List[str]] = defaultdict(list)
    for fn in actual_tex_files:
        actual_tex_lower_map[fn.lower()].append(fn)
        actual_tex_lower_stem_map[Path(fn).stem.lower()].append(fn)

    # Collect texture refs from loaded BRF materials
    mat_tex_refs: Dict[str, Set[str]] = defaultdict(set)
    for b in loaded_brfs:
        for mat in b["materials"]:
            for slot in ("diffuseA", "diffuseB", "bump", "enviro", "specular"):
                tval = mat.get(slot, "")
                if not tval or tval.lower() in ("none", "0"):
                    continue
                mat_tex_refs[tval].add(f"{b['file']}:{mat['name']}.{slot}")

    tex_exact_matches = 0
    tex_case_insensitive_matches = 0
    tex_linux_case_or_space_issues: List[Dict[str, Any]] = []
    tex_missing_in_mod_textures: List[Dict[str, Any]] = []
    referenced_actual_dds_lower: Set[str] = set()

    for tname in sorted(mat_tex_refs.keys()):
        # Material texture name may or may not include .dds
        has_ext = tname.lower().endswith(".dds")
        stem = Path(tname).stem if has_ext else tname
        expected_fn = tname if has_ext else f"{tname}.dds"

        exact_ok = (expected_fn in actual_tex_exact_names) or (stem in actual_tex_exact_stems)
        ci_hits = actual_tex_lower_map.get(expected_fn.lower(), []) or actual_tex_lower_stem_map.get(stem.lower(), [])
        ci_ok = len(ci_hits) > 0

        if exact_ok:
            tex_exact_matches += 1
        if ci_ok:
            tex_case_insensitive_matches += 1
            for h in ci_hits:
                referenced_actual_dds_lower.add(h.lower())

        has_space = (" " in tname) or any(" " in h for h in ci_hits)
        if (ci_ok and not exact_ok) or has_space:
            tex_linux_case_or_space_issues.append({
                "material_texture_ref": tname,
                "case_sensitive_match": exact_ok,
                "case_insensitive_matches": ci_hits,
                "has_space": has_space,
                "referenced_by_sample": sorted(mat_tex_refs[tname])[:5],
            })
        elif not ci_ok:
            tex_missing_in_mod_textures.append({
                "material_texture_ref": tname,
                "maybe_native": True,
                "referenced_by_sample": sorted(mat_tex_refs[tname])[:5],
            })

    # Orphan DDS files in Textures/ not referenced by any loaded material
    orphan_textures: List[Dict[str, Any]] = []
    orphan_textures_bytes = 0
    for fn in actual_tex_files:
        if fn.lower() not in referenced_actual_dds_lower:
            sz = (textures_dir / fn).stat().st_size
            orphan_textures_bytes += sz
            orphan_textures.append({"file": fn, "size_bytes": sz})
    orphan_textures.sort(key=lambda x: x["size_bytes"], reverse=True)

    # 5. Sounds Audit
    sounds_report = audit_sounds(root / "sounds.txt", sounds_dir)

    # 6. Disk Usage Breakdown
    backups_bytes, backups_count = dir_size_and_count(root / "backups")
    scene_archive_bytes, scene_archive_count = dir_size_and_count(root / "SceneObj_Archive")

    scene_obj_junk_files: List[Dict[str, Any]] = []
    scene_obj_junk_bytes = 0
    if scene_obj_dir.is_dir():
        for entry in sorted(scene_obj_dir.iterdir(), key=lambda p: p.name.lower()):
            if not entry.is_file():
                continue
            nl = entry.name.lower()
            if nl.endswith(".orig_pre_1794mig") or nl.endswith(".bak") or nl.endswith(".obj"):
                sz = entry.stat().st_size
                scene_obj_junk_bytes += sz
                scene_obj_junk_files.append({"file": entry.name, "size_bytes": sz})

    # Root historical backup txt files (*_20??_*.txt or *-20??_*.txt)
    root_backup_re = re.compile(r"^.+[-_]20\d{2}[_-].*\.txt$", re.IGNORECASE)
    root_backup_files: List[Dict[str, Any]] = []
    root_backup_bytes = 0
    for entry in sorted(root.iterdir(), key=lambda p: p.name.lower()):
        if entry.is_file() and root_backup_re.match(entry.name):
            sz = entry.stat().st_size
            root_backup_bytes += sz
            root_backup_files.append({"file": entry.name, "size_bytes": sz})

    unloaded_brf_bytes = sum(b["size_bytes"] for b in unloaded_brfs)

    disk_usage = {
        "backups_dir": {"files": backups_count, "size_bytes": backups_bytes},
        "scene_obj_archive_dir": {"files": scene_archive_count, "size_bytes": scene_archive_bytes},
        "scene_obj_junk": {
            "files": len(scene_obj_junk_files),
            "size_bytes": scene_obj_junk_bytes,
            "items": scene_obj_junk_files,
        },
        "root_historical_txt_backups": {
            "files": len(root_backup_files),
            "size_bytes": root_backup_bytes,
            "items": root_backup_files,
        },
        "unloaded_brfs": {
            "files": len(unloaded_brfs),
            "size_bytes": unloaded_brf_bytes,
        },
        "orphan_textures": {
            "files": len(orphan_textures),
            "size_bytes": orphan_textures_bytes,
        },
        "total_reclaimable_candidate_bytes": (
            backups_bytes
            + scene_archive_bytes
            + scene_obj_junk_bytes
            + root_backup_bytes
            + unloaded_brf_bytes
            + orphan_textures_bytes
        ),
    }

    # -----------------------------------------------------------------------
    # 7. P1 Cross-Audit Extensions (C1, C2, C3, Shader Audit, True Orphans)
    # -----------------------------------------------------------------------

    # 7a. true_missing_textures & space_or_case_texture_issues (full, untruncated)
    nat_exact_names, nat_exact_stems, nat_lower_names, nat_lower_stems = _index_dds_dir(game_root / "Textures")
    nathd_exact_names, nathd_exact_stems, nathd_lower_names, nathd_lower_stems = _index_dds_dir(game_root / "TexturesHD")

    mat_lower_to_mesh_count: Dict[str, int] = defaultdict(int)
    for b in loaded_brfs:
        for mm_l, cnt in b.get("mesh_material_counts", {}).items():
            mat_lower_to_mesh_count[mm_l] += cnt

    mat_tex_matnames: Dict[str, Set[str]] = defaultdict(set)
    mat_tex_brfs: Dict[str, Set[str]] = defaultdict(set)
    actual_dds_lower_to_refs: Dict[str, Set[str]] = defaultdict(set)
    for b in loaded_brfs:
        for mat in b["materials"]:
            for slot in ("diffuseA", "diffuseB", "bump", "enviro", "specular"):
                tval = mat.get(slot, "")
                if not tval or tval.lower() in ("none", "0"):
                    continue
                mat_tex_matnames[tval].add(mat["name"])
                mat_tex_brfs[tval].add(b["file"])

    true_missing_textures: List[Dict[str, Any]] = []
    space_or_case_texture_issues: List[Dict[str, Any]] = []

    for tname in sorted(mat_tex_refs.keys()):
        has_ext = tname.lower().endswith(".dds")
        stem = Path(tname).stem if has_ext else tname
        expected_fn = tname if has_ext else f"{tname}.dds"

        mod_exact = (expected_fn in actual_tex_exact_names) or (stem in actual_tex_exact_stems)
        mod_ci_hits = actual_tex_lower_map.get(expected_fn.lower(), []) or actual_tex_lower_stem_map.get(stem.lower(), [])
        for h in mod_ci_hits:
            actual_dds_lower_to_refs[h.lower()].update(mat_tex_refs[tname])

        nat_ci_hits = sorted(set(
            nat_lower_names.get(expected_fn.lower(), [])
            + nat_lower_stems.get(stem.lower(), [])
            + nathd_lower_names.get(expected_fn.lower(), [])
            + nathd_lower_stems.get(stem.lower(), [])
        ))

        if not mod_ci_hits and not nat_ci_hits:
            ref_mats = sorted(mat_tex_matnames[tname])
            true_missing_textures.append({
                "texture_ref": tname,
                "referenced_by": sorted(mat_tex_refs[tname]),
                "referenced_materials": ref_mats,
                "used_by_loaded_meshes_count": sum(mat_lower_to_mesh_count.get(m.lower(), 0) for m in ref_mats),
            })

        has_space = (" " in tname) or any(" " in h for h in mod_ci_hits) or any(" " in h for h in nat_ci_hits)
        if (mod_ci_hits and not mod_exact) or has_space:
            matched_files = [f"mod:{h}" for h in mod_ci_hits] + [f"native:{h}" for h in nat_ci_hits]
            space_or_case_texture_issues.append({
                "texture_ref": tname,
                "has_mod_file_exact": mod_exact,
                "has_mod_file_ci": len(mod_ci_hits) > 0,
                "has_native_file_ci": len(nat_ci_hits) > 0,
                "matched_files": matched_files,
                "has_space": has_space,
                "affected_brfs": sorted(mat_tex_brfs[tname]),
                "referenced_by": sorted(mat_tex_refs[tname]),
            })

    # 7b. duplicate_materials (cross-BRF in module.ini load order)
    load_order_map: Dict[str, int] = {}
    for idx, res_name in enumerate(load_mod_list):
        load_order_map[res_name.lower()] = idx

    loaded_brfs_ordered = sorted(
        loaded_brfs,
        key=lambda b: load_order_map.get(b["stem"].lower(), 999999),
    )
    mat_defs_by_lower: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for b in loaded_brfs_ordered:
        lo = load_order_map.get(b["stem"].lower(), -1)
        for m in b["materials"]:
            entry = dict(m)
            entry["brf"] = b["file"]
            entry["load_order"] = lo
            mat_defs_by_lower[m["name"].lower()].append(entry)

    dup_identical: List[Dict[str, Any]] = []
    dup_conflicts: List[Dict[str, Any]] = []
    for _mk in sorted(mat_defs_by_lower.keys()):
        defs = mat_defs_by_lower[_mk]
        distinct_brfs = {d["brf"] for d in defs}
        if len(distinct_brfs) <= 1:
            continue
        diff_fields = [f for f in MATERIAL_COMPARE_FIELDS if len({d.get(f) for d in defs}) > 1]
        if not diff_fields:
            dup_identical.append({
                "material_name": defs[-1]["name"],
                "brfs": [d["brf"] for d in defs],
                "count": len(defs),
            })
        else:
            dup_conflicts.append({
                "material_name": defs[-1]["name"],
                "winner_brf": defs[-1]["brf"],
                "diff_fields": diff_fields,
                "definitions": defs,
            })

    duplicate_materials = {
        "total_duplicate_names": len(dup_identical) + len(dup_conflicts),
        "identical_count": len(dup_identical),
        "conflict_count": len(dup_conflicts),
        "identical": dup_identical,
        "conflicts": dup_conflicts,
    }

    # 7c. shader_audit
    gl_techniques, gl_techniques_lower = _parse_gl_techniques(game_root / "GLShaders" / "techniques.xml")
    core_shaders_brf = game_root / "CommonRes" / "core_shaders.brf"
    core_shader_names: Set[str] = set()
    core_shader_names_lower: Set[str] = set()
    if core_shaders_brf.is_file():
        cs_parsed = parse_brf_file(core_shaders_brf)
        for s in cs_parsed["shaders_detail"]:
            core_shader_names.add(s["name"])
            core_shader_names_lower.add(s["name"].lower())

    mmz_shaders_defined: List[Dict[str, Any]] = []
    mmz_by_lower: Dict[str, Dict[str, Any]] = {}
    for b in brf_records:
        if b["file"].lower() == "mmz_shaders.brf":
            for s in b["shaders_detail"]:
                tech = s.get("technique", "")
                rec = dict(s)
                rec["technique_in_glshaders"] = tech in gl_techniques
                rec["technique_in_glshaders_ci"] = tech.lower() in gl_techniques_lower
                mmz_shaders_defined.append(rec)
                mmz_by_lower[s["name"].lower()] = rec
            break

    shader_mat_usage: Dict[str, Dict[str, Any]] = {}
    all_loaded_mat_shaders_lower: Set[str] = set()
    for b in loaded_brfs:
        for m in b["materials"]:
            sh = m.get("shader", "")
            if not sh:
                continue
            sh_l = sh.lower()
            all_loaded_mat_shaders_lower.add(sh_l)
            if sh_l in core_shader_names_lower or sh_l in gl_techniques_lower:
                continue
            if sh not in shader_mat_usage:
                mmz_e = mmz_by_lower.get(sh_l)
                shader_mat_usage[sh] = {
                    "shader": sh,
                    "defined_in_mmz_shaders": mmz_e is not None,
                    "mmz_technique": mmz_e.get("technique") if mmz_e else None,
                    "mmz_technique_in_glshaders": mmz_e.get("technique_in_glshaders", False) if mmz_e else False,
                    "mmz_fallback": mmz_e.get("fallback") if mmz_e else None,
                    "material_count": 0,
                    "affected_brfs": set(),
                    "sample_materials": [],
                    "suggested_mapping": _suggest_shader_mapping(sh, mmz_e, core_shader_names_lower, gl_techniques_lower),
                }
            entry = shader_mat_usage[sh]
            entry["material_count"] += 1
            entry["affected_brfs"].add(b["file"])
            if len(entry["sample_materials"]) < 10:
                entry["sample_materials"].append(f"{b['file']}:{m['name']}")

    non_native_material_shaders = []
    for sh_key in sorted(shader_mat_usage.keys(), key=lambda k: (-shader_mat_usage[k]["material_count"], k.lower())):
        e = shader_mat_usage[sh_key]
        e["affected_brfs"] = sorted(e["affected_brfs"])
        non_native_material_shaders.append(e)

    shader_audit = {
        "gl_techniques_count": len(gl_techniques),
        "core_shaders_count": len(core_shader_names),
        "mmz_shaders_defined_count": len(mmz_shaders_defined),
        "mmz_shaders_missing_in_glshaders_count": sum(1 for x in mmz_shaders_defined if not x["technique_in_glshaders"]),
        "mmz_shaders_defined": mmz_shaders_defined,
        "non_native_material_shaders_count": len(non_native_material_shaders),
        "non_native_material_shaders": non_native_material_shaders,
    }

    # 7d. unloaded_core_env_flora_diff
    target_six_brfs = [
        "core_materials.brf",
        "core_pictures.brf",
        "core_textures.brf",
        "core_ui_meshes.brf",
        "env_materials.brf",
        "flora_materials.brf",
    ]
    brf_by_lower = {b["file"].lower(): b for b in brf_records}
    merged_refs_lower = {k.lower(): sorted(v)[:5] for k, v in merged_refs.items()}
    merged_refs_base_lower = {mesh_base_name(k).lower(): sorted(v)[:5] for k, v in merged_refs.items()}
    mat_tex_refs_lower = {Path(k).stem.lower(): sorted(v)[:5] for k, v in mat_tex_refs.items()}

    unloaded_core_env_flora_diff: List[Dict[str, Any]] = []
    for fname in target_six_brfs:
        mod_path = resource_dir / fname
        if not mod_path.is_file():
            unloaded_core_env_flora_diff.append({"file": fname, "exists_in_mod": False})
            continue
        mod_parsed = brf_by_lower.get(fname.lower()) or parse_brf_file(mod_path)
        mod_sha = _file_sha256(mod_path)

        targets: List[Tuple[str, Path, bool]] = []
        p_common = game_root / "CommonRes" / fname
        if p_common.is_file():
            targets.append((f"CommonRes/{fname}", p_common, True))
        p_gres = game_root / "Resource" / fname
        if p_gres.is_file():
            targets.append((f"game/Resource/{fname}", p_gres, True))
        if fname == "flora_materials.brf":
            p_flora1815 = resource_dir / "flora_1815_materials.brf"
            if p_flora1815.is_file():
                targets.append(("mod/Resource/flora_1815_materials.brf", p_flora1815, False))

        sha_equal_native = False
        compared_against: List[str] = []
        per_target: List[Dict[str, Any]] = []
        all_param_diffs: List[Dict[str, Any]] = []

        # Track items present in ANY target so only_in_mod reflects truly unique items
        seen_in_any_target: Dict[str, Set[str]] = {
            "meshes": set(),
            "materials": set(),
            "textures": set(),
            "shaders": set(),
        }

        for tlabel, tpath, is_native in targets:
            compared_against.append(tlabel)
            t_sha = _file_sha256(tpath)
            if is_native and t_sha == mod_sha:
                sha_equal_native = True
            t_parsed = brf_by_lower.get(tpath.name.lower()) if tpath.parent == resource_dir else parse_brf_file(tpath)
            seen_in_any_target["meshes"].update(m.lower() for m in t_parsed["meshes"])
            seen_in_any_target["materials"].update(m["name"].lower() for m in t_parsed["materials"])
            seen_in_any_target["textures"].update(t["name"].lower() for t in t_parsed["textures_detail"])
            seen_in_any_target["shaders"].update(s["name"].lower() for s in t_parsed["shaders_detail"])

            cmp_res = _compare_brf_pair(mod_parsed, t_parsed, tlabel)
            cmp_res["sha256_equal"] = (t_sha == mod_sha)
            per_target.append(cmp_res)
            all_param_diffs.extend(cmp_res["param_diffs"])

        only_in_mod = {
            "meshes": sorted(m for m in mod_parsed["meshes"] if m.lower() not in seen_in_any_target["meshes"]),
            "materials": sorted(m["name"] for m in mod_parsed["materials"] if m["name"].lower() not in seen_in_any_target["materials"]),
            "textures": sorted(t["name"] for t in mod_parsed["textures_detail"] if t["name"].lower() not in seen_in_any_target["textures"]),
            "shaders": sorted(s["name"] for s in mod_parsed["shaders_detail"] if s["name"].lower() not in seen_in_any_target["shaders"]),
        }

        # Check whether only_in_mod items are referenced by loaded BRFs or txt
        ref_hits: Dict[str, List[Dict[str, Any]]] = {
            "meshes": [],
            "materials": [],
            "textures": [],
            "shaders": [],
        }
        for m in only_in_mod["meshes"]:
            ml = m.lower()
            mbl = mesh_base_name(m).lower()
            src = merged_refs_lower.get(ml) or merged_refs_base_lower.get(mbl)
            if src:
                ref_hits["meshes"].append({"name": m, "sources_sample": src})
        for mat_name in only_in_mod["materials"]:
            if mat_name.lower() in loaded_mesh_mats_lower:
                ref_hits["materials"].append({"name": mat_name, "used_by_loaded_mesh_count": mat_lower_to_mesh_count.get(mat_name.lower(), 0)})
        for tex_name in only_in_mod["textures"]:
            tl = Path(tex_name).stem.lower()
            if tl in mat_tex_refs_lower:
                ref_hits["textures"].append({"name": tex_name, "sources_sample": mat_tex_refs_lower[tl]})
        for sh_name in only_in_mod["shaders"]:
            if sh_name.lower() in all_loaded_mat_shaders_lower:
                ref_hits["shaders"].append({"name": sh_name})

        primary_only_in_target_count = per_target[0]["only_in_target_count"] if per_target else {"meshes": 0, "materials": 0, "textures": 0, "shaders": 0}
        unloaded_core_env_flora_diff.append({
            "file": fname,
            "mod_size_bytes": mod_parsed["size_bytes"],
            "sha256_equal_to_native": sha_equal_native,
            "compared_against": compared_against,
            "only_in_mod": only_in_mod,
            "only_in_target_count": primary_only_in_target_count,
            "param_diffs": all_param_diffs,
            "referenced_by_mod_loaded": ref_hits,
            "per_target_summary": [
                {
                    "target": pt["target"],
                    "sha256_equal": pt["sha256_equal"],
                    "only_in_mod_counts": {k: len(v) for k, v in pt["only_in_mod"].items()},
                    "only_in_target_count": pt["only_in_target_count"],
                    "param_diff_count": len(pt["param_diffs"]),
                }
                for pt in per_target
            ],
        })

    # 7e. true_orphans_and_dds_fix_targets
    native_all_dds_lower = set(nat_lower_names.keys()) | set(nathd_lower_names.keys())
    font_tex_lower = _collect_font_data_textures(root / "Data" / "font_data.xml")

    # Collect texture refs from CommonRes/*.brf loaded via module.ini load_resource
    commonres_dir = game_root / "CommonRes"
    commonres_file_map: Dict[str, Path] = {}
    if commonres_dir.is_dir():
        for entry in commonres_dir.iterdir():
            if entry.is_file() and entry.name.lower().endswith(".brf"):
                commonres_file_map[entry.stem.lower()] = entry
    commonres_mat_tex_lower: Set[str] = set()
    for res_name in load_native_list:
        p = commonres_file_map.get(res_name.lower())
        if p:
            commonres_mat_tex_lower.update(_parse_brf_material_textures_only(p))

    true_orphans: List[Dict[str, Any]] = []
    excluded_native_override_count = 0
    excluded_font_count = 0
    excluded_commonres_ref_count = 0
    for item in orphan_textures:
        fn_low = item["file"].lower()
        stem_low = Path(fn_low).stem
        if fn_low in native_all_dds_lower:
            excluded_native_override_count += 1
            continue
        if fn_low in font_tex_lower or stem_low in font_tex_lower:
            excluded_font_count += 1
            continue
        if fn_low in commonres_mat_tex_lower or stem_low in commonres_mat_tex_lower:
            excluded_commonres_ref_count += 1
            continue
        true_orphans.append(item)

    referenced_no_mipmaps: List[Dict[str, Any]] = []
    for rec in dds_report["no_mipmaps"]:
        fn_low = rec["file"].lower()
        if fn_low in actual_dds_lower_to_refs and not _is_ui_or_skybox_dds(rec["file"]):
            out_rec = dict(rec)
            out_rec["referenced_by"] = sorted(actual_dds_lower_to_refs[fn_low])
            referenced_no_mipmaps.append(out_rec)

    referenced_non_power_of_two: List[Dict[str, Any]] = []
    for rec in dds_report["non_power_of_two"]:
        fn_low = rec["file"].lower()
        if fn_low in actual_dds_lower_to_refs and not _is_ui_or_skybox_dds(rec["file"]):
            out_rec = dict(rec)
            out_rec["referenced_by"] = sorted(actual_dds_lower_to_refs[fn_low])
            referenced_non_power_of_two.append(out_rec)

    true_orphans_and_dds_fix_targets = {
        "true_orphan_textures": {
            "true_orphan_count": len(true_orphans),
            "true_orphan_total_bytes": sum(x["size_bytes"] for x in true_orphans),
            "excluded_native_override_count": excluded_native_override_count,
            "excluded_font_count": excluded_font_count,
            "excluded_commonres_ref_count": excluded_commonres_ref_count,
            "top_30_by_size": true_orphans[:30],
        },
        "referenced_no_mipmaps_count": len(referenced_no_mipmaps),
        "referenced_no_mipmaps": referenced_no_mipmaps,
        "referenced_non_power_of_two_count": len(referenced_non_power_of_two),
        "referenced_non_power_of_two": referenced_non_power_of_two,
    }

    # Assemble final JSON report
    report = {
        "mod_root": str(root.resolve()),
        "game_root": str(game_root.resolve()),
        "dds_audit": dds_report,
        "brf_audit": {
            "parser_precision_note": (
                "texture, material, and shader sections are parsed structurally (exact binary layout). "
                "mesh, body, skeleton, and skeleton_anim sections use section-bounded binary header heuristics; "
                "any count discrepancies vs declared section counts are logged in per-BRF parse_notes."
            ),
            "module_ini_load_mod_resource_count": len(load_mod_list),
            "module_ini_load_resource_count": len(load_native_list),
            "total_brfs_in_resource_dir": len(brf_records),
            "loaded_mod_brfs_count": len(loaded_brfs),
            "unloaded_brfs_count": len(unloaded_brfs),
            "brfs": [
                {
                    "file": b["file"],
                    "load_status": b["load_status"],
                    "size_bytes": b["size_bytes"],
                    "section_counts": b["section_counts"],
                    "meshes": b["meshes"],
                    "materials": [m["name"] for m in b["materials"]],
                    "materials_detail": b["materials"],
                    "textures": b["textures"],
                    "shaders": b["shaders"],
                    "shaders_detail": b["shaders_detail"],
                    "bodies": b["bodies"],
                    "skeletons": b["skeletons"],
                    "skeleton_anims": b["skeleton_anims"],
                    "parse_notes": b["parse_notes"],
                }
                for b in brf_records
            ],
        },
        "mesh_references": {
            "source_counts": {
                "item_kinds1.txt": len(item_refs),
                "scene_props.txt": len(prop_refs),
                "troops.txt": 0,
                "troops_note": "troops.txt references item indices and skin IDs rather than direct mesh names (face/skin excluded per spec)",
                "map_icons.txt": len(icon_refs),
                "meshes.txt": len(mesh_txt_refs),
                "particle_systems.txt": len(psys_refs),
                "skins.txt": len(skin_refs),
                "SceneObj_sco_files_scanned": sco_file_count,
                "SceneObj_sco_unique_meshes": len(sco_refs),
            },
            "total_unique_referenced_meshes": len(merged_refs),
            "found_in_loaded_brfs_count": found_in_loaded_count,
            "missing_maybe_native_count": len(missing_maybe_native),
            "missing_maybe_native": missing_maybe_native,
            "only_in_unloaded_brf_count": len(only_in_unloaded_brf),
            "only_in_unloaded_brf": only_in_unloaded_brf,
            "unreferenced_unloaded_brfs_count": len(unreferenced_unloaded_brfs),
            "unreferenced_unloaded_brfs": unreferenced_unloaded_brfs,
        },
        "texture_references": {
            "total_loaded_material_texture_refs": len(mat_tex_refs),
            "case_sensitive_matches": tex_exact_matches,
            "case_insensitive_matches": tex_case_insensitive_matches,
            "linux_case_or_space_issues_count": len(tex_linux_case_or_space_issues),
            "linux_case_or_space_issues": tex_linux_case_or_space_issues,
            "missing_in_mod_textures_count": len(tex_missing_in_mod_textures),
            "missing_in_mod_textures": tex_missing_in_mod_textures,
            "orphan_textures_count": len(orphan_textures),
            "orphan_textures_total_bytes": orphan_textures_bytes,
            "orphan_textures": orphan_textures,
        },
        "sounds_audit": sounds_report,
        "disk_usage": disk_usage,
        "true_missing_textures": true_missing_textures,
        "space_or_case_texture_issues": space_or_case_texture_issues,
        "duplicate_materials": duplicate_materials,
        "unloaded_core_env_flora_diff": unloaded_core_env_flora_diff,
        "shader_audit": shader_audit,
        "true_orphans_and_dds_fix_targets": true_orphans_and_dds_fix_targets,
    }
    return report


def print_summary(report: Dict[str, Any]) -> None:
    dds = report["dds_audit"]
    brf = report["brf_audit"]
    mref = report["mesh_references"]
    tref = report["texture_references"]
    snd = report["sounds_audit"]
    du = report["disk_usage"]

    print("=== Warband Asset Audit Summary ===")
    print(
        f"[1. DDS] total={dds['total_dds_files']} ({fmt_bytes(dds['total_dds_bytes'])}) | "
        f">2048={len(dds['oversized_gt_2048'])} | non-POT={len(dds['non_power_of_two'])} | "
        f"no-mip={len(dds['no_mipmaps'])} | non-DXT1/3/5={len(dds['non_dxt135'])} | "
        f"invalid={len(dds['invalid_dds'])}"
    )
    if dds["top_30_by_size"]:
        top3 = ", ".join(
            f"{x['file']}({x['width']}x{x['height']},{x['format']},{fmt_bytes(x['size_bytes'])})"
            for x in dds["top_30_by_size"][:3]
        )
        print(f"  Top DDS: {top3}")

    print(
        f"[2. BRF] Resource/*.brf={brf['total_brfs_in_resource_dir']} | "
        f"loaded_mod={brf['loaded_mod_brfs_count']} | unloaded={brf['unloaded_brfs_count']}"
    )
    print(
        f"[3. Mesh Refs] unique={mref['total_unique_referenced_meshes']} | "
        f"in_loaded={mref['found_in_loaded_brfs_count']} | "
        f"3a_maybe_native={mref['missing_maybe_native_count']} | "
        f"3b_only_in_unloaded_brf={mref['only_in_unloaded_brf_count']} | "
        f"3c_unreferenced_unloaded_brfs={mref['unreferenced_unloaded_brfs_count']}"
    )
    if mref["only_in_unloaded_brf"]:
        sample_3b = ", ".join(
            f"{x['mesh']}@{','.join(x['defined_in_unloaded_brfs'])}"
            for x in mref["only_in_unloaded_brf"][:8]
        )
        print(f"  3b Sample: {sample_3b}")

    print(
        f"[4. Textures] mat_refs={tref['total_loaded_material_texture_refs']} | "
        f"case_exact={tref['case_sensitive_matches']} | case_ci={tref['case_insensitive_matches']} | "
        f"linux_case_or_space={tref['linux_case_or_space_issues_count']} | "
        f"missing_in_mod={tref['missing_in_mod_textures_count']} | "
        f"orphans={tref['orphan_textures_count']} ({fmt_bytes(tref['orphan_textures_total_bytes'])})"
    )
    if tref["linux_case_or_space_issues"]:
        sample_tc = ", ".join(
            f"{x['material_texture_ref']}->{x['case_insensitive_matches']}"
            for x in tref["linux_case_or_space_issues"][:8]
        )
        print(f"  Linux Tex Issues: {sample_tc}")

    print(
        f"[5. Sounds] sounds.txt={snd['sounds_txt_entries']} | Sounds/={snd['sounds_dir_files']} | "
        f"exact={snd['exact_matches']} | case_mismatch={len(snd['case_mismatches'])} | "
        f"missing_in_mod={len(snd['missing_in_mod_sounds'])} | unreferenced={len(snd['unreferenced_mod_sounds'])}"
    )
    if snd["case_mismatches"]:
        sample_sc = ", ".join(
            f"{x['referenced']}->{x['actual_files']}"
            for x in snd["case_mismatches"][:8]
        )
        print(f"  Sound Case Mismatches: {sample_sc}")

    print(
        f"[6. Disk] backups={fmt_bytes(du['backups_dir']['size_bytes'])} ({du['backups_dir']['files']}) | "
        f"SceneObj_Archive={fmt_bytes(du['scene_obj_archive_dir']['size_bytes'])} ({du['scene_obj_archive_dir']['files']}) | "
        f"SceneObj_junk={fmt_bytes(du['scene_obj_junk']['size_bytes'])} ({du['scene_obj_junk']['files']}) | "
        f"root_hist_txt={fmt_bytes(du['root_historical_txt_backups']['size_bytes'])} ({du['root_historical_txt_backups']['files']}) | "
        f"unloaded_brf={fmt_bytes(du['unloaded_brfs']['size_bytes'])} ({du['unloaded_brfs']['files']}) | "
        f"orphan_tex={fmt_bytes(du['orphan_textures']['size_bytes'])} ({du['orphan_textures']['files']})"
    )
    tmt = report.get("true_missing_textures", [])
    dm = report.get("duplicate_materials", {})
    sa = report.get("shader_audit", {})
    tod = report.get("true_orphans_and_dds_fix_targets", {})
    tot = tod.get("true_orphan_textures", {})
    print(
        f"[7. P1 Cross] true_missing_tex={len(tmt)} | space_or_case={len(report.get('space_or_case_texture_issues', []))} | "
        f"dup_mats={dm.get('total_duplicate_names', 0)} (identical={dm.get('identical_count', 0)}, conflict={dm.get('conflict_count', 0)}) | "
        f"mmz_shaders={sa.get('mmz_shaders_defined_count', 0)} (missing_gl={sa.get('mmz_shaders_missing_in_glshaders_count', 0)}) | "
        f"non_native_mat_shaders={sa.get('non_native_material_shaders_count', 0)} | "
        f"true_orphans={tot.get('true_orphan_count', 0)} ({fmt_bytes(tot.get('true_orphan_total_bytes', 0))}) | "
        f"ref_no_mip={tod.get('referenced_no_mipmaps_count', 0)} | ref_npot={tod.get('referenced_non_power_of_two_count', 0)}"
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit Warband mod assets.")
    parser.add_argument("--out", required=True, help="Output JSON file path")
    parser.add_argument("--root", default=".", help="Mod root directory (default: current directory)")
    parser.add_argument("--game-root", default=None, help="Warband game root directory (default: mod_root/../..)")
    args = parser.parse_args()

    root = Path(args.root).resolve()
    game_root = Path(args.game_root).resolve() if args.game_root else root.parent.parent
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    report = run_audit(root, game_root=game_root)
    with out_path.open("w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)

    print_summary(report)
    print(f"Report written to: {out_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
