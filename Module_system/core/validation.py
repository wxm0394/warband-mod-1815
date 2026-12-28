#!/usr/bin/env python3
"""4-layer hard build validator for Europe 1815 (Warband 1.174 Python 3 Module System).

Layers:
  1. Duplicate ID checks across all 17 canonical Warband module tables.
  2. Troop inventory bounds, firearm/ammo pairing invariant, upgrade graph integrity
     (0 invalid targets, 0 cycles), and 1815 era-gear hygiene on campaign guards/elders.
  3. Exact try_begin / try_for_* / try_end control-flow block balance across all
     6 opcode-bearing modules (scripts, mission_templates, triggers, simple_triggers,
     game_menus, dialogs).
  4. CNS localization integrity: 0 missing real-item CNS keys, 0 duplicate keys,
     and 0 missing glyphs against Data/font_data.xml.
"""
from __future__ import annotations

import collections
import glob
import os
import re
import sys
from pathlib import Path
from typing import Any

MS_DIR = Path(__file__).resolve().parent.parent
REPO_DIR = MS_DIR.parent

if str(MS_DIR) not in sys.path:
    sys.path.insert(0, str(MS_DIR))

from header_items import itp_type_bullets, itp_type_musket, itp_type_pistol
from header_operations import (
    try_begin,
    try_end,
    try_for_agents,
    try_for_parties,
    try_for_players,
    try_for_prop_instances,
    try_for_range,
    try_for_range_backwards,
)

OPEN_OPS = {
    try_begin,
    try_for_range,
    try_for_range_backwards,
    try_for_parties,
    try_for_agents,
    try_for_prop_instances,
    try_for_players,
}

MEDIEVAL_FORBIDDEN_SUBSTRINGS = (
    "sarranid_cloth_robe",
    "short_bow",
    "light_crossbow",
    "nordic_shield",
    "hide_covered_round_shield",
)


def validate_layer1_duplicate_ids() -> list[str]:
    """Layer 1: Check duplicate IDs across all 17 canonical Warband module tables."""
    import module_animations
    import module_factions
    import module_game_menus
    import module_items
    import module_meshes
    import module_mission_templates
    import module_particle_systems
    import module_parties
    import module_party_templates
    import module_presentations
    import module_quests
    import module_scene_props
    import module_scenes
    import module_scripts
    import module_sounds
    import module_tableau_materials
    import module_troops

    tables: list[tuple[str, list[Any]]] = [
        ("items", module_items.items),
        ("troops", module_troops.troops),
        ("scripts", module_scripts.scripts),
        ("scenes", module_scenes.scenes),
        ("scene_props", module_scene_props.scene_props),
        ("mission_templates", module_mission_templates.mission_templates),
        ("game_menus", module_game_menus.game_menus),
        ("quests", module_quests.quests),
        ("parties", module_parties.parties),
        ("sounds", module_sounds.sounds),
        ("particle_systems", module_particle_systems.particle_systems),
        ("animations", module_animations.animations),
        ("presentations", module_presentations.presentations),
        ("meshes", module_meshes.meshes),
        ("tableau_materials", module_tableau_materials.tableaus),
        ("factions", module_factions.factions),
        ("party_templates", module_party_templates.party_templates),
    ]
    errors: list[str] = []
    for name, entries in tables:
        counts = collections.Counter(e[0] for e in entries)
        dups = sorted(k for k, c in counts.items() if c > 1)
        if dups:
            errors.append(f"[Layer 1] Duplicate IDs in {name}: {dups[:10]}")
    return errors


def validate_layer2_troops_and_gear() -> list[str]:
    """Layer 2: Troop inventory bounds, firearm/ammo pairing, upgrade DAG, and 1815 era hygiene."""
    import module_items
    import module_troops

    errors: list[str] = []
    num_items = len(module_items.items)
    itm_names = {i: it[0] for i, it in enumerate(module_items.items)}

    for trp in module_troops.troops:
        tid, tname, _, _flags, _, _, _fac, inv = trp[:8]
        has_gun = False
        has_bullets = False
        for entry in inv:
            iid = entry[0] if isinstance(entry, tuple) else entry
            if not (0 <= iid < num_items):
                errors.append(f"[Layer 2] Out-of-bounds item index {iid} on troop {tid}")
                continue
            itype = module_items.items[iid][3] & 0xFF
            if itype in (itp_type_musket, itp_type_pistol):
                has_gun = True
            elif itype == itp_type_bullets:
                has_bullets = True

            # Era-gear hygiene on campaign guards, village elders, craftsmen, huntresses
            if (
                tid.endswith("_elder")
                or tid.endswith("_master_craftsman")
                or tid == "hunter_woman"
            ):
                iname = itm_names[iid].lower()
                for bad in MEDIEVAL_FORBIDDEN_SUBSTRINGS:
                    if bad in iname:
                        errors.append(
                            f"[Layer 2] Medieval/anachronistic item '{iname}' on {tid}"
                        )

        skip_ammo_check = any(
            x in tid
            for x in (
                "multiplayer",
                "coop_",
                "_end",
                "player",
                "trp_temp",
                "relative_of",
                "npc",
                "knight_",
                "kingdom_",
                "lady",
            )
        )
        if not skip_ammo_check:
            if has_gun and not has_bullets:
                errors.append(f"[Layer 2] Troop {tid} ({tname}) has firearm but NO bullets")
            if has_bullets and not has_gun:
                errors.append(f"[Layer 2] Troop {tid} ({tname}) has bullets but NO firearm")

    # Upgrade graph integrity (0 invalid targets, 0 cycles)
    trp_txt = (MS_DIR / "module_troops.py").read_text(encoding="utf-8", errors="replace")
    all_trp_ids = {t[0] for t in module_troops.troops}
    adj: dict[str, list[str]] = collections.defaultdict(list)
    for m in re.finditer(
        r'\bupgrade2?\s*\(\s*troops\s*,\s*"([^"]+)"\s*,\s*"([^"]+)"(?:\s*,\s*"([^"]+)")?\s*\)',
        trp_txt,
    ):
        src, d1, d2 = m.group(1), m.group(2), m.group(3)
        for dst in (d1, d2):
            if not dst:
                continue
            if src not in all_trp_ids or dst not in all_trp_ids:
                errors.append(f"[Layer 2] Invalid upgrade edge: {src} -> {dst}")
            else:
                adj[src].append(dst)

    state: dict[str, int] = {}

    def dfs(u: str, path: list[str]) -> None:
        state[u] = 1
        for v in adj[u]:
            if state.get(v) == 1:
                cycle = path[path.index(v) :] + [v]
                errors.append(f"[Layer 2] Upgrade cycle detected: {' -> '.join(cycle)}")
            elif state.get(v, 0) == 0:
                dfs(v, path + [v])
        state[u] = 2

    for node in list(adj.keys()):
        if state.get(node, 0) == 0:
            dfs(node, [node])

    return errors


def _check_block_balance(label: str, ops: list[Any], errors: list[str]) -> None:
    depth = 0
    for idx, op in enumerate(ops):
        code = op[0] if isinstance(op, (tuple, list)) else op
        if code in OPEN_OPS:
            depth += 1
        elif code == try_end:
            depth -= 1
            if depth < 0:
                errors.append(f"[Layer 3] Extra try_end in {label} at op #{idx}")
                depth = 0
    if depth != 0:
        errors.append(f"[Layer 3] Unclosed try block (depth={depth}) in {label}")


def validate_layer3_control_flow() -> list[str]:
    """Layer 3: Exact try_begin/try_for_*/try_end balance across all 6 opcode modules."""
    import module_dialogs
    import module_game_menus
    import module_mission_templates
    import module_scripts
    import module_simple_triggers
    import module_triggers

    errors: list[str] = []
    for s in module_scripts.scripts:
        _check_block_balance(f"script:{s[0]}", s[1], errors)
    for i, t in enumerate(module_triggers.triggers):
        _check_block_balance(f"trigger[{i}]:cond", t[3], errors)
        _check_block_balance(f"trigger[{i}]:cons", t[4], errors)
    for i, t in enumerate(module_simple_triggers.simple_triggers):
        _check_block_balance(f"simple_trigger[{i}]", t[1], errors)
    for mt in module_mission_templates.mission_templates:
        for ti, t in enumerate(mt[5]):
            _check_block_balance(f"mt:{mt[0]}[{ti}]:cond", t[3], errors)
            _check_block_balance(f"mt:{mt[0]}[{ti}]:cons", t[4], errors)
    for gm in module_game_menus.game_menus:
        _check_block_balance(f"menu:{gm[0]}:ops", gm[4], errors)
        for opt in gm[5]:
            _check_block_balance(f"menu:{gm[0]}:{opt[0]}:cond", opt[1], errors)
            _check_block_balance(f"menu:{gm[0]}:{opt[0]}:cons", opt[3], errors)
    for i, d in enumerate(module_dialogs.dialogs):
        _check_block_balance(f"dialog[{i}]:{d[1]}:cond", d[2], errors)
        _check_block_balance(f"dialog[{i}]:{d[1]}:cons", d[5], errors)
    return errors


def validate_layer4_cns_localization() -> list[str]:
    """Layer 4: CNS CSV duplicate keys, real-item key coverage, and font_data.xml glyphs."""
    import module_items

    errors: list[str] = []
    cns_dir = REPO_DIR / "languages" / "cns"
    font_xml = REPO_DIR / "Data" / "font_data.xml"
    if not cns_dir.is_dir():
        return [f"[Layer 4] Missing CNS directory: {cns_dir}"]

    font_codes: set[int] = set()
    if font_xml.is_file():
        xml_text = font_xml.read_text(encoding="utf-8", errors="replace")
        font_codes = {int(c) for c in re.findall(r'<character\s+code="(\d+)"', xml_text)}

    cns_item_keys: set[str] = set()
    missing_glyphs: set[str] = set()

    for csv_path in sorted(glob.glob(str(cns_dir / "*.csv"))):
        bn = os.path.basename(csv_path)
        seen: set[str] = set()
        for line_no, raw in enumerate(
            Path(csv_path).read_text(encoding="utf-8", errors="replace").splitlines(), 1
        ):
            if not raw or "|" not in raw:
                continue
            k, v = raw.split("|", 1)
            if k in seen:
                errors.append(f"[Layer 4] Duplicate CNS key '{k}' in {bn}:{line_no}")
            seen.add(k)
            if bn == "item_kinds.csv":
                cns_item_keys.add(k)
            if font_codes:
                for ch in v:
                    cp = ord(ch)
                    if cp > 127 and cp not in font_codes:
                        missing_glyphs.add(ch)

    if missing_glyphs:
        errors.append(
            f"[Layer 4] {len(missing_glyphs)} CNS chars missing in Data/font_data.xml: "
            f"{''.join(sorted(missing_glyphs)[:20])}"
        )

    missing_items: list[str] = []
    for itm in module_items.items:
        iid, iname = itm[0], itm[1]
        if iid in ("no_item", "items_end") or iname.startswith("{!}") or "INVALID" in iname:
            continue
        if f"itm_{iid}" not in cns_item_keys:
            missing_items.append(f"itm_{iid}")
        if f"itm_{iid}_pl" not in cns_item_keys:
            missing_items.append(f"itm_{iid}_pl")

    if missing_items:
        errors.append(
            f"[Layer 4] {len(missing_items)} real-item CNS keys missing in item_kinds.csv "
            f"(sample: {missing_items[:8]})"
        )
    return errors


def run_all_validations() -> list[str]:
    """Run Layers 1-4 and return combined error list."""
    errors: list[str] = []
    errors.extend(validate_layer1_duplicate_ids())
    errors.extend(validate_layer2_troops_and_gear())
    errors.extend(validate_layer3_control_flow())
    errors.extend(validate_layer4_cns_localization())
    return errors


def main() -> int:
    errors = run_all_validations()
    if errors:
        print(f"VALIDATION FAILED ({len(errors)} error(s)):", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1
    print("4-layer hard validation PASSED (0 errors).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
