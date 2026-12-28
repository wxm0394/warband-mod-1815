#!/usr/bin/env python3
"""P2-A verification script for Modules/1815."""

import os
import re
import subprocess
import sys

MOD_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MS_DIR = os.path.join(MOD_DIR, "Module_system")

errors = []


def read_lines(path):
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        return f.readlines()


def strip_comment(line):
    in_single = False
    in_double = False
    escaped = False
    for idx, ch in enumerate(line):
        if escaped:
            escaped = False
            continue
        if ch == "\\":
            escaped = True
            continue
        if ch == "'" and not in_double:
            in_single = not in_single
        elif ch == '"' and not in_single:
            in_double = not in_double
        elif ch == "#" and not in_single and not in_double:
            return line[:idx]
    return line


def check_parties():
    path = os.path.join(MS_DIR, "module_parties.py")
    forbidden = [
        "icon_town_snow",
        "icon_town_steppe",
        "icon_town_desert",
        "icon_castle_snow",
        "icon_castle_d",
        "icon_village_snow",
        "icon_village_c",
        "icon_bridge_snow",
    ]
    for lineno, line in enumerate(read_lines(path), 1):
        code = strip_comment(line)
        for token in forbidden:
            if re.search(r"\b" + re.escape(token) + r"\b", code):
                errors.append(f"module_parties.py:{lineno} contains forbidden icon '{token}'")


def check_npcs():
    path = os.path.join(MS_DIR, "module_troops.py")
    target_npcs = {
        "tax_rebel",
        "fugitive",
        "spy",
        "spy_partner",
        "looter_leader",
        "dplmc_messenger",
        "dplmc_scout",
        "dplmc_recruiter",
    }
    forbidden_items = [
        "itm_sword_medieval_a",
        "itm_sword_medieval_b",
        "itm_sword_medieval_c",
        "itm_sword_viking_1",
        "itm_falchion",
        "itm_bolts",
        "itm_leather_jerkin",
        "itm_rawhide_coat",
        "itm_nomad_armor",
        "itm_nomad_boots",
        "itm_leather_cap",
    ]
    found = set()
    for lineno, line in enumerate(read_lines(path), 1):
        code = strip_comment(line)
        m = re.match(r"\s*[\[\(]\s*['\"]([a-zA-Z0-9_]+)['\"]", code)
        if not m:
            continue
        troop_id = m.group(1)
        if troop_id in target_npcs:
            found.add(troop_id)
            for item in forbidden_items:
                if re.search(r"\b" + re.escape(item) + r"\b", code):
                    errors.append(
                        f"module_troops.py:{lineno} (trp_{troop_id}) contains medieval item '{item}'"
                    )
            if troop_id in {"dplmc_messenger", "dplmc_scout", "dplmc_recruiter"}:
                if len(re.findall(r"\bitm_cavarly_cartridges\b", code)) > 1:
                    errors.append(
                        f"module_troops.py:{lineno} (trp_{troop_id}) contains duplicate 'itm_cavarly_cartridges'"
                    )
    missing = sorted(target_npcs - found)
    if missing:
        errors.append(f"module_troops.py missing target NPCs: {missing}")


def check_menus_and_dialogs_equipment():
    gm_path = os.path.join(MS_DIR, "module_game_menus.py")
    gm_forbidden = [
        "itm_sword_medieval_a",
        "itm_sword_medieval_b",
        "itm_sword_medieval_c",
        "itm_hunting_crossbow",
        "itm_bolts",
    ]
    gm_lines = read_lines(gm_path)
    for lineno in range(1790, min(1935, len(gm_lines)) + 1):
        code = strip_comment(gm_lines[lineno - 1])
        for item in gm_forbidden:
            if re.search(r"\b" + re.escape(item) + r"\b", code):
                errors.append(
                    f"module_game_menus.py:{lineno} contains medieval item '{item}'"
                )

    dlg_path = os.path.join(MS_DIR, "module_dialogs.py")
    dlg_forbidden = [
        "itm_heraldic_mail_with_tabard",
        "itm_sword_medieval_c",
        "itm_tab_shield_kite_cav_b",
        "itm_light_lance",
        "itm_red_gambeson",
        "itm_british_officer_uniform",
    ]
    dlg_lines = read_lines(dlg_path)
    for lineno in range(2895, min(2912, len(dlg_lines)) + 1):
        code = strip_comment(dlg_lines[lineno - 1])
        for item in dlg_forbidden:
            if re.search(r"\b" + re.escape(item) + r"\b", code):
                errors.append(
                    f"module_dialogs.py:{lineno} contains medieval item '{item}'"
                )


def check_texts():
    dlg_path = os.path.join(MS_DIR, "module_dialogs.py")
    dlg_forbidden = [
        "in Calradia",
        "Calradia is divided",
        "old Calradic emperors",
        "all across Calradia",
    ]
    for lineno, line in enumerate(read_lines(dlg_path), 1):
        code = strip_comment(line)
        for phrase in dlg_forbidden:
            if phrase in code:
                errors.append(f"module_dialogs.py:{lineno} contains '{phrase}'")

    str_path = os.path.join(MS_DIR, "module_strings.py")
    for lineno, line in enumerate(read_lines(str_path), 1):
        code = strip_comment(line)
        if "powerful figures in Calradia" in code:
            errors.append(
                f"module_strings.py:{lineno} contains 'powerful figures in Calradia'"
            )
        visible = re.sub(r"^\s*\(\s*['\"][^'\"]*['\"]\s*,", "", code)
        if "Calradic" in visible:
            errors.append(
                f"module_strings.py:{lineno} visible text contains 'Calradic'"
            )


def count_id_entries(text, prefix):
    return sum(
        1 for line in text.splitlines() if re.match(r"^\s*" + re.escape(prefix) + r"\w+\s*=", line)
    )


def get_conv_count(text):
    lines = text.splitlines()
    if len(lines) < 2:
        return -1
    return int(lines[1].strip())


def git_show(rel_path):
    repo_root = subprocess.check_output(
        ["git", "rev-parse", "--show-toplevel"], cwd=MOD_DIR, text=True
    ).strip()
    abs_target = os.path.abspath(os.path.join(MOD_DIR, rel_path))
    git_rel = os.path.relpath(abs_target, repo_root).replace(os.sep, "/")
    return subprocess.check_output(
        ["git", "show", f"HEAD:{git_rel}"], cwd=repo_root, text=True, errors="replace"
    )


def check_counts():
    expected = [
        ("Module_system/ID_troops.py", "trp_", 1226),
        ("Module_system/ID_items.py", "itm_", 1144),
        ("Module_system/ID_parties.py", "p_", 240),
    ]
    for rel_path, prefix, exp in expected:
        full_path = os.path.join(MOD_DIR, rel_path)
        with open(full_path, "r", encoding="utf-8", errors="replace") as f:
            cnt = count_id_entries(f.read(), prefix)
        if cnt != exp:
            errors.append(f"{rel_path} entry count is {cnt}, expected {exp}")

    # ID_strings.py vs git HEAD
    str_rel = "Module_system/ID_strings.py"
    with open(os.path.join(MOD_DIR, str_rel), "r", encoding="utf-8", errors="replace") as f:
        cur_str = count_id_entries(f.read(), "str_")
    head_str = count_id_entries(git_show(str_rel), "str_")
    if cur_str != head_str:
        errors.append(f"{str_rel} count {cur_str} != HEAD count {head_str}")

    # conversation.txt vs git HEAD
    conv_rel = "conversation.txt"
    with open(os.path.join(MOD_DIR, conv_rel), "r", encoding="utf-8", errors="replace") as f:
        cur_conv = get_conv_count(f.read())
    head_conv = get_conv_count(git_show(conv_rel))
    if cur_conv != head_conv:
        errors.append(f"{conv_rel} entry count {cur_conv} != HEAD count {head_conv}")


def main():
    check_parties()
    check_npcs()
    check_menus_and_dialogs_equipment()
    check_texts()
    check_counts()

    if errors:
        for err in errors:
            print(f"[FAIL] {err}", file=sys.stderr)
        sys.exit(1)

    print("VERIFY_P2A_PASS")


if __name__ == "__main__":
    main()
