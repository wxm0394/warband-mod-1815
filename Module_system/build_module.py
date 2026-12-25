#!/usr/bin/env python3
"""Cross-platform, CWD-independent Python 3 build script for Mount & Blade: Warband Module System."""
import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

MS_DIR = Path(__file__).resolve().parent
REPO_DIR = MS_DIR.parent

STEPS = [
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

EXPECTED_TXT_OUTPUTS = [
    "actions.txt",
    "conversation.txt",
    "dialog_states.txt",
    "factions.txt",
    "info_pages.txt",
    "item_kinds1.txt",
    "map_icons.txt",
    "menus.txt",
    "meshes.txt",
    "mission_templates.txt",
    "music.txt",
    "particle_systems.txt",
    "parties.txt",
    "party_templates.txt",
    "postfx.txt",
    "presentations.txt",
    "quests.txt",
    "quick_strings.txt",
    "scene_props.txt",
    "scenes.txt",
    "scripts.txt",
    "simple_triggers.txt",
    "skills.txt",
    "skins.txt",
    "sounds.txt",
    "strings.txt",
    "tableau_materials.txt",
    "triggers.txt",
    "troops.txt",
]

TRACKED_ID_FILES = [
    "ID_items.py",
    "ID_troops.py",
    "ID_scenes.py",
    "ID_scene_props.py",
    "ID_factions.py",
    "ID_parties.py",
    "ID_map_icons.py",
    "ID_music.py",
]

ID_LINE_RE = re.compile(r"^([A-Za-z0-9_]+)\s*=\s*(\d+)\s*$")


def read_id_map(path: Path) -> dict[str, int]:
    if not path.exists():
        return {}
    out: dict[str, int] = {}
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        m = ID_LINE_RE.match(line.strip())
        if m:
            out[m.group(1)] = int(m.group(2))
    return out


def bootstrap_dynamic_ids() -> None:
    """Pre-sync ID_items.py and ID_scene_props.py so step 1 (process_init.py) never fails on newly appended IDs."""
    code = (
        "import module_items, module_scene_props, process_common\n"
        "with open('ID_items.py', 'w', encoding='utf-8') as f:\n"
        "    for i, it in enumerate(module_items.items):\n"
        "        f.write('itm_%s = %d\\n' % (process_common.convert_to_identifier(it[0]), i))\n"
        "with open('ID_scene_props.py', 'w', encoding='utf-8') as f:\n"
        "    for i, sp in enumerate(module_scene_props.scene_props):\n"
        "        f.write('spr_%s = %d\\n' % (sp[0], i))\n"
    )
    res = subprocess.run([sys.executable, "-c", code], cwd=str(MS_DIR))
    if res.returncode != 0:
        print("BUILD FAILED during ID bootstrap (ID_items.py / ID_scene_props.py)", file=sys.stderr)
        sys.exit(res.returncode)


def check_outputs() -> list[str]:
    missing: list[str] = []
    for name in EXPECTED_TXT_OUTPUTS:
        p = REPO_DIR / name
        if not p.exists() or p.stat().st_size == 0:
            missing.append(name)
    return missing


def diff_id_snapshots(before: dict[str, dict[str, int]], after: dict[str, dict[str, int]]) -> dict[str, dict]:
    report: dict[str, dict] = {}
    for fname in TRACKED_ID_FILES:
        b = before.get(fname, {})
        a = after.get(fname, {})
        shifted = [(k, b[k], a[k]) for k in b if k in a and b[k] != a[k]]
        removed = sorted(k for k in b if k not in a)
        added = sorted(k for k in a if k not in b)
        if shifted or removed or added:
            report[fname] = {
                "shifted": shifted,
                "removed": removed,
                "added": added,
            }
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="Build Mount & Blade: Warband 1815 Module System.")
    parser.add_argument(
        "--check-id-drift",
        action="store_true",
        help="Fail with non-zero exit code if any existing ID index shifts or is removed.",
    )
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="Suppress individual process_*.py stdout unless a step fails.",
    )
    args = parser.parse_args()

    before_ids = {f: read_id_map(MS_DIR / f) for f in TRACKED_ID_FILES}
    bootstrap_dynamic_ids()

    for idx, step in enumerate(STEPS, 1):
        step_path = MS_DIR / step
        if not step_path.exists():
            print(f"BUILD FAILED: missing processor {step_path}", file=sys.stderr)
            return 1
        res = subprocess.run(
            [sys.executable, step],
            cwd=str(MS_DIR),
            stdout=(subprocess.PIPE if args.quiet else None),
            stderr=(subprocess.PIPE if args.quiet else None),
            text=True,
        )
        if res.returncode != 0:
            if args.quiet:
                if res.stdout:
                    print(res.stdout, end="")
                if res.stderr:
                    print(res.stderr, end="", file=sys.stderr)
            print(f"BUILD FAILED at step {idx}/{len(STEPS)} ({step}, exit code {res.returncode})", file=sys.stderr)
            return res.returncode

    missing = check_outputs()
    if missing:
        print(f"BUILD FAILED: missing or empty compiled outputs: {', '.join(missing)}", file=sys.stderr)
        return 1

    after_ids = {f: read_id_map(MS_DIR / f) for f in TRACKED_ID_FILES}
    id_diff = diff_id_snapshots(before_ids, after_ids)
    drift_found = False
    for fname, info in id_diff.items():
        if info["shifted"] or info["removed"]:
            drift_found = True
            print(
                f"ID DRIFT in {fname}: shifted={len(info['shifted'])}, removed={len(info['removed'])}",
                file=sys.stderr,
            )
        elif info["added"]:
            print(f"ID appended in {fname}: +{len(info['added'])}")

    if args.check_id_drift and drift_found:
        print("BUILD FAILED: --check-id-drift detected shifted or removed IDs.", file=sys.stderr)
        return 1

    print(
        f"\n______________________________\n\n"
        f"Build succeeded ({len(STEPS)} steps, {len(EXPECTED_TXT_OUTPUTS)} compiled .txt verified)."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
