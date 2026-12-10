#!/usr/bin/env python3
"""Cross-platform Python 3 build script for Mount & Blade: Warband Module System."""
import subprocess
import sys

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

def main():
    for step in STEPS:
        res = subprocess.run([sys.executable, step])
        if res.returncode != 0:
            print(f"BUILD FAILED at {step} (exit code {res.returncode})", file=sys.stderr)
            sys.exit(res.returncode)
    print("\n______________________________\n\nScript processing has ended.")

if __name__ == "__main__":
    main()
