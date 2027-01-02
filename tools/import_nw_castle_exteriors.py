#!/usr/bin/env python3
"""Idempotent importer wiring all 15 Napoleonic Wars star-forts & bastions into Europe 1815
campaign castle exteriors (castle_*_exterior).

Preserves the 4 previously customized campaign castles:
  - castle_3  (Liege)
  - castle_5  (Charleroi / La Haye Sainte)
  - castle_31 (Nivelles / Hougoumont)
  - castle_39 (Quatre Bras)

Upgrades all remaining 44 medieval placeholder castles (7 coastal/estuary forts + 37 inland
Vauban/frontier forts) with full multi-mission Warband castle_exterior support:
  1. Campaign Siege Assault (mt_castle_attack_walls_ladder & belfry fallback):
     - EP 0 (Attackers outside fort + reinforcements), EP 10 (Defender hold anchor),
       EP 11 (Defender infantry frontline), EP 15 (Defender reinforcements),
       EP 40..47 (Defender rampart musketeers / garrison guards)
  2. Defender Sally-Out (mt_castle_attack_walls_defenders_sally):
     - EP 0 (Attackers) vs EP 3 (Defenders sallying out from fort gate)
  3. Peaceful Courtyard Walk & Prison Break (mt_castle_visit / tc_prison_break):
     - EP 1 (Player courtyard entry facing fort commandant hall)
     - Real doorway Passage ot==5 (v1=0, v2=2 -> Lord's Hall) + EP 2 (return) + EP 23 (Hall Guard)
     - Real doorway Passage ot==5 (v1=0, v2=7 -> Dungeon)     + EP 7 (return/escape) + EP 24 (Prison Guard)
  4. Optional --sync-module-scenes flag to sync exact terrain_code & outer_terrain in
     Module_system/module_scenes.py without shifting any ID_scenes.py indices.
"""
from __future__ import annotations

import argparse
import math
import pathlib
import re
import struct
import sys
from typing import Dict, List, Optional, Sequence, Tuple

THIS_DIR = pathlib.Path(__file__).resolve().parent
REPO_ROOT = THIS_DIR.parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

import import_nw_battlefields as nw_imp  # noqa: E402

PROTECTED_CASTLES = frozenset({
    "castle_3",   # Liege (customized)
    "castle_5",   # Charleroi (La Haye Sainte)
    "castle_31",  # Nivelles (Hougoumont)
    "castle_39",  # Quatre Bras
})

# 15 Flagship 1-to-1 historical/geographic assignments + 29 regional fortification assignments
# (eliminating all 44 medieval Calradian castle placeholders across the 1815 campaign map).
CASTLE_FORT_MAPPING: Tuple[Tuple[str, str, bool, str], ...] = (
    # --- 7 Coastal / Port / Scheldt Estuary Castles (outer_terrain_beach) ---
    ("castle_10", "scn_mp_citadelle_napoleon", True,  "Oostende (player coastal citadel)"),
    ("castle_15", "scn_mp_siege_of_toulon",    True,  "Dunkerque (naval harbor fortress)"),
    ("castle_11", "scn_mp_fort_george",        True,  "Zeebrugge (coastal port bastion)"),
    ("castle_26", "scn_mp_fort_fleetwood",     True,  "Gravelines (Channel sea-wall fort)"),
    ("castle_45", "scn_mp_saints_isle",        True,  "Blankenberge (North Sea battery)"),
    ("castle_1",  "scn_mp_fort_mackinaw",      True,  "Antwerp (Scheldt estuary fortress)"),
    ("castle_44", "scn_mp_saints_isle",        False, "Veurne (West Flanders coastal canal fort)"),

    # --- 37 Inland Vauban / River / Frontier Castles (outer_terrain_plain) ---
    # 1. Fort Vincey
    ("castle_4",  "scn_mp_fort_vincey",        True,  "Namur (Meuse-Sambre citadel)"),
    ("castle_22", "scn_mp_fort_vincey",        False, "Cambrai"),
    ("castle_30", "scn_mp_fort_vincey",        False, "Mechelen"),
    ("castle_40", "scn_mp_fort_vincey",        False, "Ath"),
    # 2. Fort de Chartres
    ("castle_13", "scn_mp_fort_de_chartres",   True,  "Breda (Dutch northern bastion)"),
    ("castle_6",  "scn_mp_fort_de_chartres",   False, "Mons"),
    ("castle_29", "scn_mp_fort_de_chartres",   False, "Douai"),
    ("castle_35", "scn_mp_fort_de_chartres",   False, "Dendermonde"),
    # 3. Fort Hohenfels
    ("castle_14", "scn_mp_fort_hohenfels",     True,  "Aachen (Prussian Rhineland stronghold)"),
    ("castle_2",  "scn_mp_fort_hohenfels",     False, "Hasselt"),
    ("castle_24", "scn_mp_fort_hohenfels",     False, "Fourmies"),
    ("castle_32", "scn_mp_fort_hohenfels",     False, "Leuven"),
    # 4. Fort Brochet
    ("castle_21", "scn_mp_fort_brochet",       True,  "Valenciennes (French Vauban border fort)"),
    ("castle_16", "scn_mp_fort_brochet",       False, "Hazebrouck"),
    ("castle_33", "scn_mp_fort_brochet",       False, "Turnhout"),
    ("castle_38", "scn_mp_fort_brochet",       False, "Soignies"),
    # 5. Fort Refleax
    ("castle_27", "scn_mp_fort_refleax",       True,  "Maubeuge (Sambre frontier fortress)"),
    ("castle_9",  "scn_mp_fort_refleax",       False, "Kortrijk"),
    ("castle_18", "scn_mp_fort_refleax",       False, "Haubourin"),
    ("castle_47", "scn_mp_fort_refleax",       False, "Temse"),
    # 6. Fort Beaver
    ("castle_43", "scn_mp_fort_beaver",        True,  "Arras (Vauban citadel of Arras)"),
    ("castle_8",  "scn_mp_fort_beaver",        False, "Tielt"),
    ("castle_25", "scn_mp_fort_beaver",        False, "Denain"),
    ("castle_36", "scn_mp_fort_beaver",        False, "Lier"),
    # 7. Fort Boyd
    ("castle_7",  "scn_mp_fort_boyd",          True,  "Brugge (Flemish canal fortress)"),
    ("castle_17", "scn_mp_fort_boyd",          False, "Armentieres"),
    ("castle_34", "scn_mp_fort_boyd",          False, "Oudenaarde"),
    ("castle_46", "scn_mp_fort_boyd",          False, "Lokeren"),
    # 8. Fort Lyon
    ("castle_12", "scn_mp_fort_lyon",          True,  "Gent (Scheldt-Lys citadel)"),
    ("castle_20", "scn_mp_fort_lyon",          False, "Roubaix"),
    ("castle_23", "scn_mp_fort_lyon",          False, "Caudry"),
    ("castle_42", "scn_mp_fort_lyon",          False, "Carvin"),
    ("castle_48", "scn_mp_fort_lyon",          False, "Roeselare"),
    # 9. Fort Nylas
    ("castle_28", "scn_mp_fort_nylas",         True,  "Saint-Quentin (entrenched defensive line)"),
    ("castle_19", "scn_mp_fort_nylas",         False, "Hem"),
    ("castle_37", "scn_mp_fort_nylas",         False, "Waregem"),
    ("castle_41", "scn_mp_fort_nylas",         False, "Mouscron"),
)

EXCLUDED_DOOR_KEYWORDS = ("restroom", "roof_door", "window", "shutter", "trapdoor")


def make_passage_obj(
    v1_entry: int,
    v2_menu_idx: int,
    pos: Tuple[float, float, float],
    target_xy: Tuple[float, float],
    scale: Tuple[float, float, float] = (2.8, 2.8, 2.6),
) -> tuple:
    em = nw_imp.make_facing_em(pos[0], pos[1], pos[2], target_xy)
    sc = struct.pack("<3f", scale[0], scale[1], scale[2])
    return (5, 0, em, "", v1_entry, v2_menu_idx, sc)


def find_fort_doors(
    base_objs: Sequence[tuple],
    fort_anchor: Tuple[float, float, float],
) -> Tuple[Tuple[float, float, float], Tuple[float, float, float]]:
    """Locate two distinct physical building doorways inside the fort courtyard (Hall & Prison)."""
    cands: List[Tuple[float, str, Tuple[float, float, float]]] = []
    for ot, _sid, em, sname, _v1, _v2, _sc in base_objs:
        if ot != 0:
            continue
        low = sname.lower()
        if any(bad in low for bad in EXCLUDED_DOOR_KEYWORDS):
            continue
        if "door" in low or "wallgate" in low or "earth_gate" in low:
            pos = struct.unpack_from("<3f", em, 40)
            dist = math.hypot(pos[0] - fort_anchor[0], pos[1] - fort_anchor[1])
            if dist <= 95.0:
                # Prefer doors on the same courtyard floor level as fort_anchor, and building doors over outer gates
                dz_diff = abs(pos[2] - fort_anchor[2])
                level_pen = 30.0 if dz_diff > 3.5 else dz_diff * 2.0
                prio = dist + level_pen + (15.0 if "gate" in low else 0.0)
                cands.append((prio, low, pos))

    cands.sort(key=lambda item: item[0])
    if not cands:
        raise RuntimeError(f"No courtyard doors found within 95m of {fort_anchor}")

    hall_door = cands[0][2]
    # Prefer a second door at least 4.5m away (prioritizing dungeon_door if present)
    prison_door: Optional[Tuple[float, float, float]] = None
    for _prio, low, pos in cands[1:]:
        if "dungeon" in low and math.hypot(pos[0] - hall_door[0], pos[1] - hall_door[1]) >= 4.0:
            prison_door = pos
            break
    if prison_door is None:
        for _prio, _low, pos in cands[1:]:
            if math.hypot(pos[0] - hall_door[0], pos[1] - hall_door[1]) >= 4.5:
                prison_door = pos
                break
    if prison_door is None:
        prison_door = cands[-1][2]
    return hall_door, prison_door


def snap_walkable_in_front_of_door(
    door_pos: Tuple[float, float, float],
    courtyard_ref: Tuple[float, float, float],
    ai_verts: Sequence[Tuple[float, float, float]],
) -> Tuple[
    Tuple[float, float, float],  # passage_pos
    Tuple[float, float, float],  # landing_ep_pos (EP 2 / EP 7)
    Tuple[float, float, float],  # guard_ep_pos   (EP 23 / EP 24)
    Tuple[float, float],         # outward_target_xy
]:
    """Place Passage trigger box flush at door, and landing/guard EPs on walkable ground in front."""
    dx, dy, dz = door_pos
    # Pick nearest AI mesh vertex within reasonable height & 1.5m..18m XY to determine open courtyard side
    near_ai = [
        v for v in ai_verts
        if 1.2 <= math.hypot(v[0] - dx, v[1] - dy) <= 22.0 and abs(v[2] - dz) <= 5.5
    ]
    if near_ai:
        best_v = min(near_ai, key=lambda v: math.hypot(v[0] - dx, v[1] - dy))
        vx, vy, vz = best_v
    else:
        vx, vy, vz = courtyard_ref[0], courtyard_ref[1], dz

    ux, uy = vx - dx, vy - dy
    un = math.hypot(ux, uy)
    if un < 1e-3:
        ux, uy = courtyard_ref[0] - dx, courtyard_ref[1] - dy
        un = math.hypot(ux, uy) or 1.0
    ux /= un
    uy /= un

    # Ground Z at 2.2m in front of door: keep within 1.5m of physical door sill dz
    # so raised stone bastion courtyards (e.g. Citadelle Napoleon Z=6.8m) never drop EPs to sea level underneath!
    lx = dx + 2.2 * ux
    ly = dy + 2.2 * uy
    same_level_ai = [
        v for v in ai_verts
        if math.hypot(v[0] - lx, v[1] - ly) <= 5.0 and abs(v[2] - dz) <= 1.5
    ]
    if same_level_ai:
        closest_g = min(same_level_ai, key=lambda v: (v[0] - lx) ** 2 + (v[1] - ly) ** 2)
        gz = closest_g[2]
    else:
        gz = dz

    passage_pos = (dx + 0.55 * ux, dy + 0.55 * uy, gz + 1.15)
    landing_pos = (lx, ly, gz + 0.12)
    # Guard stands 1.8m in front and 1.35m to the right of the doorway, never blocking the passage
    guard_pos = (dx + 1.85 * ux - 1.35 * uy, dy + 1.85 * uy + 1.35 * ux, gz + 0.12)
    outward_xy = (dx + 12.0 * ux, dy + 12.0 * uy)
    return passage_pos, landing_pos, guard_pos, outward_xy


def build_castle_exterior_objects(
    nw_sco_path: pathlib.Path,
    spec: dict,
    props_lower: Dict[str, Tuple[str, int]],
    flora_lower: Dict[str, Tuple[int, str, int]],
    prop_bboxes: Dict[str, Tuple[float, float, float, float, float]],
) -> Tuple[int, int, List[tuple], bytes, dict]:
    """Prepare a complete campaign castle_N_exterior scene (props + siege/courtyard EPs + passages + AI mesh)."""
    magic, ver, raw_objs, raw_tail = nw_imp.parse_sco(nw_sco_path)
    ai_sz = struct.unpack_from("<I", raw_tail, 0)[0] if len(raw_tail) >= 4 else 0
    ai_bytes = raw_tail[4 : 4 + ai_sz]
    gp_bytes = raw_tail[4 + ai_sz :]

    src_eps: Dict[int, Tuple[float, float, float]] = {}
    base_objs: List[tuple] = []
    for ot, _sid, em, sname, v1, v2, sc in raw_objs:
        if ot == 1:
            src_eps[v1] = struct.unpack_from("<3f", em, 40)
            continue
        if ot in (2, 5):
            continue
        if ot == 0:
            low = sname.lower()
            if low in nw_imp.NW_SENTINEL_PROPS:
                continue
            exact_name, new_id = props_lower[low]
            base_objs.append((0, new_id, em, exact_name, v1, v2, sc))
            continue
        if ot == 4:
            target_flora = nw_imp.NW_FLORA_REMAP.get(sname, nw_imp.NW_FLORA_REMAP.get(sname.lower(), sname))
            f_idx, exact_fname, n_meshes = flora_lower[target_flora.lower()]
            base_objs.append((4, f_idx, em, exact_fname, v1 % n_meshes, v2, sc))
            continue
        raise RuntimeError(f"Unexpected ot={ot} in {nw_sco_path.name}")

    # Initial clusters (defenders inside fort = Team 0; attackers outside fort = Team 1)
    pre_ai_verts = nw_imp.extract_aimesh_vertices(ai_bytes) if ai_sz > 12 else []
    def_7, atk_7, arch_8, hold_10 = nw_imp.resolve_team_clusters(src_eps, spec, pre_ai_verts)
    hall_door, prison_door = find_fort_doors(base_objs, def_7[0])

    baked = False
    ai_faces = 0
    if ai_sz <= 12:
        safe_pts = list(def_7) + list(atk_7) + list(arch_8) + [hold_10, hall_door, prison_door]
        ai_bytes, _nv, ai_faces = nw_imp.bake_tier2_aimesh(
            objs=base_objs,
            gp_bytes=gp_bytes,
            terrain_code=spec["terrain_code"],
            outer_terrain=spec["outer_terrain"],
            prop_bboxes=prop_bboxes,
            safe_ep_coords=safe_pts,
        )
        baked = True

    ai_verts = nw_imp.extract_aimesh_vertices(ai_bytes)
    def_7, atk_7, arch_8, hold_10 = nw_imp.resolve_team_clusters(src_eps, spec, ai_verts)

    # Re-snap doors against final AI mesh vertices
    hall_pass_pos, ep2_pos, ep23_pos, hall_out_xy = snap_walkable_in_front_of_door(
        hall_door, def_7[0], ai_verts
    )
    pris_pass_pos, ep7_pos, ep24_pos, pris_out_xy = snap_walkable_in_front_of_door(
        prison_door, def_7[0], ai_verts
    )

    # If Tier-2 baked AI mesh was used, re-bake once with exact ep2/ep7/ep23/ep24 included in safe_ep_coords
    # so the Prison Guard and Hall doorway are 100% guaranteed to sit on connected walkable quads!
    if baked:
        safe_pts_final = (
            list(def_7)
            + list(atk_7)
            + list(arch_8)
            + [hold_10, ep2_pos, ep7_pos, ep23_pos, ep24_pos]
        )
        ai_bytes, _nv, ai_faces = nw_imp.bake_tier2_aimesh(
            objs=base_objs,
            gp_bytes=gp_bytes,
            terrain_code=spec["terrain_code"],
            outer_terrain=spec["outer_terrain"],
            prop_bboxes=prop_bboxes,
            safe_ep_coords=safe_pts_final,
        )
        ai_verts = nw_imp.extract_aimesh_vertices(ai_bytes)

    final_tail = struct.pack("<I", len(ai_bytes)) + ai_bytes + gp_bytes

    atk_anchor = atk_7[0]
    def_center_xy = nw_imp.centroid_xy(def_7)
    atk_center_xy = (atk_anchor[0], atk_anchor[1])

    # Pick EP 3 (sally-out) & EP 11 (infantry frontline) from defender points closest to attacker EP 0
    def_pool_sorted_to_atk = sorted(
        list(def_7) + list(arch_8),
        key=lambda p: math.hypot(p[0] - atk_anchor[0], p[1] - atk_anchor[1]),
    )
    ep3_sally_pos = def_pool_sorted_to_atk[0]
    ep11_inf_pos = def_pool_sorted_to_atk[min(1, len(def_pool_sorted_to_atk) - 1)]
    ep15_reinf_pos = def_7[min(2, len(def_7) - 1)]

    # EP 1 (player peaceful courtyard walk spawn): inside courtyard ~10m from Hall door, facing Hall door
    ep1_pos = def_7[0]
    for cand in def_7:
        d_hall = math.hypot(cand[0] - ep2_pos[0], cand[1] - ep2_pos[1])
        if 6.0 <= d_hall <= 28.0:
            ep1_pos = cand
            break

    ep_objs: List[tuple] = [
        # Siege Attacker spawn & reinforcement anchor outside fort
        nw_imp.make_ep_obj(0, atk_anchor, def_center_xy),
        # Peaceful Courtyard Walk player spawn inside fort, facing Lord's Hall doorway
        nw_imp.make_ep_obj(1, ep1_pos, (hall_pass_pos[0], hall_pass_pos[1])),
        # Return from Lord's Hall (castle_N_interior exit v1=2, v2=8)
        nw_imp.make_ep_obj(2, ep2_pos, hall_out_xy),
        # Defender Sally-Out spawn (mt_castle_attack_walls_defenders_sally)
        nw_imp.make_ep_obj(3, ep3_sally_pos, atk_center_xy),
        # Return from Prison / Prison Break start (castle_N_prison exit v1=7, v2=8 & tc_prison_break)
        nw_imp.make_ep_obj(7, ep7_pos, pris_out_xy),
        # Defender Siege hold anchor & primary spawn
        nw_imp.make_ep_obj(10, hold_10, atk_center_xy),
        # Defender Siege infantry frontline
        nw_imp.make_ep_obj(11, ep11_inf_pos, atk_center_xy),
        # Defender Siege reinforcement wave (spawn record 4 -> EP 15)
        nw_imp.make_ep_obj(15, ep15_reinf_pos, atk_center_xy),
        # Peaceful Courtyard Guards: EP 23 (Lord's Hall Guard) & EP 24 (Prison Guard / 典狱长)
        nw_imp.make_ep_obj(23, ep23_pos, hall_out_xy),
        nw_imp.make_ep_obj(24, ep24_pos, pris_out_xy),
    ]
    # EP 40..47: Defender Siege rampart musketeers AND Peaceful Courtyard garrison guards (40..46)
    for idx, pt in enumerate(arch_8[:8]):
        ep_objs.append(nw_imp.make_ep_obj(40 + idx, pt, atk_center_xy))

    passage_objs: List[tuple] = [
        # Passage to Lord's Hall (mnu_town index 2: town_castle -> script_enter_court)
        make_passage_obj(0, 2, hall_pass_pos, (hall_door[0], hall_door[1])),
        # Passage to Dungeon (mnu_town index 7: town_dungeon -> script_enter_dungeon)
        make_passage_obj(0, 7, pris_pass_pos, (prison_door[0], prison_door[1])),
    ]

    sep = math.hypot(atk_anchor[0] - hold_10[0], atk_anchor[1] - hold_10[1])
    door_sep = math.hypot(hall_pass_pos[0] - pris_pass_pos[0], hall_pass_pos[1] - pris_pass_pos[1])
    info = {
        "props": len(base_objs),
        "eps": len(ep_objs),
        "passages": len(passage_objs),
        "sep_m": sep,
        "door_sep_m": door_sep,
        "ai_verts": len(ai_verts),
        "ai_faces": ai_faces,
        "baked": baked,
    }
    return magic, ver, base_objs + ep_objs + passage_objs, final_tail, info


def sync_module_scenes_file(module_scenes_path: pathlib.Path, targets: Sequence[Tuple[str, str, bool, str]]) -> int:
    """Update terrain_code & outer_terrain of target castle_N_exterior entries in module_scenes.py."""
    text = module_scenes_path.read_text(encoding="utf-8")
    updated = 0
    for castle_id, src_fort, _is_flagship, desc in targets:
        sc_name = f"{castle_id}_exterior"
        spec = nw_imp.SOURCE_SPECS[src_fort]
        tcode = spec["terrain_code"]
        outer = spec["outer_terrain"]
        # Match the 2-line castle_N_exterior tuple without touching interior or prison
        pat = re.compile(
            rf'(\("{re.escape(sc_name)}"\s*,)[^\n]*\n\s*\[\]\s*,\s*\[\]\s*(?:,\s*["\'][^"\']+["\'])?\s*\)',
            re.MULTILINE,
        )
        replacement = (
            f'("{sc_name}",sf_generate,"none", "none", (0,0),(100,100),-100,"{tcode}",\n'
            f'    [],[],"{outer}")'
        )
        new_text, cnt = pat.subn(replacement, text, count=1)
        if cnt != 1:
            raise RuntimeError(f"Expected exactly 1 match for {sc_name} in {module_scenes_path}, got {cnt}")
        text = new_text
        updated += 1
    module_scenes_path.write_text(text, encoding="utf-8")
    return updated


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--nw-dir", type=pathlib.Path, default=nw_imp.DEFAULT_NW_DIR)
    ap.add_argument("--repo-root", type=pathlib.Path, default=REPO_ROOT)
    ap.add_argument("--flora-kinds", type=pathlib.Path, default=nw_imp.DEFAULT_GAME_FLORA)
    ap.add_argument(
        "--scope",
        choices=("all44", "flagship15"),
        default="all44",
        help="Migrate all 44 medieval placeholder castles (default) or only the 15 flagship 1-to-1 castles.",
    )
    ap.add_argument(
        "--sync-module-scenes",
        action="store_true",
        help="Also update castle_N_exterior terrain_code & outer_terrain in Module_system/module_scenes.py.",
    )
    args = ap.parse_args(argv)

    targets = [
        item for item in CASTLE_FORT_MAPPING
        if args.scope == "all44" or item[2]
    ]
    for castle_id, *_ in targets:
        if castle_id in PROTECTED_CASTLES:
            raise RuntimeError(f"Refusing to touch protected customized castle: {castle_id}")

    nw_scene_dir = args.nw_dir / "SceneObj"
    props_lower = nw_imp.load_id_scene_props(args.repo_root / "Module_system" / "ID_scene_props.py")
    flora_lower = nw_imp.load_flora_kinds(args.flora_kinds)
    prop_bboxes = nw_imp.load_prop_obstacle_bboxes(args.repo_root, nw_imp.DEFAULT_GAME_DIR)

    dst_scene_dir = args.repo_root / "SceneObj"
    archive_dir = args.repo_root / "SceneObj_Archive" / "nw_castle_exteriors_before"

    fort_cache: Dict[str, Tuple[int, int, List[tuple], bytes, dict]] = {}
    archived = 0

    for castle_id, src_fort, is_flagship, desc in targets:
        dst_name = f"scn_{castle_id}_exterior.sco"
        if nw_imp.archive_existing_once(dst_scene_dir, archive_dir, dst_name):
            archived += 1

        cached = fort_cache.get(src_fort)
        if cached is None:
            cached = build_castle_exterior_objects(
                nw_sco_path=nw_scene_dir / f"{src_fort}.sco",
                spec=nw_imp.SOURCE_SPECS[src_fort],
                props_lower=props_lower,
                flora_lower=flora_lower,
                prop_bboxes=prop_bboxes,
            )
            fort_cache[src_fort] = cached

        magic, ver, objs, tail, info = cached
        nw_imp.write_sco(dst_scene_dir / dst_name, magic, ver, objs, tail)
        tag = "FLAGSHIP" if is_flagship else "REGIONAL"
        ai_tag = f"BAKED({info['ai_verts']}v)" if info["baked"] else f"NATIVE({info['ai_verts']}v)"
        print(
            f"  [{tag}] {castle_id + '_exterior':20s} <- {src_fort:26s} | "
            f"sep={info['sep_m']:5.1f}m doors_sep={info['door_sep_m']:4.1f}m "
            f"eps={info['eps']:2d} pass={info['passages']} ai={ai_tag:14s} | {desc}"
        )

    if args.sync_module_scenes:
        upd = sync_module_scenes_file(args.repo_root / "Module_system" / "module_scenes.py", targets)
        print(f"Synced {upd} castle_*_exterior entries in Module_system/module_scenes.py")

    print(
        f"Done: wrote {len(targets)} campaign castle_exterior .sco files from {len(fort_cache)} NW forts "
        f"(archived {archived} medieval originals into {archive_dir})."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
