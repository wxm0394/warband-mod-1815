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
