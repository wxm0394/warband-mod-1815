"""Automated unit & regression tests for Europe 1815 Module System and data integrity."""
from __future__ import annotations

import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
MS_DIR = REPO_ROOT / "Module_system"
if str(MS_DIR) not in sys.path:
    sys.path.insert(0, str(MS_DIR))

from core import validation


def test_layer1_no_duplicate_ids():
    errors = validation.validate_layer1_duplicate_ids()
    assert errors == [], f"Layer 1 duplicate ID errors: {errors}"


def test_layer2_troops_gear_and_upgrade_dag():
    errors = validation.validate_layer2_troops_and_gear()
    assert errors == [], f"Layer 2 troop/gear errors: {errors}"


def test_layer3_control_flow_block_balance():
    errors = validation.validate_layer3_control_flow()
    assert errors == [], f"Layer 3 try/try_end errors: {errors}"


def test_layer4_cns_localization_and_font_glyphs():
    errors = validation.validate_layer4_cns_localization()
    assert errors == [], f"Layer 4 CNS localization errors: {errors}"


def test_british_castle_guard_has_musket_and_cartridges():
    import module_items
    import module_troops

    itm_names = {i: it[0] for i, it in enumerate(module_items.items)}
    guard = next(t for t in module_troops.troops if t[0] == "khergit_castle_guard")
    inv_names = {itm_names[x[0] if isinstance(x, tuple) else x] for x in guard[7]}
    assert "nwe_british_brown_bess" in inv_names
    assert "cartridges" in inv_names


def test_module_ini_version_and_no_duplicate_non_resource_keys():
    ini_text = (REPO_ROOT / "module.ini").read_text(encoding="utf-8", errors="replace")
    assert re.search(r"^\s*works_with_version_max\s*=\s*1174\b", ini_text, re.M)
    seen: set[str] = set()
    dups: list[str] = []
    for raw in ini_text.splitlines():
        s = raw.strip()
        if not s or s.startswith("#") or "=" not in s:
            continue
        k = s.split("=", 1)[0].strip()
        if k in ("load_resource", "load_mod_resource", "load_module_resource"):
            continue
        if k in seen:
            dups.append(k)
        seen.add(k)
    assert dups == [], f"Duplicate non-resource keys in module.ini: {dups}"


def test_nw_tier1_battlefields_metadata_and_sco_integrity():
    import math
    import struct
    import module_constants
    import module_scenes
    import module_scene_props
    import module_strings

    scene_map = {sc[0]: sc for sc in module_scenes.scenes}
    str_map = {st[0]: st[1] for st in module_strings.strings}
    prop_id_by_name = {f"spr_{sp[0]}": idx for idx, sp in enumerate(module_scene_props.scene_props)}

    assert module_constants.quick_battle_battle_scenes_end == "scn_quick_battle_maps_end"
    assert module_constants.quick_battle_battle_scenes_2_begin == "scn_quick_battle_field_6"
    assert module_constants.quick_battle_battle_scenes_2_end == "scn_quick_battle_fields_end"
    assert module_constants.quick_battle_siege_scenes_begin == "scn_quick_battle_fort_1"
    assert module_constants.quick_battle_siege_scenes_end == "scn_quick_battle_forts_end"
    assert module_constants.quick_battle_scene_names_begin == "str_nw_quick_battle_scene_1"

    for i in range(1, 32):
        assert f"nw_quick_battle_scene_{i}" in str_map

    expected_targets = {
        # 13 migrated Custom Battle Field maps
        "quick_battle_scene_4": ("qb_battle", "outer_terrain_plain"),
        "quick_battle_scene_5": ("qb_battle", "outer_terrain_beach"),
        "quick_battle_field_6": ("qb_battle", "outer_terrain_plain"),
        "quick_battle_field_7": ("qb_battle", "outer_terrain_plain"),
        "quick_battle_field_8": ("qb_battle", "outer_terrain_plain"),
        "quick_battle_field_9": ("qb_battle", "outer_terrain_plain"),
        "quick_battle_field_10": ("qb_battle", "outer_terrain_steppe"),
        "quick_battle_field_11": ("qb_battle", "outer_terrain_plain"),
        "quick_battle_field_12": ("qb_battle", "outer_terrain_plain"),
        "quick_battle_field_13": ("qb_battle", "outer_terrain_steppe"),
        "quick_battle_field_14": ("qb_battle", "outer_terrain_beach"),
        "quick_battle_field_15": ("qb_battle", "outer_terrain_beach"),
        "quick_battle_field_16": ("qb_battle", "outer_terrain_desert"),
        # 15 migrated Custom Battle Siege / Fort Assault maps
        "quick_battle_fort_1": ("qb_siege", "outer_terrain_plain"),
        "quick_battle_fort_2": ("qb_siege", "outer_terrain_plain"),
        "quick_battle_fort_3": ("qb_siege", "outer_terrain_plain"),
        "quick_battle_fort_4": ("qb_siege", "outer_terrain_plain"),
        "quick_battle_fort_5": ("qb_siege", "outer_terrain_beach"),
        "quick_battle_fort_6": ("qb_siege", "outer_terrain_beach"),
        "quick_battle_fort_7": ("qb_siege", "outer_terrain_beach"),
        "quick_battle_fort_8": ("qb_siege", "outer_terrain_beach"),
        "quick_battle_fort_9": ("qb_siege", "outer_terrain_beach"),
        "quick_battle_fort_10": ("qb_siege", "outer_terrain_plain"),
        "quick_battle_fort_11": ("qb_siege", "outer_terrain_plain"),
        "quick_battle_fort_12": ("qb_siege", "outer_terrain_plain"),
        "quick_battle_fort_13": ("qb_siege", "outer_terrain_plain"),
        "quick_battle_fort_14": ("qb_siege", "outer_terrain_beach"),
        "quick_battle_fort_15": ("qb_siege", "outer_terrain_plain"),
        # 16 migrated Campaign Field Pool maps (mt_lead_charge)
        "quick_battle_1": ("campaign_field", "outer_terrain_plain"),
        "quick_battle_2": ("campaign_field", "outer_terrain_plain"),
        "quick_battle_3": ("campaign_field", "outer_terrain_plain"),
        "quick_battle_4": ("campaign_field", "outer_terrain_plain"),
        "quick_battle_5": ("campaign_field", "outer_terrain_plain"),
        "quick_battle_6": ("campaign_field", "outer_terrain_beach"),
        "quick_battle_7": ("campaign_field", "outer_terrain_plain"),
        "nw_campaign_field_8": ("campaign_field", "outer_terrain_plain"),
        "nw_campaign_field_9": ("campaign_field", "outer_terrain_plain"),
        "nw_campaign_field_10": ("campaign_field", "outer_terrain_plain"),
        "nw_campaign_field_11": ("campaign_field", "outer_terrain_steppe"),
        "nw_campaign_field_12": ("campaign_field", "outer_terrain_plain"),
        "nw_campaign_field_13": ("campaign_field", "outer_terrain_plain"),
        "nw_campaign_field_14": ("campaign_field", "outer_terrain_steppe"),
        "nw_campaign_field_15": ("campaign_field", "outer_terrain_beach"),
        "nw_campaign_field_16": ("campaign_field", "outer_terrain_desert"),
    }

    scene_dir = REPO_ROOT / "SceneObj"
    for sc_id, (mode, expected_outer) in expected_targets.items():
        assert sc_id in scene_map, f"Missing scene in module_scenes.py: {sc_id}"
        sc_tuple = scene_map[sc_id]
        assert sc_tuple[10] == expected_outer, f"{sc_id} outer_terrain mismatch: {sc_tuple[10]}"

        if not scene_dir.is_dir():
            continue  # Sparse CI checkout omits binary SceneObj/

        sco_path = scene_dir / f"scn_{sc_id}.sco"
        assert sco_path.is_file(), f"Missing migrated .sco: {sco_path}"
        data = sco_path.read_bytes()
        _magic, ver, n_objs = struct.unpack_from("<III", data, 0)
        off = 12
        eps: dict[int, tuple[tuple[float, float, float], tuple[float, ...]]] = {}
        ot2_count = 0
        for _ in range(n_objs):
            ot, sid = struct.unpack_from("<II", data, off)
            off += 8
            em = data[off : off + 52]
            off += 52
            slen = struct.unpack_from("<I", data, off)[0]
            off += 4
            sname = data[off : off + slen].decode("latin1")
            off += slen
            v1, _v2 = struct.unpack_from("<II", data, off)
            off += 8 + (12 if ver >= 2 else 0)
            if ot == 2:
                ot2_count += 1
            elif ot == 0:
                assert sname in prop_id_by_name, f"{sc_id}: unknown prop {sname}"
                assert sid == prop_id_by_name[sname], f"{sc_id}: unmapped sid {sid} for {sname}"
            elif ot == 1:
                m = struct.unpack_from("<9f", em, 4)
                pos = struct.unpack_from("<3f", em, 40)
                eps[v1] = (pos, m)

        tail = data[off:]
        ai_sz = struct.unpack_from("<I", tail, 0)[0]
        assert ot2_count == 0, f"{sc_id}: cross-mod ot==2 items must be 0, got {ot2_count}"
        assert ai_sz > 12, f"{sc_id}: missing AI mesh (ai_sz={ai_sz})"

        if mode in ("qb_battle", "qb_siege"):
            for k in range(7):
                assert k in eps and (16 + k) in eps, f"{sc_id}: missing QB EP {k} or {16+k}"
            if mode == "qb_siege":
                assert 10 in eps
                for k in range(40, 48):
                    assert k in eps, f"{sc_id}: missing siege archer EP {k}"
            p0, m0 = eps[0]
            p1, m1 = eps[16]
        else:
            for k in (0, 1, 4):
                assert k in eps, f"{sc_id}: missing campaign lead_charge EP {k}"
            p0, m0 = eps[0]
            p1, m1 = eps[4]

        dx, dy = p1[0] - p0[0], p1[1] - p0[1]
        dist = math.hypot(dx, dy)
        assert dist > 80.0, f"{sc_id}: opposing spawns too close ({dist:.1f}m)"
        ux, uy = dx / dist, dy / dist
        assert (m0[3] * ux + m0[4] * uy) > 0.7, f"{sc_id}: Team 0 forward not facing Team 1"
        assert (m1[3] * (-ux) + m1[4] * (-uy)) > 0.7, f"{sc_id}: Team 1 forward not facing Team 0"


def test_nw_campaign_castle_exteriors_siege_and_courtyard_integrity():
    import math
    import struct
    import module_game_menus
    import module_scene_props
    import module_scenes

    # 1. Verify mnu_town preserves Native 3D scene Passage v2 indices 2..8
    town_menu = next(m for m in module_game_menus.game_menus if m[0] == "town")
    item_ids = [item[0] for item in town_menu[5]]
    assert item_ids[2] == "town_castle"
    assert item_ids[3] == "town_center"
    assert item_ids[4] == "town_tavern"
    assert item_ids[5] == "town_merchant"
    assert item_ids[6] == "town_arena"
    assert item_ids[7] == "town_dungeon"
    assert item_ids[8] == "castle_inspect"

    # 2. Verify all 44 migrated campaign castle_*_exterior scenes (excluding customized 3, 5, 31, 39)
    protected = {3, 5, 31, 39}
    coastal_beach = {1, 10, 11, 15, 26, 44, 45}
    scene_map = {sc[0]: sc for sc in module_scenes.scenes}
    prop_id_by_name = {f"spr_{sp[0]}": idx for idx, sp in enumerate(module_scene_props.scene_props)}
    scene_dir = REPO_ROOT / "SceneObj"
    required_eps = {0, 1, 2, 3, 7, 10, 11, 15, 23, 24, 40, 41, 42, 43, 44, 45, 46, 47}

    for cid in range(1, 49):
        if cid in protected:
            continue
        sc_id = f"castle_{cid}_exterior"
        expected_outer = "outer_terrain_beach" if cid in coastal_beach else "outer_terrain_plain"
        assert scene_map[sc_id][10] == expected_outer, f"{sc_id}: expected {expected_outer}, got {scene_map[sc_id][10]}"

        if not scene_dir.is_dir():
            continue  # Sparse CI checkout omits binary SceneObj/

        sco_path = scene_dir / f"scn_{sc_id}.sco"
        assert sco_path.is_file(), f"Missing castle exterior .sco: {sco_path}"
        data = sco_path.read_bytes()
        _magic, ver, n_objs = struct.unpack_from("<III", data, 0)
        off = 12
        eps: dict[int, tuple[tuple[float, float, float], tuple[float, ...]]] = {}
        passages: dict[tuple[int, int], tuple[float, float, float]] = {}
        ot2_count = 0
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
            off += 8 + (12 if ver >= 2 else 0)
            if ot == 2:
                ot2_count += 1
            elif ot == 0:
                assert sname in prop_id_by_name, f"{sc_id}: unknown prop {sname}"
                assert sid == prop_id_by_name[sname], f"{sc_id}: unmapped sid {sid} for {sname}"
            elif ot == 1:
                eps[v1] = (struct.unpack_from("<3f", em, 40), struct.unpack_from("<9f", em, 4))
            elif ot == 5:
                passages[(v1, v2)] = struct.unpack_from("<3f", em, 40)

        tail = data[off:]
        ai_sz = struct.unpack_from("<I", tail, 0)[0]
        assert ot2_count == 0, f"{sc_id}: ot==2 items must be 0"
        assert ai_sz > 12, f"{sc_id}: missing AI mesh (ai_sz={ai_sz})"
        missing_eps = required_eps - set(eps)
        assert not missing_eps, f"{sc_id}: missing required EPs {sorted(missing_eps)}"
        assert (0, 2) in passages and (0, 7) in passages, f"{sc_id}: missing Hall (0,2) or Prison (0,7) passage"

        # Attacker EP 0 vs Defender Hold EP 10 separation & facing
        p_atk, m_atk = eps[0]
        p_def, m_def = eps[10]
        dx, dy = p_def[0] - p_atk[0], p_def[1] - p_atk[1]
        sep = math.hypot(dx, dy)
        assert sep > 100.0, f"{sc_id}: siege attacker/defender too close ({sep:.1f}m)"
        ux, uy = dx / sep, dy / sep
        assert (m_atk[3] * ux + m_atk[4] * uy) > 0.7, f"{sc_id}: Attacker EP 0 not facing fort"
        assert (m_def[3] * (-ux) + m_def[4] * (-uy)) > 0.7, f"{sc_id}: Defender EP 10 not facing attackers"

        # Prison Guard EP 24 & landing EPs 2/7 must align horizontally AND vertically with Hall/Prison Passages
        pg_pos = eps[24][0]
        pris_pos = passages[(0, 7)]
        hall_pos = passages[(0, 2)]
        assert math.hypot(pg_pos[0] - pris_pos[0], pg_pos[1] - pris_pos[1]) <= 4.0, (
            f"{sc_id}: Prison Guard EP 24 too far from Prison Passage (0,7)"
        )
        assert abs(pris_pos[2] - pg_pos[2]) <= 2.2, (
            f"{sc_id}: vertical Z mismatch between Prison Passage ({pris_pos[2]:.2f}) and EP 24 ({pg_pos[2]:.2f})"
        )
        assert abs(hall_pos[2] - eps[2][0][2]) <= 2.2, (
            f"{sc_id}: vertical Z mismatch between Hall Passage ({hall_pos[2]:.2f}) and EP 2 ({eps[2][0][2]:.2f})"
        )
