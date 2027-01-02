#!/usr/bin/env python3
"""Idempotent importer for the 6 Tier-1 Napoleonic Wars battlefields into Europe 1815.

Strictly enforces warband-scene-migration-sop:
  - Remaps all ot==0 scene prop IDs & names against Module_system/ID_scene_props.py
  - Drops all cross-mod ot==2 ground items, ot==5 passages, and invisible NW weather/end sentinels
  - Remaps all ot==4 flora objects against Warband Data/flora_kinds.txt & clamps v1 < n_meshes
  - Rebuilds opposing Entry Points (ot==1) with verified right-handed facing matrices:
      * Quick Battle Field  (scn_quick_battle_scene_4..5): EP 0..6 (Team 0) vs EP 16..22 (Team 1)
      * Quick Battle Siege  (scn_quick_battle_fort_1..4):  EP 0..6, 10, 40..47 (Defenders) vs EP 16..22 (Attackers)
      * Campaign Field Pool (scn_quick_battle_1..6):       EP 0..2 (Defenders) vs EP 4..5 (Attackers, lead_charge)
  - Preserves each source .sco's native magic, version, AI Mesh, and ground_paint tail
  - Archives pre-existing target .sco files once into SceneObj_Archive/nw_tier1_before/

Standard library only.
"""
from __future__ import annotations

import argparse
import math
import pathlib
import re
import shutil
import struct
import sys
from typing import Dict, List, Sequence, Tuple

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
DEFAULT_NW_DIR = pathlib.Path("/agent_data/GOG Games/Mount Blade Warband/game/Modules/Napoleonic Wars")
DEFAULT_GAME_FLORA = pathlib.Path("/agent_data/GOG Games/Mount Blade Warband/game/Data/flora_kinds.txt")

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
    "mm_big_rock": "rock",
    "mm_wheat": "wheat",
    "mm_bush_green": "big_bush",
    "mm_bush_green_new": "bush_new_1",
    "mm_giant_bush": "big_bush",
    "mm_old_bush1": "bush_new_2",
    "mm_bush_orange": "bushes06_a",
    "mm_bush_winter": "dry_bush",
    "mm_bush_winter2": "dry_bush",
    "mm_desert": "dry_bush",
    "mm_desert_forest_plants": "bushes06_a",
    "mm_hedge1": "bushes02_a",
    "mm_hedge2": "bushes03_a",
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

# Source map definitions:
#   team0_qb_eps: 7 NW EPs for Quick Battle Team 0 (-> EP 0..6)
#   team1_qb_eps: 7 NW EPs for Quick Battle Team 1 (-> EP 16..22)
#   siege_archers_eps: 8 NW EPs inside fort for Quick Battle Siege defender archers (-> EP 40..47)
#   siege_hold_ep: 1 NW EP inside fort for defender hold anchor (-> EP 10)
#   camp_def_eps: 3 NW EPs for Campaign lead_charge Team 0 Defenders (-> EP 0..2)
#   camp_atk_eps: 2 NW EPs for Campaign lead_charge Team 1 Attackers (-> EP 4..5)
SOURCE_SPECS: Dict[str, dict] = {
    "scn_mp_schemmerbach": {
        "label": "Schemmerbach",
        "team0_qb_eps": [0, 1, 2, 3, 4, 5, 64],
        "team1_qb_eps": [20, 21, 22, 23, 24, 65, 32],
        "camp_def_eps": [0, 1, 2],
        "camp_atk_eps": [20, 21],
    },
    "scn_mp_arabian_harbour": {
        "label": "Arabian Harbour",
        "team0_qb_eps": [0, 1, 2, 3, 4, 5, 6],
        "team1_qb_eps": [32, 33, 34, 35, 36, 37, 38],
        "camp_def_eps": [0, 1, 2],
        "camp_atk_eps": [32, 33],
    },
    "scn_mp_fort_vincey": {
        "label": "Fort Vincey",
        "team0_qb_eps": [0, 1, 2, 3, 4, 5, 6],
        "team1_qb_eps": [32, 33, 34, 35, 36, 37, 38],
        "siege_hold_ep": 10,
        "siege_archers_eps": [16, 17, 18, 19, 20, 21, 22, 23],
        "camp_def_eps": [0, 1, 2],
        "camp_atk_eps": [32, 33],
    },
    "scn_mp_fort_hohenfels": {
        "label": "Fort Hohenfels",
        "team0_qb_eps": [0, 1, 2, 3, 4, 5, 6],
        "team1_qb_eps": [32, 33, 34, 35, 36, 37, 38],
        "siege_hold_ep": 10,
        "siege_archers_eps": [16, 17, 18, 19, 20, 21, 22, 23],
        "camp_def_eps": [0, 1, 2],
        "camp_atk_eps": [32, 33],
    },
    "scn_mp_fort_boyd": {
        "label": "Fort Boyd",
        "team0_qb_eps": [0, 1, 2, 3, 4, 5, 6],
        "team1_qb_eps": [32, 33, 34, 35, 36, 37, 38],
        "siege_hold_ep": 10,
        "siege_archers_eps": [16, 17, 18, 19, 20, 21, 22, 23],
        "camp_def_eps": [0, 1, 2],
        "camp_atk_eps": [32, 33],
    },
    "scn_mp_fort_nylas": {
        "label": "Fort Nylas",
        "team0_qb_eps": [0, 1, 2, 3, 4, 5, 6],
        "team1_qb_eps": [32, 33, 34, 35, 36, 37, 38],
        "siege_hold_ep": 10,
        "siege_archers_eps": [16, 17, 18, 19, 20, 21, 22, 23],
        "camp_def_eps": [0, 1, 2],
        "camp_atk_eps": [32, 33],
    },
}

MIGRATION_TARGETS: Tuple[Tuple[str, str, str], ...] = (
    # Quick Battle - Field Battle mode (qb_battle)
    ("scn_quick_battle_scene_4", "scn_mp_schemmerbach", "qb_battle"),
    ("scn_quick_battle_scene_5", "scn_mp_arabian_harbour", "qb_battle"),
    # Quick Battle - Siege / Fort Assault mode (qb_siege)
    ("scn_quick_battle_fort_1", "scn_mp_fort_vincey", "qb_siege"),
    ("scn_quick_battle_fort_2", "scn_mp_fort_hohenfels", "qb_siege"),
    ("scn_quick_battle_fort_3", "scn_mp_fort_boyd", "qb_siege"),
    ("scn_quick_battle_fort_4", "scn_mp_fort_nylas", "qb_siege"),
    # Campaign Field Battle Pool (mt_lead_charge via script_setup_random_scene)
    ("scn_quick_battle_1", "scn_mp_schemmerbach", "campaign_field"),
    ("scn_quick_battle_2", "scn_mp_fort_vincey", "campaign_field"),
    ("scn_quick_battle_3", "scn_mp_fort_hohenfels", "campaign_field"),
    ("scn_quick_battle_4", "scn_mp_fort_boyd", "campaign_field"),
    ("scn_quick_battle_5", "scn_mp_fort_nylas", "campaign_field"),
    ("scn_quick_battle_6", "scn_mp_arabian_harbour", "campaign_field"),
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


def make_facing_em(x: float, y: float, z: float, target_xy: Tuple[float, float]) -> bytes:
    """Construct Warband 52-byte transform matrix with forward (m[3..5]) aimed at target_xy."""
    dx = target_xy[0] - x
    dy = target_xy[1] - y
    dist = math.hypot(dx, dy)
    if dist < 1e-4:
        fx, fy = 0.0, 1.0
    else:
        fx, fy = dx / dist, dy / dist
    # Right-handed basis verified on 1815 quick_battle_scene_1..3:
    #   right   s = (fy, -fx, 0)
    #   forward f = (fx,  fy, 0)
    #   up      u = (0,   0,  1)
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


def build_entry_points(src_eps: Dict[int, Tuple[float, float, float]], spec: dict, mode: str) -> List[tuple]:
    out: List[tuple] = []
    if mode == "qb_battle":
        t0_pts = [src_eps[k] for k in spec["team0_qb_eps"]]
        t1_pts = [src_eps[k] for k in spec["team1_qb_eps"]]
        c0 = centroid_xy(t0_pts)
        c1 = centroid_xy(t1_pts)
        for idx, pt in enumerate(t0_pts):
            out.append(make_ep_obj(idx, pt, c1))
        for idx, pt in enumerate(t1_pts):
            out.append(make_ep_obj(16 + idx, pt, c0))
    elif mode == "qb_siege":
        t0_pts = [src_eps[k] for k in spec["team0_qb_eps"]]
        t1_pts = [src_eps[k] for k in spec["team1_qb_eps"]]
        arch_pts = [src_eps[k] for k in spec["siege_archers_eps"]]
        hold_pt = src_eps[spec["siege_hold_ep"]]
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
        def_pts = [src_eps[k] for k in spec["camp_def_eps"]]
        atk_pts = [src_eps[k] for k in spec["camp_atk_eps"]]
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


def convert_scene(
    nw_sco_path: pathlib.Path,
    dst_sco_path: pathlib.Path,
    spec: dict,
    mode: str,
    props_lower: Dict[str, Tuple[str, int]],
    flora_lower: Dict[str, Tuple[int, str, int]],
) -> dict:
    magic, ver, objs, tail = parse_sco(nw_sco_path)
    ai_sz = struct.unpack_from("<I", tail, 0)[0] if len(tail) >= 4 else 0
    if ai_sz <= 12:
        raise RuntimeError(f"Source {nw_sco_path.name} lacks AI Mesh (ai_sz={ai_sz})")

    src_eps: Dict[int, Tuple[float, float, float]] = {}
    new_objs: List[tuple] = []
    stats = {
        "props_remapped": 0,
        "flora_remapped": 0,
        "dropped_ot2": 0,
        "dropped_sentinels": 0,
        "dropped_passages": 0,
    }

    for ot, sid, em, sname, v1, v2, sc in objs:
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
            sl = sname.lower()
            if sl in NW_SENTINEL_PROPS and sl not in props_lower:
                stats["dropped_sentinels"] += 1
                continue
            if sl not in props_lower:
                raise RuntimeError(f"{nw_sco_path.name}: unmapped scene prop {sname!r}")
            exact_name, new_sid = props_lower[sl]
            new_objs.append((0, new_sid, em, exact_name, v1, v2, sc))
            stats["props_remapped"] += 1
            continue
        if ot == 4:
            fl = sname.lower()
            target_fl = NW_FLORA_REMAP.get(fl, fl)
            if target_fl not in flora_lower:
                raise RuntimeError(f"{nw_sco_path.name}: unmapped flora kind {sname!r} (-> {target_fl!r})")
            f_idx, f_exact, n_meshes = flora_lower[target_fl]
            clamped_v1 = v1 % n_meshes
            new_objs.append((4, f_idx, em, f_exact, clamped_v1, v2, sc))
            stats["flora_remapped"] += 1
            continue
        new_objs.append((ot, sid, em, sname, v1, v2, sc))

    ep_objs = build_entry_points(src_eps, spec, mode)
    new_objs.extend(ep_objs)
    stats["eps_written"] = len(ep_objs)
    stats["ai_mesh_bytes"] = ai_sz

    write_sco(dst_sco_path, magic, ver, new_objs, tail)
    return stats


def main() -> int:
    parser = argparse.ArgumentParser(description="Import 6 Tier-1 NW battlefields into Europe 1815.")
    parser.add_argument("--repo-root", default=str(REPO_ROOT), help="Target 1815 repository root")
    parser.add_argument("--nw-dir", default=str(DEFAULT_NW_DIR), help="Source Napoleonic Wars module directory")
    parser.add_argument("--flora-file", default=str(DEFAULT_GAME_FLORA), help="Warband Data/flora_kinds.txt path")
    args = parser.parse_args()

    repo_root = pathlib.Path(args.repo_root).resolve()
    nw_dir = pathlib.Path(args.nw_dir).resolve()
    flora_file = pathlib.Path(args.flora_file).resolve()

    id_props_path = repo_root / "Module_system" / "ID_scene_props.py"
    scene_dir = repo_root / "SceneObj"
    archive_dir = repo_root / "SceneObj_Archive" / "nw_tier1_before"

    props_lower = load_id_scene_props(id_props_path)
    flora_lower = load_flora_kinds(flora_file)

    archived_count = 0
    for dst_sid, src_sid, mode in MIGRATION_TARGETS:
        fn = f"{dst_sid}.sco"
        if archive_existing_once(scene_dir, archive_dir, fn):
            archived_count += 1
        src_path = nw_dir / "SceneObj" / f"{src_sid}.sco"
        dst_path = scene_dir / fn
        spec = SOURCE_SPECS[src_sid]
        st = convert_scene(src_path, dst_path, spec, mode, props_lower, flora_lower)
        print(
            f"[OK] {dst_sid:25s} <- {src_sid:23s} ({mode:14s}) | "
            f"props={st['props_remapped']:4d} flora={st['flora_remapped']:4d} "
            f"eps={st['eps_written']:2d} drop_ot2={st['dropped_ot2']:2d} "
            f"drop_sent={st['dropped_sentinels']} ai={st['ai_mesh_bytes']}B"
        )

    print(f"\nCompleted 12 battlefield .sco migrations (archived {archived_count} original file(s) to {archive_dir}).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
