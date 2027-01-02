#!/usr/bin/env python3
"""Extract & sanitize Phase 5 Napoleonic Wars Tier-2/3 BRFs and DDS textures for Europe 1815.

Extracts the 18 missing NW meshes (17 Tier-3 props + mine_a for Fort de Chartres),
their 15 collision bodies, missing materials (remapped to Linux-safe Warband GLSL shaders),
and 26 missing .dds textures (lowercased for Linux case-sensitive filesystems).

Outputs:
  - <out>/Resource/phase5_nw_tier3_mat.brf
  - <out>/Resource/phase5_nw_tier3_geo.brf
  - <out>/Textures/<lowercase>.dds

Standard library only.
"""
from __future__ import annotations

import argparse
import os
import pathlib
import shutil
import struct
import sys
from typing import Dict, List, Set, Tuple

DEFAULT_GAME_DIR = pathlib.Path("/agent_data/GOG Games/Mount Blade Warband/game")
DEFAULT_NW_DIR = DEFAULT_GAME_DIR / "Modules" / "Napoleonic Wars"
DEFAULT_MAIN_1815 = DEFAULT_GAME_DIR / "Modules" / "1815"

TARGET_MESH_BASES: Tuple[str, ...] = (
    "16housebuild",
    "5housebuild",
    "barrier_16m",
    "gunnest",
    "formen9",
    "1dwall",
    "21wall",
    "ne2wall3",
    "schooner",
    "splinters2",
    "splinters3",
    "woodwall1d",
    "woodwall1ddd",
    "new_11housebuild",
    "new_1housebuild",
    "spanish5",
    "spanish6",
    "mine_a",
)

TARGET_BODIES: Tuple[str, ...] = (
    "bo_16housebuild",
    "bo_5housebuild",
    "gunnest_collision",
    "bo_formen9",
    "bo_1dwall",
    "bo_21wall",
    "bo_newall1",
    "bo_schooner",
    "bo_woodwall1d",
    "bo_woodwall1ddd",
    "bo_11housebuild",
    "bo_1housebuild",
    "bo_spanish5",
    "bo_spanish6",
    "bo_mine_a",
)

SOURCE_NW_BRFS: Tuple[str, ...] = (
    "mmwallprops.brf",
    "mmspanishbuildings.brf",
    "mmsceneprops.brf",
    "frigate.brf",
    "helpers.brf",
    "wb_mp_objects_a.brf",
)

# Linux OpenGL safe static-prop shaders (never map static props to skin/agent shaders!)
SAFE_STATIC_SHADERS: Set[str] = {
    "simple_shader",
    "simple_shader_no_mip",
    "standart_shader_nobump_nospec",
    "standart_shader_bump_nospec",
    "standart_shader_bump_nospec_high",
    "standart_shader_skin_bump_nospec_high",  # unsafe on static -> excluded below
    "specular_shader_noskin_bump_high",
    "specular_shader_noskin_nobump",
    "flora_shader",
    "envmap_shader",
} - {"standart_shader_skin_bump_nospec_high"}


def pstr(s: str) -> bytes:
    b = s.encode("latin1")
    return struct.pack("<I", len(b)) + b


def read_str(buf: bytes, o: int) -> Tuple[str, int]:
    ln = struct.unpack_from("<I", buf, o)[0]
    o += 4
    return buf[o : o + ln].decode("latin1"), o + ln


def sanitize_shader_for_linux(shader: str, has_bump: bool, has_spec: bool) -> str:
    sl = shader.lower()
    if "ui_gadget" in sl or "add" in sl or sl == "simple_shader":
        return "simple_shader"
    if "skin" in sl:
        # Static meshes lack skeletal bone weights; skin shaders cause SEGV_MAPERR on Linux!
        if has_spec and has_bump:
            return "specular_shader_noskin_bump_high"
        if has_bump:
            return "standart_shader_bump_nospec_high"
        return "standart_shader_nobump_nospec"
    if shader in SAFE_STATIC_SHADERS:
        return shader
    if has_spec and has_bump:
        return "specular_shader_noskin_bump_high"
    if has_bump:
        return "standart_shader_bump_nospec_high"
    return "standart_shader_nobump_nospec"


def parse_body_part_end(buf: bytes, o: int) -> int:
    kind, o = read_str(buf, o)
    if kind == "manifold":
        nv = struct.unpack_from("<I", buf, o)[0]
        o += 4 + 12 * nv
        nf = struct.unpack_from("<I", buf, o)[0]
        o += 4
        for _ in range(nf):
            ni = struct.unpack_from("<I", buf, o + 8)[0]
            o += 12 + 4 * ni
    elif kind == "composite":
        np = struct.unpack_from("<I", buf, o)[0]
        o += 4
        for _ in range(np):
            o = parse_body_part_end(buf, o)
    elif kind == "capsule":
        o += 32
    elif kind == "sphere":
        o += 20
    elif kind == "face":
        nv = struct.unpack_from("<I", buf, o)[0]
        o += 4 + 12 * nv + 4
    else:
        raise RuntimeError(f"Unsupported BRF body part kind {kind!r} at offset {o}")
    return o


def scan_existing_materials_and_textures(
    repo_root: pathlib.Path,
    main_1815: pathlib.Path,
    common_res: pathlib.Path,
    common_tex: pathlib.Path,
) -> Tuple[Dict[str, str], Set[str], Set[str]]:
    """Return (existing_mats_lower_to_exact, existing_brf_tex_stems_lower, existing_dds_stems_lower)."""
    ini_text = (repo_root / "module.ini").read_text(encoding="utf-8", errors="replace")
    brf_paths: List[pathlib.Path] = []
    for raw in ini_text.splitlines():
        s = raw.split("##", 1)[0].split("#", 1)[0].strip()
        if s.startswith("load_mod_resource"):
            name = s.split("=", 1)[1].strip()
            if name.startswith("phase5_"):
                continue
            for base in (repo_root / "Resource", repo_root / ".assets-src" / "Resource", main_1815 / "Resource"):
                cand = base / f"{name}.brf"
                if cand.is_file():
                    brf_paths.append(cand)
                    break
        elif s.startswith("load_resource"):
            name = s.split("=", 1)[1].strip()
            cand = common_res / f"{name}.brf"
            if cand.is_file():
                brf_paths.append(cand)

    existing_mats: Dict[str, str] = {}
    existing_brf_tex: Set[str] = set()
    for bp in brf_paths:
        buf = bp.read_bytes()
        pm = buf.find(b"\x08\x00\x00\x00material")
        if pm >= 0:
            o = pm + 12
            cnt = struct.unpack_from("<I", buf, o)[0]
            o += 4
            try:
                for _ in range(cnt):
                    mname, o = read_str(buf, o)
                    o += 4
                    for _k in range(6):
                        _, o = read_str(buf, o)
                    o += 16
                    existing_mats.setdefault(mname.lower(), mname)
            except Exception:
                pass
        pt = buf.find(b"\x07\x00\x00\x00texture")
        if pt >= 0:
            o = pt + 11
            cnt = struct.unpack_from("<I", buf, o)[0]
            o += 4
            try:
                for _ in range(cnt):
                    tname, o = read_str(buf, o)
                    o += 4
                    existing_brf_tex.add(tname.split(".")[0].lower())
            except Exception:
                pass

    dds_stems: Set[str] = set()
    for td in (common_tex, repo_root / "Textures", repo_root / ".assets-src" / "Textures", main_1815 / "Textures"):
        if td.is_dir():
            for fn in os.listdir(td):
                if fn.lower().endswith(".dds"):
                    dds_stems.add(fn[:-4].lower())
    return existing_mats, existing_brf_tex, dds_stems


def main() -> int:
    parser = argparse.ArgumentParser(description="Build Phase 5 NW Tier-2/3 BRFs and copy missing DDS textures.")
    parser.add_argument("--repo-root", default=str(pathlib.Path(__file__).resolve().parent.parent))
    parser.add_argument("--nw-dir", default=str(DEFAULT_NW_DIR))
    parser.add_argument("--main-1815", default=str(DEFAULT_MAIN_1815))
    parser.add_argument("--game-dir", default=str(DEFAULT_GAME_DIR))
    parser.add_argument("--out-root", required=True, help="Output root directory (writes Resource/ & Textures/)")
    args = parser.parse_args()

    repo_root = pathlib.Path(args.repo_root).resolve()
    nw_dir = pathlib.Path(args.nw_dir).resolve()
    main_1815 = pathlib.Path(args.main_1815).resolve()
    game_dir = pathlib.Path(args.game_dir).resolve()
    out_root = pathlib.Path(args.out_root).resolve()

    existing_mats, existing_brf_tex, existing_dds = scan_existing_materials_and_textures(
        repo_root, main_1815, game_dir / "CommonRes", game_dir / "Textures"
    )

    target_mesh_set = {m.lower() for m in TARGET_MESH_BASES}
    target_body_set = {b.lower() for b in TARGET_BODIES}

    # Collect NW materials across all NW BRFs so any material referenced by extracted meshes is found
    nw_materials: Dict[str, tuple] = {}
    for fn in sorted(os.listdir(nw_dir / "Resource")):
        if not fn.lower().endswith(".brf"):
            continue
        buf = (nw_dir / "Resource" / fn).read_bytes()
        pm = buf.find(b"\x08\x00\x00\x00material")
        if pm < 0:
            continue
        o = pm + 12
        cnt = struct.unpack_from("<I", buf, o)[0]
        o += 4
        try:
            for _ in range(cnt):
                mname, o = read_str(buf, o)
                mflags = struct.unpack_from("<I", buf, o)[0]
                o += 4
                shader, o = read_str(buf, o)
                diff_a, o = read_str(buf, o)
                diff_b, o = read_str(buf, o)
                bump, o = read_str(buf, o)
                env, o = read_str(buf, o)
                spec, o = read_str(buf, o)
                tail16 = buf[o : o + 16]
                o += 16
                nw_materials.setdefault(
                    mname.lower(),
                    (mname, mflags, shader, diff_a, diff_b, bump, env, spec, tail16),
                )
        except Exception:
            pass

    extracted_meshes: List[Tuple[str, str, bytes]] = []  # (submesh_name, mat_lower, payload_after_mat)
    found_mesh_bases: Set[str] = set()
    extracted_bodies: Dict[str, bytes] = {}
    referenced_mats_lower: Set[str] = set()

    for brf_name in SOURCE_NW_BRFS:
        buf = (nw_dir / "Resource" / brf_name).read_bytes()

        # 1. Extract matching submeshes
        pm = buf.find(b"\x04\x00\x00\x00mesh")
        if pm >= 0:
            o = pm + 8
            cnt = struct.unpack_from("<I", buf, o)[0]
            o += 4
            for _ in range(cnt):
                name, o = read_str(buf, o)
                mflags_off = o
                mflags = struct.unpack_from("<I", buf, o)[0]
                o += 4
                mat, o = read_str(buf, o)
                payload_start = o
                pc = struct.unpack_from("<I", buf, o)[0]
                o += 4 + 12 * pc
                bc = struct.unpack_from("<I", buf, o)[0]
                o += 4
                for _b in range(bc):
                    ec = struct.unpack_from("<I", buf, o + 4)[0]
                    o += 8 + 8 * ec
                ef = struct.unpack_from("<I", buf, o)[0]
                o += 4
                for _e in range(ef):
                    o += 4
                    epc = struct.unpack_from("<I", buf, o)[0]
                    o += 4 + 12 * epc
                    enc = struct.unpack_from("<I", buf, o)[0]
                    o += 4 + 12 * enc
                vc = struct.unpack_from("<I", buf, o)[0]
                o += 4
                wb = bool(mflags & 0x20000)
                tan = bool(mflags & 0x10000)
                o += ((28 + (13 if tan else 0)) if wb else 36) * vc
                tc = struct.unpack_from("<I", buf, o)[0]
                o += 4 + 12 * tc
                payload_end = o

                base = name.split(".")[0].lower()
                if base in target_mesh_set and base not in found_mesh_bases:
                    extracted_meshes.append((name, mat.lower(), buf[mflags_off : mflags_off + 4], buf[payload_start:payload_end]))
                    referenced_mats_lower.add(mat.lower())

            for sub_name, *_ in extracted_meshes:
                found_mesh_bases.add(sub_name.split(".")[0].lower())

        # 2. Extract matching collision bodies
        pb = buf.find(b"\x04\x00\x00\x00body")
        if pb >= 0:
            o = pb + 8
            cnt = struct.unpack_from("<I", buf, o)[0]
            o += 4
            for _ in range(cnt):
                entry_start = o
                bname, o = read_str(buf, o)
                body_payload_start = o
                o = parse_body_part_end(buf, o)
                bl = bname.lower()
                if bl in target_body_set and bl not in extracted_bodies:
                    # Preserve canonical lowercase/exact body name expected by scene_props
                    extracted_bodies[bl] = (bname, buf[body_payload_start:o])

    missing_meshes = sorted(target_mesh_set - found_mesh_bases)
    missing_bodies = sorted(target_body_set - set(extracted_bodies))
    if missing_meshes or missing_bodies:
        raise RuntimeError(f"Missing extracted meshes={missing_meshes}, bodies={missing_bodies}")

    # Resolve materials: reuse existing 1815 material name if already loaded, else emit sanitized material
    nw_tex_lookup = {
        fn[:-4].lower(): (nw_dir / "Textures" / fn)
        for fn in os.listdir(nw_dir / "Textures")
        if fn.lower().endswith(".dds")
    }

    new_mat_entries: List[bytes] = []
    new_tex_stems: Set[str] = set()
    dds_to_copy: Set[str] = set()
    mat_name_remap: Dict[str, str] = {}

    for ml in sorted(referenced_mats_lower):
        if ml in existing_mats:
            mat_name_remap[ml] = existing_mats[ml]
            continue
        if ml not in nw_materials:
            raise RuntimeError(f"Referenced material {ml!r} not found in 1815 or NW BRFs")
        _orig_name, mflags, shader, diff_a, diff_b, bump, env, spec, tail16 = nw_materials[ml]
        mat_exact = ml  # lowercase canonical name
        mat_name_remap[ml] = mat_exact

        def norm_tex(t: str) -> str:
            if not t or t.lower() == "none":
                return "none"
            stem = t.split(".")[0].lower()
            if stem not in existing_brf_tex:
                new_tex_stems.add(stem)
            if stem not in existing_dds:
                if stem not in nw_tex_lookup:
                    raise RuntimeError(f"Missing texture {stem!r} (for material {ml!r}) in NW/Textures")
                dds_to_copy.add(stem)
            return stem

        da = norm_tex(diff_a)
        db = norm_tex(diff_b)
        bp = norm_tex(bump)
        ev = "none"  # strip envmap on static props after Linux shader remap
        sp = norm_tex(spec)
        safe_shader = sanitize_shader_for_linux(shader, has_bump=(bp != "none"), has_spec=(sp != "none"))
        if safe_shader == "standart_shader_nobump_nospec":
            bp = "none"
            sp = "none"
        elif safe_shader == "standart_shader_bump_nospec_high":
            sp = "none"

        mb = bytearray()
        mb += pstr(mat_exact)
        mb += struct.pack("<I", mflags)
        mb += pstr(safe_shader)
        mb += pstr(da)
        mb += pstr(db)
        mb += pstr(bp)
        mb += pstr(ev)
        mb += pstr(sp)
        mb += tail16
        new_mat_entries.append(bytes(mb))

    # Write Resource/phase5_nw_tier3_mat.brf
    res_out = out_root / "Resource"
    tex_out = out_root / "Textures"
    res_out.mkdir(parents=True, exist_ok=True)
    tex_out.mkdir(parents=True, exist_ok=True)

    mat_brf = bytearray()
    mat_brf += pstr("rfver ") + struct.pack("<I", 1)
    if new_tex_stems:
        mat_brf += pstr("texture") + struct.pack("<I", len(new_tex_stems))
        for stem in sorted(new_tex_stems):
            mat_brf += pstr(f"{stem}.dds") + struct.pack("<I", 0x00088000)
    if new_mat_entries:
        mat_brf += pstr("material") + struct.pack("<I", len(new_mat_entries))
        for me in new_mat_entries:
            mat_brf += me
    mat_brf += pstr("end")
    mat_brf_path = res_out / "phase5_nw_tier3_mat.brf"
    mat_brf_path.write_bytes(bytes(mat_brf))

    # Write Resource/phase5_nw_tier3_geo.brf
    geo_brf = bytearray()
    geo_brf += pstr("rfver ") + struct.pack("<I", 1)
    geo_brf += pstr("mesh") + struct.pack("<I", len(extracted_meshes))
    for sub_name, ml, mflags_bytes, payload in extracted_meshes:
        geo_brf += pstr(sub_name)
        geo_brf += mflags_bytes
        geo_brf += pstr(mat_name_remap[ml])
        geo_brf += payload
    geo_brf += pstr("body") + struct.pack("<I", len(extracted_bodies))
    for bl in sorted(extracted_bodies):
        bname, bpayload = extracted_bodies[bl]
        geo_brf += pstr(bname) + bpayload
    geo_brf += pstr("end")
    geo_brf_path = res_out / "phase5_nw_tier3_geo.brf"
    geo_brf_path.write_bytes(bytes(geo_brf))

    # Copy missing DDS files with lowercase filenames
    copied_bytes = 0
    for stem in sorted(dds_to_copy):
        src_dds = nw_tex_lookup[stem]
        dst_dds = tex_out / f"{stem}.dds"
        shutil.copy2(src_dds, dst_dds)
        copied_bytes += dst_dds.stat().st_size

    print(
        f"[OK] Wrote {mat_brf_path.name} ({len(mat_brf)} B: {len(new_tex_stems)} textures, {len(new_mat_entries)} new mats)\n"
        f"[OK] Wrote {geo_brf_path.name} ({len(geo_brf)} B: {len(extracted_meshes)} submeshes across {len(found_mesh_bases)} bases, {len(extracted_bodies)} bodies)\n"
        f"[OK] Copied {len(dds_to_copy)} missing .dds textures ({copied_bytes / 1048576:.2f} MiB) -> {tex_out}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
