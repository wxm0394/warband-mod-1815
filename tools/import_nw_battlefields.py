#!/usr/bin/env python3
"""Idempotent importer for all 28 Napoleonic Wars battlefields (Tiers 1, 2 & 3) into Europe 1815.

Strictly enforces warband-scene-migration-sop:
  - Remaps all ot==0 scene prop IDs & names against Module_system/ID_scene_props.py
  - Drops all cross-mod ot==2 ground items, ot==5 passages, and invisible NW weather/end sentinels
  - Remaps all ot==4 flora objects against Warband Data/flora_kinds.txt & clamps v1 < n_meshes
  - Auto-bakes obstacle-carved Warband AI Meshes for all 13 Tier-2 maps (which have ai_sz == 12 in NW)
    using exact terrain_code polygon spacing (2m/3m/4m/5m) + ground_elevation RLE + BRF OBB carving
  - Rebuilds tight, conflict-free opposing Entry Points (ot==1) with right-handed facing matrices:
      * Quick Battle Field  (13 maps -> scn_quick_battle_scene_4..5, scn_quick_battle_field_6..16):
          EP 0..6 (Team 0) vs EP 16..22 (Team 1)
      * Quick Battle Siege  (15 maps -> scn_quick_battle_fort_1..15):
          EP 0..6, 10, 40..47 (Defenders inside fort) vs EP 16..22 (Attackers outside fort)
      * Campaign Field Pool (16 maps -> scn_quick_battle_1..7, scn_nw_campaign_field_8..16):
          EP 0..2 (Defenders) vs EP 4..5 (Attackers, mt_lead_charge)
  - Archives pre-existing target .sco files once into SceneObj_Archive/nw_tier1_before/

Standard library only.
"""
from __future__ import annotations

import argparse
from collections import deque
import math
import pathlib
import re
import shutil
import struct
import sys
from typing import Dict, List, Optional, Sequence, Set, Tuple

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
DEFAULT_NW_DIR = pathlib.Path("/agent_data/GOG Games/Mount Blade Warband/game/Modules/Napoleonic Wars")
DEFAULT_GAME_DIR = pathlib.Path("/agent_data/GOG Games/Mount Blade Warband/game")
DEFAULT_GAME_FLORA = DEFAULT_GAME_DIR / "Data" / "flora_kinds.txt"

NW_SENTINEL_PROPS = frozenset({
    "spr_mm_weather_rain",
    "spr_mm_weather_thunder",
    "spr_mm_weather_fog",
    "spr_ambience_sound_global_night",
    "spr_ambience_sound_local_night",
    "spr_ambience_sound_local_roof_rain",
    "spr_ambience_sound_local_stone_rain",
    "spr_ambience_sound_global_wind_snow",
    "spr_ambience_sound_global_day",
    "spr_mm_trees_end",
    "spr_mm_buttons_end",
    "spr_mm_destroyed_props_end",
    "spr_scene_props_end",
})

NW_FLORA_REMAP: Dict[str, str] = {
    "mm_tree1": "tree_1",
    "mm_tree2": "tree_3",
    "mm_tree3": "tree_4",
    "mm_tree7": "tree_7",
    "mm_tree8": "tree_8",
    "mm_tree9": "tree_9",
    "mm_tree10": "tree_10",
    "mm_tree11": "tree_11",
    "mm_big_tree": "tall_tree",
    "mm_aspen": "aspen",
    "mm_autumn_tree": "beech",
    "mm_pine_copy": "pine_1",
    "mm_northern": "pine_2",
    "mm_northern2": "pine_3",
    "mm_winter_tree": "snowy_pine",
    "mm_small_rock": "small_rock",
    "small_rock_mm_desert": "small_rock",
    "mm_big_rock": "rock",
    "mm_rock_desert": "rock",
    "mm_wheat": "wheat",
    "mm_bush_green": "big_bush",
    "mm_bush_green_new": "bush_new_1",
    "mm_giant_bush": "big_bush",
    "mm_old_bush": "bush_new_2",
    "mm_old_bush1": "bush_new_2",
    "mm_bush_orange": "bushes06_a",
    "mm_bush_winter": "dry_bush",
    "mm_bush_winter2": "dry_bush",
    "mm_desert": "dry_bush",
    "mm_desert_forest_plants": "bushes06_a",
    "mm_hedge1": "bushes02_a",
    "mm_hedge2": "bushes03_a",
    "mm_hedge5": "bushes03_a",
    "mm_hedge7": "bushes04_a",
    "mm_flowers": "blue_flower",
    "mm_flowers1": "yellow_flower",
    "mm_flowers2": "blue_flower",
    "mm_flower_bush": "yellow_flower",
    "mm_roses": "yellow_flower",
    "mm_mushrooms": "fern",
    "mm_random_stuff": "small_plant",
    "plant_forest3": "fern",
    "plant_forest4": "small_plant",
}

WALKABLE_MACRO_KEYWORDS = (
    "bridge",
    "trench",
    "earthwork",
    "ramp",
    "road",
    "pavement",
    "sidewalk",
    "stair",
    "ladder",
    "fortnew",
    "fortwall",
    "fort_wall",
    "bastion",
    "platform",
    "floor",
    "ground",
    "terrain",
    "pier",
    "dock",
    "quay",
)

# All 28 NW maps with exact NW terrain_code & outer_terrain metadata and optional explicit EP overrides
SOURCE_SPECS: Dict[str, dict] = {
    # --- Tier 1 (6 maps: native AI mesh, zero new BRFs) ---
    "scn_mp_schemmerbach": {
        "label": "Schemmerbach",
        "terrain_code": "0x0000000130010e0e0005fd84000011c60000285b00005cbe",
        "outer_terrain": "outer_terrain_plain",
        "team0_eps": [0, 1, 2, 3, 4, 5, 64],
        "team1_eps": [20, 21, 22, 23, 24, 65, 32],
    },
    "scn_mp_arabian_harbour": {
        "label": "Arabian Harbour",
        "terrain_code": "0x0000000130010e0e0005fd84000011c60000285b00005cbe",
        "outer_terrain": "outer_terrain_beach",
    },
    "scn_mp_fort_vincey": {
        "label": "Fort Vincey",
        "terrain_code": "0x0000000330004563000d23480000074800005c49000021c5",
        "outer_terrain": "outer_terrain_plain",
    },
    "scn_mp_fort_hohenfels": {
        "label": "Fort Hohenfels",
        "terrain_code": "0x000000023002a1ba0004210900003ca000006a8900007a7b",
        "outer_terrain": "outer_terrain_plain",
    },
    "scn_mp_fort_boyd": {
        "label": "Fort Boyd",
        "terrain_code": "0x0000000130010e0e0005fd84000011c60000285b00005cbe",
        "outer_terrain": "outer_terrain_plain",
    },
    "scn_mp_fort_nylas": {
        "label": "Fort Nylas",
        "terrain_code": "0x000000023002a1ba0004210900003ca000006a8900007a7b",
        "outer_terrain": "outer_terrain_plain",
    },
    # --- Tier 3 (9 maps: native AI mesh, Phase 5 BRF props) ---
    "scn_mp_french_farm": {
        "label": "French Farm",
        "terrain_code": "0x0000000130010e0e0005fd84000011c60000285b00005cbe",
        "outer_terrain": "outer_terrain_plain",
    },
    "scn_mp_roxburgh": {
        "label": "Roxburgh",
        "terrain_code": "0x0000000130010e0e0005fd84000011c60000285b00005cbe",
        "outer_terrain": "outer_terrain_plain",
    },
    "scn_mp_river_crossing": {
        "label": "River Crossing",
        "terrain_code": "0x0000000130010e0e0005fd84000011c60000285b00005cbe",
        "outer_terrain": "outer_terrain_plain",
        "team0_eps": [0, 9, 10, 11, 12, 64, 89],
        "team1_eps": [32, 31, 1, 2, 3, 4, 25],
    },
    "scn_mp_oaksfield_day": {
        "label": "Oaksfield",
        "terrain_code": "0x0000000130010e0e0005fd84000011c60000285b00005cbe",
        "outer_terrain": "outer_terrain_plain",
    },
    "scn_mp_spanish_farm": {
        "label": "Spanish Farm",
        "terrain_code": "0x0000000030000500000384e10000523400007cf5000028f8",
        "outer_terrain": "outer_terrain_steppe",
        "team0_eps": [0, 16, 17, 18, 19, 52, 42],
        "team1_eps": [32, 21, 22, 25, 48, 24, 23],
    },
    "scn_mp_strangefields": {
        "label": "Strangefields",
        "terrain_code": "0x0000000130010e0e0005fd84000011c60000285b00005cbe",
        "outer_terrain": "outer_terrain_plain",
        "team0_eps": [0, 25, 21, 22, 23, 24, 53],
        "team1_eps": [32, 1, 2, 39, 40, 4, 60],
    },
    "scn_mp_forest_pallisade": {
        "label": "Forest Palisade",
        "terrain_code": "0x000000003007b23280037cee0000364180004cdf00000895",
        "outer_terrain": "outer_terrain_plain",
    },
    "scn_mp_arabian_village_conq": {
        "label": "Arabian Village",
        "terrain_code": "0x000000012002a0b20004992700006e54000007fe00001fd2",
        "outer_terrain": "outer_terrain_steppe",
    },
    "scn_mp_naval": {
        "label": "Island Landing",
        "terrain_code": "0x0000000330004563000d23480000074800005c49000021c5",
        "outer_terrain": "outer_terrain_beach",
        "team0_eps": [1, 23, 24, 26, 27, 28, 29],
        "team1_eps": [10, 11, 12, 17, 18, 37, 38],
    },
    # --- Tier 2 Field (2 maps: baked AI mesh) ---
    "scn_mp_outlaws_den": {
        "label": "Outlaws Den",
        "terrain_code": "0x000000023002a1ba0004210900003ca000006a8900007a7b",
        "outer_terrain": "outer_terrain_beach",
    },
    "scn_mp_dust": {
        "label": "Desert Oasis",
        "terrain_code": "0x0000000050000000000310c4000000000000000000000000",
        "outer_terrain": "outer_terrain_desert",
    },
    # --- Tier 2 Siege / Fort Assault (11 maps: baked AI mesh) ---
    "scn_mp_siege_of_toulon": {
        "label": "Siege of Toulon",
        "terrain_code": "0x0000000020004db18004611400005c918000397b00004c2e",
        "outer_terrain": "outer_terrain_beach",
    },
    "scn_mp_citadelle_napoleon": {
        "label": "Citadelle Napoleon",
        "terrain_code": "0x0000000330004563000d23480000074800005c49000021c5",
        "outer_terrain": "outer_terrain_beach",
    },
    "scn_mp_fort_george": {
        "label": "Fort George",
        "terrain_code": "0x0000000330004563000d23480000074800005c49000021c5",
        "outer_terrain": "outer_terrain_beach",
    },
    "scn_mp_fort_mackinaw": {
        "label": "Fort Mackinaw",
        "terrain_code": "0x000000013000000080064190000041ef00005ae800003c55",
        "outer_terrain": "outer_terrain_beach",
    },
    "scn_mp_fort_fleetwood": {
        "label": "Fort Fleetwood",
        "terrain_code": "0x0000000330004563000d23480000074800005c49000021c5",
        "outer_terrain": "outer_terrain_beach",
    },
    "scn_mp_fort_refleax": {
        "label": "Fort Refleax",
        "terrain_code": "0x0000000330004563000d23480000074800005c49000021c5",
        "outer_terrain": "outer_terrain_plain",
    },
    "scn_mp_fort_brochet": {
        "label": "Fort Brochet",
        "terrain_code": "0x000000003009cde1000599630000423b00005756000000af",
        "outer_terrain": "outer_terrain_plain",
    },
    "scn_mp_fort_beaver": {
        "label": "Fort Beaver",
        "terrain_code": "0x0000000330004563000d23480000074800005c49000021c5",
        "outer_terrain": "outer_terrain_plain",
    },
    "scn_mp_fort_lyon": {
        "label": "Fort Lyon",
        "terrain_code": "0x000000023002a1ba0004210900003ca000006a8900007a7b",
        "outer_terrain": "outer_terrain_plain",
    },
    "scn_mp_saints_isle": {
        "label": "Saints Isle",
        "terrain_code": "0x00000001300389800003a4ea000058340000637a0000399b",
        "outer_terrain": "outer_terrain_beach",
    },
    "scn_mp_fort_de_chartres": {
        "label": "Fort de Chartres",
        "terrain_code": "0x00000001b0000000000709c2000041ef00005ae800003c55",
        "outer_terrain": "outer_terrain_plain",
    },
}

# 44 Target .sco files:
#   13 Quick Battle Field maps  (+ 3 existing Waterloo = 16 Custom Battle Field maps)
#   15 Quick Battle Siege maps  (= 15 Custom Battle Siege maps, 31 Custom Battle total)
#   16 Campaign Field Pool maps (mt_lead_charge via script_setup_random_scene)
MIGRATION_TARGETS: Tuple[Tuple[str, str, str], ...] = (
    # --- Quick Battle: Battle Mode (13 migrated slots) ---
    ("scn_quick_battle_scene_4", "scn_mp_schemmerbach", "qb_battle"),
    ("scn_quick_battle_scene_5", "scn_mp_arabian_harbour", "qb_battle"),
    ("scn_quick_battle_field_6", "scn_mp_french_farm", "qb_battle"),
    ("scn_quick_battle_field_7", "scn_mp_roxburgh", "qb_battle"),
    ("scn_quick_battle_field_8", "scn_mp_river_crossing", "qb_battle"),
    ("scn_quick_battle_field_9", "scn_mp_oaksfield_day", "qb_battle"),
    ("scn_quick_battle_field_10", "scn_mp_spanish_farm", "qb_battle"),
    ("scn_quick_battle_field_11", "scn_mp_strangefields", "qb_battle"),
    ("scn_quick_battle_field_12", "scn_mp_forest_pallisade", "qb_battle"),
    ("scn_quick_battle_field_13", "scn_mp_arabian_village_conq", "qb_battle"),
    ("scn_quick_battle_field_14", "scn_mp_naval", "qb_battle"),
    ("scn_quick_battle_field_15", "scn_mp_outlaws_den", "qb_battle"),
    ("scn_quick_battle_field_16", "scn_mp_dust", "qb_battle"),
    # --- Quick Battle: Siege / Fort Assault Mode (15 migrated slots) ---
    ("scn_quick_battle_fort_1", "scn_mp_fort_vincey", "qb_siege"),
    ("scn_quick_battle_fort_2", "scn_mp_fort_hohenfels", "qb_siege"),
    ("scn_quick_battle_fort_3", "scn_mp_fort_boyd", "qb_siege"),
    ("scn_quick_battle_fort_4", "scn_mp_fort_nylas", "qb_siege"),
    ("scn_quick_battle_fort_5", "scn_mp_siege_of_toulon", "qb_siege"),
    ("scn_quick_battle_fort_6", "scn_mp_citadelle_napoleon", "qb_siege"),
    ("scn_quick_battle_fort_7", "scn_mp_fort_george", "qb_siege"),
    ("scn_quick_battle_fort_8", "scn_mp_fort_mackinaw", "qb_siege"),
    ("scn_quick_battle_fort_9", "scn_mp_fort_fleetwood", "qb_siege"),
    ("scn_quick_battle_fort_10", "scn_mp_fort_refleax", "qb_siege"),
    ("scn_quick_battle_fort_11", "scn_mp_fort_brochet", "qb_siege"),
    ("scn_quick_battle_fort_12", "scn_mp_fort_beaver", "qb_siege"),
    ("scn_quick_battle_fort_13", "scn_mp_fort_lyon", "qb_siege"),
    ("scn_quick_battle_fort_14", "scn_mp_saints_isle", "qb_siege"),
    ("scn_quick_battle_fort_15", "scn_mp_fort_de_chartres", "qb_siege"),
    # --- Campaign Field Battle Pool: mt_lead_charge (16 migrated slots) ---
    ("scn_quick_battle_1", "scn_mp_schemmerbach", "campaign_field"),
    ("scn_quick_battle_2", "scn_mp_fort_vincey", "campaign_field"),
    ("scn_quick_battle_3", "scn_mp_fort_hohenfels", "campaign_field"),
    ("scn_quick_battle_4", "scn_mp_fort_boyd", "campaign_field"),
    ("scn_quick_battle_5", "scn_mp_fort_nylas", "campaign_field"),
    ("scn_quick_battle_6", "scn_mp_arabian_harbour", "campaign_field"),
    ("scn_quick_battle_7", "scn_mp_french_farm", "campaign_field"),
    ("scn_nw_campaign_field_8", "scn_mp_roxburgh", "campaign_field"),
    ("scn_nw_campaign_field_9", "scn_mp_river_crossing", "campaign_field"),
    ("scn_nw_campaign_field_10", "scn_mp_oaksfield_day", "campaign_field"),
    ("scn_nw_campaign_field_11", "scn_mp_spanish_farm", "campaign_field"),
    ("scn_nw_campaign_field_12", "scn_mp_strangefields", "campaign_field"),
    ("scn_nw_campaign_field_13", "scn_mp_forest_pallisade", "campaign_field"),
    ("scn_nw_campaign_field_14", "scn_mp_arabian_village_conq", "campaign_field"),
    ("scn_nw_campaign_field_15", "scn_mp_outlaws_den", "campaign_field"),
    ("scn_nw_campaign_field_16", "scn_mp_dust", "campaign_field"),
)


def load_id_scene_props(id_props_path: pathlib.Path) -> Dict[str, Tuple[str, int]]:
    """Return lower_spr_name -> (exact_spr_name, int_id)."""
    pat = re.compile(r"^(spr_[A-Za-z0-9_]+)\s*=\s*(\d+)\s*$")
    props_lower: Dict[str, Tuple[str, int]] = {}
    for line in id_props_path.read_text(encoding="utf-8", errors="replace").splitlines():
        m = pat.match(line.strip())
        if m:
            exact, idx = m.group(1), int(m.group(2))
            props_lower[exact.lower()] = (exact, idx)
    if not props_lower:
        raise RuntimeError(f"Failed to parse any spr_* IDs from {id_props_path}")
    return props_lower


def load_flora_kinds(flora_path: pathlib.Path) -> Dict[str, Tuple[int, str, int]]:
    """Return lower_flora_name -> (flora_idx, exact_name, num_submeshes)."""
    lines = flora_path.read_text(encoding="utf-8", errors="replace").splitlines()
    out: Dict[str, Tuple[int, str, int]] = {}
    idx = 0
    for line in lines[1:]:
        if line and not line[0].isspace():
            toks = line.split()
            name = toks[0]
            n_meshes = int(toks[2])
            out[name.lower()] = (idx, name, max(1, n_meshes))
            idx += 1
    if not out:
        raise RuntimeError(f"Failed to parse flora_kinds from {flora_path}")
    return out


# ---------------------------------------------------------------------------
# Minimal BRF mesh bbox loader for Tier-2 obstacle carving
# ---------------------------------------------------------------------------

def _r_str(buf: bytes, pos: int) -> Tuple[str, int]:
    ln = struct.unpack_from("<I", buf, pos)[0]
    pos += 4
    return buf[pos : pos + ln].decode("latin1", errors="replace"), pos + ln


def _scan_brf_mesh_bboxes(brf_path: pathlib.Path, out_bboxes: Dict[str, List[float]]) -> None:
    """Populate mesh_base_lower -> [xmin, xmax, ymin, ymax, zmin, zmax] (Warband Z-up)."""
    data = brf_path.read_bytes()
    m_off = data.find(b"\x04\x00\x00\x00mesh")
    if m_off < 0:
        return
    pos = m_off + 8
    n = len(data)
    if pos + 4 > n:
        return
    cnt = struct.unpack_from("<I", data, pos)[0]
    pos += 4
    for _ in range(cnt):
        mname, pos = _r_str(data, pos)
        mflags = struct.unpack_from("<I", data, pos)[0]
        pos += 4
        _, pos = _r_str(data, pos)  # mat
        pc = struct.unpack_from("<I", data, pos)[0]
        pos += 4
        # BRF stores (x, z_up, y) floats
        xmin = ymin = zmin = 1e9
        xmax = ymax = zmax = -1e9
        for k in range(pc):
            bx, bz, by = struct.unpack_from("<3f", data, pos + k * 12)
            if bx < xmin:
                xmin = bx
            if bx > xmax:
                xmax = bx
            if by < ymin:
                ymin = by
            if by > ymax:
                ymax = by
            if bz < zmin:
                zmin = bz
            if bz > zmax:
                zmax = bz
        pos += pc * 12
        bc = struct.unpack_from("<I", data, pos)[0]
        pos += 4
        for _b in range(bc):
            ec = struct.unpack_from("<I", data, pos + 4)[0]
            pos += 8 + 8 * ec
        ef = struct.unpack_from("<I", data, pos)[0]
        pos += 4
        for _e in range(ef):
            pos += 4
            epc = struct.unpack_from("<I", data, pos)[0]
            pos += 4 + 12 * epc
            enc = struct.unpack_from("<I", data, pos)[0]
            pos += 4 + 12 * enc
        vc = struct.unpack_from("<I", data, pos)[0]
        pos += 4
        wb = bool(mflags & 0x20000)
        tan = bool(mflags & 0x10000)
        pos += ((28 + (13 if tan else 0)) if wb else 36) * vc
        tc = struct.unpack_from("<I", data, pos)[0]
        pos += 4 + 12 * tc
        if ".lod" not in mname.lower() and pc > 0:
            base = mname.split(".")[0].lower()
            cur = out_bboxes.get(base)
            if cur is None:
                out_bboxes[base] = [xmin, xmax, ymin, ymax, zmin, zmax]
            else:
                cur[0] = min(cur[0], xmin)
                cur[1] = max(cur[1], xmax)
                cur[2] = min(cur[2], ymin)
                cur[3] = max(cur[3], ymax)
                cur[4] = min(cur[4], zmin)
                cur[5] = max(cur[5], zmax)


def load_prop_obstacle_bboxes(repo_root: pathlib.Path, game_dir: pathlib.Path) -> Dict[str, Tuple[float, float, float, float, float]]:
    """Return lower_spr_name -> (xmin, xmax, ymin, ymax, height) for solid obstacle props."""
    scene_props_txt = repo_root / "scene_props.txt"
    if not scene_props_txt.is_file():
        return {}
    prop_mesh_col: Dict[str, Tuple[str, str]] = {}
    for line in scene_props_txt.read_text(encoding="utf-8", errors="replace").splitlines():
        toks = line.split()
        if len(toks) >= 5 and toks[0].startswith("spr_"):
            sname = toks[0].lower()
            mname = toks[3].lower()
            cname = toks[4].lower()
            if cname != "0" and mname != "0":
                if not any(kw in sname or kw in mname for kw in WALKABLE_MACRO_KEYWORDS):
                    prop_mesh_col[sname] = (mname, cname)

    mesh_bboxes: Dict[str, List[float]] = {}
    brf_dirs = [
        repo_root / "Resource",
        repo_root / ".assets-src" / "Resource",
        pathlib.Path("/tmp/phase5_stage/Resource"),
        game_dir / "CommonRes",
    ]
    seen_names: Set[str] = set()
    for bdir in brf_dirs:
        if not bdir.is_dir():
            continue
        for bp in sorted(bdir.glob("*.brf")):
            key = bp.name.lower()
            if key in seen_names:
                continue
            seen_names.add(key)
            try:
                _scan_brf_mesh_bboxes(bp, mesh_bboxes)
            except Exception:
                continue

    out: Dict[str, Tuple[float, float, float, float, float]] = {}
    for sname, (mname, _cname) in prop_mesh_col.items():
        bb = mesh_bboxes.get(mname.split(".")[0])
        if bb is None:
            continue
        xmin, xmax, ymin, ymax, zmin, zmax = bb
        dx = xmax - xmin
        dy = ymax - ymin
        dz = zmax - zmin
        # Carve medium solid obstacles (walls, houses, rocks, palisades, cannons)
        # Skip flat ground clutter (< 1.15m tall) and giant terrain shells (> 48m)
        if dz >= 1.15 and max(dx, dy) <= 48.0 and min(dx, dy) >= 0.25:
            out[sname] = (xmin, xmax, ymin, ymax, dz)
    return out


# ---------------------------------------------------------------------------
# .sco binary I/O + AI mesh parsing & Tier-2 baking
# ---------------------------------------------------------------------------

def parse_sco(path: pathlib.Path) -> Tuple[int, int, List[tuple], bytes]:
    data = path.read_bytes()
    magic, ver, n_objs = struct.unpack_from("<III", data, 0)
    off = 12
    objs: List[tuple] = []
    for _ in range(n_objs):
        ot, sid = struct.unpack_from("<II", data, off)
        off += 8
        em = data[off : off + 52]
        off += 52
        slen = struct.unpack_from("<I", data, off)[0]
        off += 4
        sname = data[off : off + slen].decode("latin1")
        off += slen
        v1, v2 = struct.unpack_from("<II", data, off)
        off += 8
        if ver >= 2:
            sc = data[off : off + 12]
            off += 12
        else:
            sc = struct.pack("<3f", 1.0, 1.0, 1.0)
        objs.append((ot, sid, em, sname, v1, v2, sc))
    tail = data[off:]
    return magic, ver, objs, tail


def write_sco(path: pathlib.Path, magic: int, ver: int, objs: Sequence[tuple], tail: bytes) -> None:
    parts = [struct.pack("<III", magic, ver, len(objs))]
    for ot, sid, em, sname, v1, v2, sc in objs:
        sb = sname.encode("latin1")
        parts.append(struct.pack("<II", ot, sid))
        parts.append(em)
        parts.append(struct.pack("<I", len(sb)))
        parts.append(sb)
        parts.append(struct.pack("<II", v1, v2))
        if ver >= 2:
            parts.append(sc)
    parts.append(tail)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"".join(parts))


def extract_aimesh_vertices(ai_bytes: bytes) -> List[Tuple[float, float, float]]:
    if len(ai_bytes) <= 12:
        return []
    nv = struct.unpack_from("<I", ai_bytes, 0)[0]
    if 4 + nv * 12 > len(ai_bytes):
        return []
    return [struct.unpack_from("<3f", ai_bytes, 4 + i * 12) for i in range(nv)]


def decode_ground_elevation(gp: bytes) -> Tuple[int, int, List[float]]:
    if len(gp) < 20:
        raise RuntimeError(f"ground_paint tail too short ({len(gp)} bytes)")
    _magic, _sz, _nl, gx, gy = struct.unpack_from("<IIIII", gp, 0)
    elev = [0.0] * (gx * gy)
    idx = gp.find(b"ground_elevation")
    if idx < 0:
        return gx, gy, elev
    pos = idx + 16
    present = struct.unpack_from("<I", gp, pos)[0]
    pos += 4
    if not present:
        return gx, gy, elev
    cell = 0
    total = gx * gy
    while cell < total and pos + 8 <= len(gp):
        zskip, fcnt = struct.unpack_from("<II", gp, pos)
        pos += 8
        cell += zskip
        for _ in range(fcnt):
            if cell < total and pos + 4 <= len(gp):
                elev[cell] = struct.unpack_from("<f", gp, pos)[0]
            pos += 4
            cell += 1
    return gx, gy, elev


def bake_tier2_aimesh(
    objs: Sequence[tuple],
    gp_bytes: bytes,
    terrain_code: str,
    outer_terrain: str,
    prop_bboxes: Dict[str, Tuple[float, float, float, float, float]],
    safe_ep_coords: Sequence[Tuple[float, float, float]],
) -> Tuple[bytes, int, int]:
    """Bake an obstacle-carved, single-connected Warband AI Mesh from ground_elevation + props."""
    cell_size = 2.0 + float((int(terrain_code, 16) >> 160) & 0x3)
    gx, gy, elev = decode_ground_elevation(gp_bytes)

    def sample_elev(wx: float, wy: float) -> float:
        fx = min(max(wx / cell_size, 0.0), float(gx - 1))
        fy = min(max(wy / cell_size, 0.0), float(gy - 1))
        x0 = int(fx)
        y0 = int(fy)
        x1 = min(x0 + 1, gx - 1)
        y1 = min(y0 + 1, gy - 1)
        tx = fx - x0
        ty = fy - y0
        v00 = elev[y0 * gx + x0]
        v10 = elev[y0 * gx + x1]
        v01 = elev[y1 * gx + x0]
        v11 = elev[y1 * gx + x1]
        return (1.0 - ty) * ((1.0 - tx) * v00 + tx * v10) + ty * ((1.0 - tx) * v01 + tx * v11)

    # Reconstruct smooth procedural base Z from flora (ot==4) & ground EPs (ot==1)
    anchors: List[Tuple[float, float, float]] = []
    for ot, _sid, em, _sname, _v1, _v2, _sc in objs:
        if ot == 4:
            wx, wy, wz = struct.unpack_from("<3f", em, 40)
            anchors.append((wx, wy, wz - sample_elev(wx, wy)))
    if len(anchors) < 12:
        for ot, _sid, em, _sname, _v1, _v2, _sc in objs:
            if ot == 1:
                wx, wy, wz = struct.unpack_from("<3f", em, 40)
                anchors.append((wx, wy, wz - sample_elev(wx, wy)))

    # Coarse 16m grid IDW for smooth procedural terrain base
    world_w = (gx - 1) * cell_size
    world_h = (gy - 1) * cell_size
    cg_step = 16.0
    cgx = max(2, int(math.ceil(world_w / cg_step)) + 1)
    cgy = max(2, int(math.ceil(world_h / cg_step)) + 1)
    cgrid = [0.0] * (cgx * cgy)
    if anchors:
        for iy in range(cgy):
            wy = iy * cg_step
            for ix in range(cgx):
                wx = ix * cg_step
                wsum = 0.0
                zsum = 0.0
                for ax, ay, az in anchors:
                    d2 = (wx - ax) ** 2 + (wy - ay) ** 2 + 64.0
                    w = 1.0 / (d2 * math.sqrt(d2))
                    wsum += w
                    zsum += w * az
                cgrid[iy * cgx + ix] = zsum / wsum if wsum > 0.0 else 0.0

    def world_z(wx: float, wy: float) -> float:
        fx = min(max(wx / cg_step, 0.0), float(cgx - 1))
        fy = min(max(wy / cg_step, 0.0), float(cgy - 1))
        x0 = int(fx)
        y0 = int(fy)
        x1 = min(x0 + 1, cgx - 1)
        y1 = min(y0 + 1, cgy - 1)
        tx = fx - x0
        ty = fy - y0
        b00 = cgrid[y0 * cgx + x0]
        b10 = cgrid[y0 * cgx + x1]
        b01 = cgrid[y1 * cgx + x0]
        b11 = cgrid[y1 * cgx + x1]
        base = (1.0 - ty) * ((1.0 - tx) * b00 + tx * b10) + ty * ((1.0 - tx) * b01 + tx * b11)
        return base + sample_elev(wx, wy)

    # Project obstacle props into 2D OBBs with spatial hash buckets (16m buckets)
    pad = 0.35
    bucket_sz = 16.0
    obbs: List[Tuple[float, float, float, float, float, float, float, float]] = []
    buckets: Dict[Tuple[int, int], List[int]] = {}
    for ot, _sid, em, sname, _v1, _v2, sc in objs:
        if ot != 0:
            continue
        bb = prop_bboxes.get(sname.lower())
        if bb is None:
            continue
        vals = struct.unpack_from("<I12f", em, 0)
        r0x, r0y = vals[1], vals[2]
        r1x, r1y = vals[4], vals[5]
        px, py, pz = vals[10], vals[11], vals[12]
        sx, sy, _sz = struct.unpack_from("<3f", sc, 0)
        # Skip overhead arches/roofs suspended > 2.2m above ground or buried underground
        gz = world_z(px, py)
        if pz > gz + 2.2 or pz + bb[4] * max(sx, sy) < gz + 0.6:
            continue
        r0n = math.hypot(r0x, r0y) or 1.0
        r1n = math.hypot(r1x, r1y) or 1.0
        ux, uy = r0x / r0n, r0y / r0n
        vx, vy = r1x / r1n, r1y / r1n
        xmin, xmax = bb[0] * sx - pad, bb[1] * sx + pad
        ymin, ymax = bb[2] * sy - pad, bb[3] * sy + pad
        # Bounding AABB for spatial hash
        cx_local = 0.5 * (xmin + xmax)
        cy_local = 0.5 * (ymin + ymax)
        hx = 0.5 * (xmax - xmin)
        hy = 0.5 * (ymax - ymin)
        wcx = px + cx_local * ux + cy_local * vx
        wcy = py + cx_local * uy + cy_local * vy
        rad = abs(hx * ux) + abs(hy * vx) + abs(hx * uy) + abs(hy * vy)
        idx_obb = len(obbs)
        obbs.append((px, py, ux, uy, xmin, xmax, ymin, ymax))
        bx0 = int(math.floor((wcx - rad) / bucket_sz))
        bx1 = int(math.floor((wcx + rad) / bucket_sz))
        by0 = int(math.floor((wcy - rad) / bucket_sz))
        by1 = int(math.floor((wcy + rad) / bucket_sz))
        for biy in range(by0, by1 + 1):
            for bix in range(bx0, bx1 + 1):
                buckets.setdefault((bix, biy), []).append(idx_obb)

    def is_blocked_xy(wx: float, wy: float) -> bool:
        for ex, ey, _ez in safe_ep_coords:
            if (wx - ex) ** 2 + (wy - ey) ** 2 <= 16.0:  # 4.0m safe spawn disc
                return False
        cand = buckets.get((int(math.floor(wx / bucket_sz)), int(math.floor(wy / bucket_sz))))
        if not cand:
            return False
        for oidx in cand:
            px, py, ux, uy, xmin, xmax, ymin, ymax = obbs[oidx]
            dx = wx - px
            dy = wy - py
            # Note: right = u = (ux, uy), forward = v = (-uy, ux) for orthogonal Z-up props
            lx = dx * ux + dy * uy
            if lx < xmin or lx > xmax:
                continue
            ly = -dx * uy + dy * ux
            if ymin <= ly <= ymax:
                return True
        return False

    # Build quad grid at ~4m..10m resolution capped at ~6,400 active land quads
    is_coastal = outer_terrain == "outer_terrain_beach"
    min_step = 2 if cell_size <= 2.5 else 1
    if is_coastal:
        land_cells = sum(1 for iy in range(0, gy, 2) for ix in range(0, gx, 2) if world_z(ix * cell_size, iy * cell_size) >= -1.1) * 4
        step = max(min_step, int(math.sqrt(land_cells) // 84))
    else:
        step = max(min_step, int(max(gx, gy) // 84))
    margin_cells = max(2, int(round(8.0 / cell_size)))
    xs = list(range(margin_cells, gx - margin_cells, step))
    ys = list(range(margin_cells, gy - margin_cells, step))
    nx = len(xs)
    ny = len(ys)
    if nx < 4 or ny < 4:
        raise RuntimeError(f"Grid too small for AI Mesh: gx={gx}, gy={gy}")

    grid_z = [[world_z(ix * cell_size, iy * cell_size) for ix in xs] for iy in range(ny)]
    max_slope_dz = 1.05 * (step * cell_size)  # ~50 deg max walkable slope

    active = [[False] * (nx - 1) for _ in range(ny - 1)]
    for qy in range(ny - 1):
        for qx in range(nx - 1):
            z00 = grid_z[qy][qx]
            z10 = grid_z[qy][qx + 1]
            z11 = grid_z[qy + 1][qx + 1]
            z01 = grid_z[qy + 1][qx]
            zmin_q = min(z00, z10, z11, z01)
            zmax_q = max(z00, z10, z11, z01)
            cx = 0.5 * (xs[qx] + xs[qx + 1]) * cell_size
            cy = 0.5 * (ys[qy] + ys[qy + 1]) * cell_size
            near_ep = any((cx - ex) ** 2 + (cy - ey) ** 2 <= 25.0 for ex, ey, _ in safe_ep_coords)
            if not near_ep:
                if is_coastal and 0.25 * (z00 + z10 + z11 + z01) < -1.1:
                    continue
                if zmax_q - zmin_q > max_slope_dz:
                    continue
                if is_blocked_xy(cx, cy):
                    continue
            active[qy][qx] = True

    # Ensure all active EPs are connected on the main walkable component (carve narrow 1-quad corridors if walled off)
    comp_id = [[-1] * (nx - 1) for _ in range(ny - 1)]
    comp_sizes: Dict[int, int] = {}
    cid = 0
    for qy in range(ny - 1):
        for qx in range(nx - 1):
            if active[qy][qx] and comp_id[qy][qx] < 0:
                q = deque([(qx, qy)])
                comp_id[qy][qx] = cid
                cnt = 0
                while q:
                    cx_i, cy_i = q.popleft()
                    cnt += 1
                    for dx_i, dy_i in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        nx_i, ny_i = cx_i + dx_i, cy_i + dy_i
                        if 0 <= nx_i < nx - 1 and 0 <= ny_i < ny - 1:
                            if active[ny_i][nx_i] and comp_id[ny_i][nx_i] < 0:
                                comp_id[ny_i][nx_i] = cid
                                q.append((nx_i, ny_i))
                comp_sizes[cid] = cnt
                cid += 1

    if not comp_sizes:
        raise RuntimeError("Baked AI Mesh produced 0 active quads")

    qstep_m = step * cell_size
    x0_m = xs[0] * cell_size
    y0_m = ys[0] * cell_size
    ep_cids = set()
    for ex, ey, _ez in safe_ep_coords:
        eqx = min(max(int((ex - x0_m) / qstep_m), 0), nx - 2)
        eqy = min(max(int((ey - y0_m) / qstep_m), 0), ny - 2)
        if comp_id[eqy][eqx] >= 0:
            ep_cids.add(comp_id[eqy][eqx])

    if ep_cids:
        main_cid = max(ep_cids, key=lambda k: comp_sizes[k])
    else:
        main_cid = max(comp_sizes, key=lambda k: comp_sizes[k])

    # Connect every safe EP cell (and its entire island component!) straight to main_cid
    main_cells = [
        (qx, qy)
        for qy in range(ny - 1)
        for qx in range(nx - 1)
        if comp_id[qy][qx] == main_cid
    ]
    for ex, ey, _ez in safe_ep_coords:
        eqx = min(max(int((ex - x0_m) / qstep_m), 0), nx - 2)
        eqy = min(max(int((ey - y0_m) / qstep_m), 0), ny - 2)
        active[eqy][eqx] = True
        if comp_id[eqy][eqx] != main_cid and main_cells:
            tx, ty = min(main_cells, key=lambda c: (c[0] - eqx) ** 2 + (c[1] - eqy) ** 2)
            cx_i, cy_i = eqx, eqy
            while (cx_i, cy_i) != (tx, ty):
                active[cy_i][cx_i] = True
                comp_id[cy_i][cx_i] = main_cid
                if abs(tx - cx_i) >= abs(ty - cy_i) and cx_i != tx:
                    cx_i += 1 if tx > cx_i else -1
                elif cy_i != ty:
                    cy_i += 1 if ty > cy_i else -1

    # Re-flood from main_Cells to keep single clean connected component (no orphan rooftop/sea islands)
    keep = [[False] * (nx - 1) for _ in range(ny - 1)]
    seed_x, seed_y = main_cells[0]
    q = deque([(seed_x, seed_y)])
    keep[seed_y][seed_x] = True
    while q:
        cx_i, cy_i = q.popleft()
        for dx_i, dy_i in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx_i, ny_i = cx_i + dx_i, cy_i + dy_i
            if 0 <= nx_i < nx - 1 and 0 <= ny_i < ny - 1:
                if active[ny_i][nx_i] and not keep[ny_i][nx_i]:
                    keep[ny_i][nx_i] = True
                    q.append((nx_i, ny_i))

    # Serialize Warband AI Mesh binary: verts, unique undirected edges, CCW quad faces
    vert_map: Dict[Tuple[int, int], int] = {}
    verts_out: List[Tuple[float, float, float]] = []
    edge_map: Dict[Tuple[int, int], int] = {}
    edges_out: List[Tuple[int, int]] = []
    faces_out: List[Tuple[int, int, int, int, int, int, int, int]] = []

    def get_vert(ix: int, iy: int) -> int:
        key = (ix, iy)
        vid = vert_map.get(key)
        if vid is None:
            vid = len(verts_out)
            vert_map[key] = vid
            verts_out.append((xs[ix] * cell_size, ys[iy] * cell_size, grid_z[iy][ix] + 0.05))
        return vid

    def get_edge(va: int, vb: int) -> int:
        key = (va, vb) if va < vb else (vb, va)
        eid = edge_map.get(key)
        if eid is None:
            eid = len(edges_out)
            edge_map[key] = eid
            edges_out.append(key)
        return eid

    for qy in range(ny - 1):
        for qx in range(nx - 1):
            if not keep[qy][qx]:
                continue
            v0 = get_vert(qx, qy)
            v1 = get_vert(qx + 1, qy)
            v2 = get_vert(qx + 1, qy + 1)
            v3 = get_vert(qx, qy + 1)
            e0 = get_edge(v0, v1)
            e1 = get_edge(v1, v2)
            e2 = get_edge(v2, v3)
            e3 = get_edge(v3, v0)
            faces_out.append((v0, v1, v2, v3, e0, e1, e2, e3))

    buf = [struct.pack("<I", len(verts_out))]
    for vx, vy, vz in verts_out:
        buf.append(struct.pack("<3f", vx, vy, vz))
    buf.append(struct.pack("<I", len(edges_out)))
    for va, vb in edges_out:
        buf.append(struct.pack("<5i", -1, va, vb, -1, -1))
    buf.append(struct.pack("<I", len(faces_out)))
    for v0, v1, v2, v3, e0, e1, e2, e3 in faces_out:
        buf.append(struct.pack("<9I2i", 4, v0, v1, v2, v3, e0, e1, e2, e3, 1, 0))
    return b"".join(buf), len(verts_out), len(faces_out)


# ---------------------------------------------------------------------------
# Tight cluster Entry Point builder & facing matrix helpers
# ---------------------------------------------------------------------------

def make_facing_em(x: float, y: float, z: float, target_xy: Tuple[float, float]) -> bytes:
    """Construct Warband 52-byte transform matrix with forward (m[3..5]) aimed at target_xy."""
    dx = target_xy[0] - x
    dy = target_xy[1] - y
    dist = math.hypot(dx, dy)
    if dist < 1e-4:
        fx, fy = 0.0, 1.0
    else:
        fx, fy = dx / dist, dy / dist
    return struct.pack(
        "<I12f",
        0,
        fy, -fx, 0.0,
        fx,  fy, 0.0,
        0.0, 0.0, 1.0,
        x, y, z,
    )


def make_ep_obj(ep_no: int, pos: Tuple[float, float, float], target_xy: Tuple[float, float]) -> tuple:
    em = make_facing_em(pos[0], pos[1], pos[2], target_xy)
    sc = struct.pack("<3f", 1.0, 1.0, 1.0)
    return (1, 0, em, "", ep_no, 0, sc)


def centroid_xy(coords: Sequence[Tuple[float, float, float]]) -> Tuple[float, float]:
    n = len(coords)
    return (sum(c[0] for c in coords) / n, sum(c[1] for c in coords) / n)


def select_cluster_points(
    anchor: Tuple[float, float, float],
    count: int,
    src_eps: Dict[int, Tuple[float, float, float]],
    preferred_keys: Optional[Sequence[int]],
    ai_verts: Sequence[Tuple[float, float, float]],
    max_radius: float = 55.0,
) -> List[Tuple[float, float, float]]:
    """Pick `count` spawn points tightly clustered within `max_radius` of `anchor`."""
    chosen: List[Tuple[float, float, float]] = []

    if preferred_keys:
        for k in preferred_keys:
            if k in src_eps and len(chosen) < count:
                chosen.append(src_eps[k])
    else:
        chosen.append(anchor)
        candidates = sorted(
            src_eps.values(),
            key=lambda p: math.hypot(p[0] - anchor[0], p[1] - anchor[1]),
        )
        for pt in candidates:
            if len(chosen) >= count:
                break
            d_anc = math.hypot(pt[0] - anchor[0], pt[1] - anchor[1])
            if d_anc > max_radius:
                break
            if all(math.hypot(pt[0] - c[0], pt[1] - c[1]) >= 1.2 for c in chosen):
                chosen.append(pt)

    # Supplement from nearby walkable AI Mesh vertices if NW only placed 1 Battle EP (e.g. forest_pallisade)
    if len(chosen) < count and ai_verts:
        ai_cands = sorted(
            ai_verts,
            key=lambda p: math.hypot(p[0] - anchor[0], p[1] - anchor[1]),
        )
        for pt in ai_cands:
            if len(chosen) >= count:
                break
            d_anc = math.hypot(pt[0] - anchor[0], pt[1] - anchor[1])
            if d_anc < 2.5:
                continue
            if d_anc > max(max_radius, 35.0):
                break
            if all(math.hypot(pt[0] - c[0], pt[1] - c[1]) >= 3.2 for c in chosen):
                chosen.append(pt)

    # Final deterministic ring fallback around anchor if still short
    ring_idx = 0
    while len(chosen) < count:
        ang = ring_idx * (2.0 * math.pi / 7.0)
        rad = 4.0 + 2.0 * (ring_idx // 7)
        chosen.append((anchor[0] + rad * math.cos(ang), anchor[1] + rad * math.sin(ang), anchor[2]))
        ring_idx += 1

    return chosen[:count]


def resolve_team_clusters(
    src_eps: Dict[int, Tuple[float, float, float]],
    spec: dict,
    ai_verts: Sequence[Tuple[float, float, float]],
) -> Tuple[List[Tuple[float, float, float]], List[Tuple[float, float, float]], List[Tuple[float, float, float]], Tuple[float, float, float]]:
    """Return (team0_7, team1_7, siege_archers_8, siege_hold_1) tightly clustered around opposing anchors."""
    t0_pref = spec.get("team0_eps")
    t1_pref = spec.get("team1_eps")
    anc0 = src_eps[t0_pref[0]] if t0_pref else src_eps[0]
    anc1 = src_eps[t1_pref[0]] if t1_pref else src_eps[32]
    sep = math.hypot(anc1[0] - anc0[0], anc1[1] - anc0[1])
    cluster_r = min(55.0, 0.36 * sep)

    t0_pts = select_cluster_points(anc0, 7, src_eps, t0_pref, ai_verts, max_radius=cluster_r)
    t1_pts = select_cluster_points(anc1, 7, src_eps, t1_pref, ai_verts, max_radius=cluster_r)

    # For Siege mode: defenders (EP 0..6, hold EP 10, musketeers EP 40..47) all stay inside the fort radius around anc0
    fort_pool = select_cluster_points(anc0, 16, src_eps, None, ai_verts, max_radius=min(65.0, 0.42 * sep))
    hold_pt = src_eps[10] if (10 in src_eps and math.hypot(src_eps[10][0] - anc0[0], src_eps[10][1] - anc0[1]) <= min(65.0, 0.42 * sep)) else fort_pool[min(7, len(fort_pool) - 1)]
    arch_pts = fort_pool[8:16] if len(fort_pool) >= 16 else fort_pool[:8]
    return t0_pts, t1_pts, arch_pts, hold_pt


def build_entry_points(
    t0_pts: Sequence[Tuple[float, float, float]],
    t1_pts: Sequence[Tuple[float, float, float]],
    arch_pts: Sequence[Tuple[float, float, float]],
    hold_pt: Tuple[float, float, float],
    mode: str,
) -> List[tuple]:
    out: List[tuple] = []
    if mode == "qb_battle":
        c0 = centroid_xy(t0_pts)
        c1 = centroid_xy(t1_pts)
        for idx, pt in enumerate(t0_pts):
            out.append(make_ep_obj(idx, pt, c1))
        for idx, pt in enumerate(t1_pts):
            out.append(make_ep_obj(16 + idx, pt, c0))
    elif mode == "qb_siege":
        c0 = centroid_xy(t0_pts)
        c1 = centroid_xy(t1_pts)
        for idx, pt in enumerate(t0_pts):
            out.append(make_ep_obj(idx, pt, c1))
        out.append(make_ep_obj(10, hold_pt, c1))
        for idx, pt in enumerate(t1_pts):
            out.append(make_ep_obj(16 + idx, pt, c0))
        for idx, pt in enumerate(arch_pts):
            out.append(make_ep_obj(40 + idx, pt, c1))
    elif mode == "campaign_field":
        def_pts = t0_pts[:3]
        atk_pts = t1_pts[:2]
        c_def = centroid_xy(def_pts)
        c_atk = centroid_xy(atk_pts)
        for idx, pt in enumerate(def_pts):  # EP 0, 1, 2
            out.append(make_ep_obj(idx, pt, c_atk))
        for idx, pt in enumerate(atk_pts):  # EP 4, 5
            out.append(make_ep_obj(4 + idx, pt, c_def))
    else:
        raise ValueError(f"Unknown mode: {mode}")
    return out


def archive_existing_once(scene_dir: pathlib.Path, archive_dir: pathlib.Path, filename: str) -> bool:
    src = scene_dir / filename
    dst = archive_dir / filename
    if src.is_file() and not dst.exists():
        archive_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        return True
    return False


# Cache per source NW .sco so maps exported to both Quick Battle & Campaign aren't baked twice
class PreparedSource:
    def __init__(
        self,
        magic: int,
        ver: int,
        base_objs: List[tuple],
        tail: bytes,
        src_eps: Dict[int, Tuple[float, float, float]],
        ai_verts: List[Tuple[float, float, float]],
        baked: bool,
        ai_faces: int,
        stats: dict,
    ) -> None:
        self.magic = magic
        self.ver = ver
        self.base_objs = base_objs
        self.tail = tail
        self.src_eps = src_eps
        self.ai_verts = ai_verts
        self.baked = baked
        self.ai_faces = ai_faces
        self.stats = stats


def prepare_source_scene(
    nw_sco_path: pathlib.Path,
    spec: dict,
    props_lower: Dict[str, Tuple[str, int]],
    flora_lower: Dict[str, Tuple[int, str, int]],
    prop_bboxes: Dict[str, Tuple[float, float, float, float, float]],
) -> PreparedSource:
    magic, ver, objs, tail = parse_sco(nw_sco_path)
    ai_sz = struct.unpack_from("<I", tail, 0)[0] if len(tail) >= 4 else 0
    ai_bytes = tail[4 : 4 + ai_sz]
    gp_bytes = tail[4 + ai_sz :]

    src_eps: Dict[int, Tuple[float, float, float]] = {}
    base_objs: List[tuple] = []
    stats = {
        "props_remapped": 0,
        "flora_remapped": 0,
        "dropped_ot2": 0,
        "dropped_sentinels": 0,
        "dropped_passages": 0,
    }

    for ot, _sid, em, sname, v1, v2, sc in objs:
        if ot == 1:
            x, y, z = struct.unpack_from("<3f", em, 40)
            src_eps[v1] = (x, y, z)
            continue
        if ot == 2:
            stats["dropped_ot2"] += 1
            continue
        if ot == 5:
            stats["dropped_passages"] += 1
            continue
        if ot == 0:
            low = sname.lower()
            if low in NW_SENTINEL_PROPS:
                stats["dropped_sentinels"] += 1
                continue
            if low not in props_lower:
                raise RuntimeError(f"Unmapped scene prop '{sname}' in {nw_sco_path.name}")
            exact_name, new_id = props_lower[low]
            base_objs.append((0, new_id, em, exact_name, v1, v2, sc))
            stats["props_remapped"] += 1
            continue
        if ot == 4:
            target_flora = NW_FLORA_REMAP.get(sname, NW_FLORA_REMAP.get(sname.lower(), sname))
            low_f = target_flora.lower()
            if low_f not in flora_lower:
                raise RuntimeError(
                    f"Unmapped flora '{sname}' (-> '{target_flora}') in {nw_sco_path.name}"
                )
            f_idx, exact_fname, n_meshes = flora_lower[low_f]
            safe_v1 = v1 % n_meshes
            base_objs.append((4, f_idx, em, exact_fname, safe_v1, v2, sc))
            stats["flora_remapped"] += 1
            continue
        raise RuntimeError(f"Unexpected object type ot={ot} ('{sname}') in {nw_sco_path.name}")

    baked = False
    ai_faces = 0
    if ai_sz <= 12:
        # First resolve preliminary EP clusters so their spawn positions are protected & connected
        t0_pre, t1_pre, arch_pre, hold_pre = resolve_team_clusters(src_eps, spec, [])
        safe_eps = list(t0_pre) + list(t1_pre) + list(arch_pre) + [hold_pre]
        ai_bytes, _nv, ai_faces = bake_tier2_aimesh(
            objs=base_objs,
            gp_bytes=gp_bytes,
            terrain_code=spec["terrain_code"],
            outer_terrain=spec["outer_terrain"],
            prop_bboxes=prop_bboxes,
            safe_ep_coords=safe_eps,
        )
        tail = struct.pack("<I", len(ai_bytes)) + ai_bytes + gp_bytes
        baked = True

    ai_verts = extract_aimesh_vertices(ai_bytes)
    if len(ai_verts) < 16:
        raise RuntimeError(f"Scene {nw_sco_path.name} has insufficient AI Mesh vertices ({len(ai_verts)})")

    return PreparedSource(
        magic=magic,
        ver=ver,
        base_objs=base_objs,
        tail=tail,
        src_eps=src_eps,
        ai_verts=ai_verts,
        baked=baked,
        ai_faces=ai_faces,
        stats=stats,
    )


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--nw-dir", type=pathlib.Path, default=DEFAULT_NW_DIR)
    ap.add_argument("--repo-root", type=pathlib.Path, default=REPO_ROOT)
    ap.add_argument("--flora-kinds", type=pathlib.Path, default=DEFAULT_GAME_FLORA)
    args = ap.parse_args(argv)

    nw_scene_dir = args.nw_dir / "SceneObj"
    if not nw_scene_dir.is_dir():
        print(f"ERROR: NW SceneObj directory not found: {nw_scene_dir}", file=sys.stderr)
        return 1

    id_props_path = args.repo_root / "Module_system" / "ID_scene_props.py"
    props_lower = load_id_scene_props(id_props_path)
    flora_lower = load_flora_kinds(args.flora_kinds)
    prop_bboxes = load_prop_obstacle_bboxes(args.repo_root, DEFAULT_GAME_DIR)

    dst_scene_dir = args.repo_root / "SceneObj"
    archive_dir = args.repo_root / "SceneObj_Archive" / "nw_tier1_before"

    prepared_cache: Dict[str, PreparedSource] = {}
    archived_count = 0

    print(
        f"Loaded {len(props_lower)} spr_* IDs, {len(flora_lower)} flora kinds, "
        f"{len(prop_bboxes)} solid obstacle bboxes"
    )
    for dst_scn, src_scn, mode in MIGRATION_TARGETS:
        src_path = nw_scene_dir / f"{src_scn}.sco"
        dst_path = dst_scene_dir / f"{dst_scn}.sco"
        if not src_path.is_file():
            raise FileNotFoundError(f"Missing NW source .sco: {src_path}")

        if archive_existing_once(dst_scene_dir, archive_dir, f"{dst_scn}.sco"):
            archived_count += 1

        prep = prepared_cache.get(src_scn)
        if prep is None:
            prep = prepare_source_scene(
                nw_sco_path=src_path,
                spec=SOURCE_SPECS[src_scn],
                props_lower=props_lower,
                flora_lower=flora_lower,
                prop_bboxes=prop_bboxes,
            )
            prepared_cache[src_scn] = prep

        t0_pts, t1_pts, arch_pts, hold_pt = resolve_team_clusters(
            prep.src_eps, SOURCE_SPECS[src_scn], prep.ai_verts
        )
        ep_objs = build_entry_points(t0_pts, t1_pts, arch_pts, hold_pt, mode)
        c0 = centroid_xy(t0_pts[:3] if mode == "campaign_field" else t0_pts)
        c1 = centroid_xy(t1_pts[:2] if mode == "campaign_field" else t1_pts)
        sep = math.hypot(c1[0] - c0[0], c1[1] - c0[1])

        full_objs = list(prep.base_objs) + ep_objs
        write_sco(dst_path, prep.magic, prep.ver, full_objs, prep.tail)
        ai_tag = f"BAKED({len(prep.ai_verts)}v/{prep.ai_faces}f)" if prep.baked else f"NATIVE({len(prep.ai_verts)}v)"
        print(
            f"  [OK] {dst_scn:28s} <- {src_scn:28s} ({mode:14s}) | "
            f"props={prep.stats['props_remapped']:4d} flora={prep.stats['flora_remapped']:4d} "
            f"eps={len(ep_objs):2d} sep={sep:5.1f}m ai={ai_tag}"
        )

    print(
        f"Done: generated {len(MIGRATION_TARGETS)} .sco files from {len(prepared_cache)} NW maps "
        f"(archived {archived_count} original placeholders into {archive_dir})."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
