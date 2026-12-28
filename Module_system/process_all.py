#!/usr/bin/env python3
"""Single-process fast Python 3 Module System compiler + 4-layer validator for Europe 1815.

Combines:
  - O(1) find_object lookup cache (inspired by SnS_remake)
  - Automatic ID_items / ID_scene_props bootstrap to prevent circular deadlocks
  - In-place module_animations name restoration after process_animations.py
  - Canonical 29-step compilation + 4-layer core.validation hard gate
"""
from __future__ import annotations

import importlib
import os
import re
import runpy
import sys
import time
from pathlib import Path

MS_DIR = Path(__file__).resolve().parent
if str(MS_DIR) not in sys.path:
    sys.path.insert(0, str(MS_DIR))
os.chdir(str(MS_DIR))

import header_common
from process_common import convert_to_identifier

_FIND_OBJ_CACHE: dict[tuple[int, int], dict[str, int]] = {}


def _fast_find_object(objects: list, object_id: str) -> int:
    target = convert_to_identifier(object_id).lower()
    cache_key = (id(objects), len(objects))
    table = _FIND_OBJ_CACHE.get(cache_key)
    if table is None:
        table = {}
        for idx, obj in enumerate(objects):
            k = obj[0]
            if isinstance(k, str):
                kl = k.lower()
                if kl not in table:
                    table[kl] = idx
        _FIND_OBJ_CACHE[cache_key] = table
    return table.get(target, -1)


header_common.find_object = _fast_find_object

PROCESS_SCRIPTS = [
    "process_init.py",
    "process_global_variables.py",
    "process_strings.py",
    "process_skills.py",
    "process_music.py",
    "process_animations.py",
    "process_meshes.py",
    "process_sounds.py",
    "process_skins.py",
    "process_map_icons.py",
    "process_factions.py",
    "process_items.py",
    "process_scenes.py",
    "process_troops.py",
    "process_particle_sys.py",
    "process_scene_props.py",
    "process_tableau_materials.py",
    "process_presentations.py",
    "process_party_tmps.py",
    "process_parties.py",
    "process_quests.py",
    "process_info_pages.py",
    "process_scripts.py",
    "process_mission_tmps.py",
    "process_game_menus.py",
    "process_simple_triggers.py",
    "process_dialogs.py",
    "process_global_variables_unused.py",
    "process_postfx.py",
]


def _bootstrap_ids() -> None:
    """Pre-generate ID_items.py and ID_scene_props.py to break circular import deadlocks."""
    from module_items import items

    with open(MS_DIR / "ID_items.py", "w", encoding="utf-8") as f:
        for idx, itm in enumerate(items):
            f.write(f"itm_{convert_to_identifier(itm[0])} = {idx}\n")

    from module_scene_props import scene_props

    with open(MS_DIR / "ID_scene_props.py", "w", encoding="utf-8") as f:
        for idx, prop in enumerate(scene_props):
            safe_id = re.sub(r"[^0-9A-Za-z_]", "_", prop[0])
            f.write(f"spr_{safe_id} = {idx}\n")

    for mod_name in ("ID_items", "ID_scene_props"):
        if mod_name in sys.modules:
            importlib.reload(sys.modules[mod_name])


def main() -> int:
    t0 = time.perf_counter()
    _bootstrap_ids()

    import module_animations

    orig_anim_names = [a[0] for a in module_animations.animations]

    for script_name in PROCESS_SCRIPTS:
        if script_name == "process_parties.py":
            for id_mod in (
                "ID_troops",
                "ID_party_templates",
                "ID_factions",
                "ID_quests",
                "ID_menus",
                "ID_scripts",
                "ID_map_icons",
            ):
                if id_mod in sys.modules:
                    importlib.reload(sys.modules[id_mod])
            if "module_parties" in sys.modules:
                importlib.reload(sys.modules["module_parties"])

        if "process_operations" in sys.modules:
            sys.modules["process_operations"].find_object = _fast_find_object

        runpy.run_path(str(MS_DIR / script_name), run_name="__main__")

        if script_name == "process_animations.py":
            for idx, name in enumerate(orig_anim_names):
                module_animations.animations[idx][0] = name
            _FIND_OBJ_CACHE.pop(
                (id(module_animations.animations), len(module_animations.animations)),
                None,
            )

    from core.validation import run_all_validations

    errors = run_all_validations()
    elapsed = time.perf_counter() - t0
    if errors:
        print(
            f"\n[FAIL] 4-layer validation failed ({len(errors)} errors) in {elapsed:.2f}s:",
            file=sys.stderr,
        )
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    print(f"\n[OK] Single-process build + 4-layer validation succeeded in {elapsed:.2f}s.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
