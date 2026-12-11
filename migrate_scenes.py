#!/usr/bin/env python3
"""
Migration script: Update 1815 scenes.txt with 1794 town scene metadata.
Replaces mesh, body, and terrain_code from 1794 while preserving
1815 scene structure, passages, chest troops, outer_terrain lines, and arena entries.
Dry-run mode first; set APPLY=True to write changes.
"""

import re
import sys

# ── Configuration ──────────────────────────────────────────────────────
APPLY = True  # set True to actually write the modified scenes.txt
TOWN_RANGE = range(1, 23)  # towns 1–22

# Roles to migrate (1815 has 7; 1794 has no arena equivalent → keep 1815 arenas)
MIGRATE_ROLES = {"center", "castle", "tavern", "store", "prison", "walls", "alley"}

# ── Helper: parse a 1794 scenes.txt scene line ────────────────────────
def parse_1794_scene_line(line):
    line = line.strip().rstrip("\r")
    if not line or not line.startswith("scn_town_"):
        return None
    parts = line.split()
    if len(parts) < 11:
        return None
    try:
        flags = int(parts[2])
        mesh = parts[3]
        body = parts[4]
        min_x, min_y, max_x, max_y = int(parts[5]), int(parts[6]), int(parts[7]), int(parts[8])
        water_level = int(parts[9])
        terrain_code = parts[10]
        return {
            "scene_name": parts[0],
            "display_name": parts[1],
            "flags": flags,
            "mesh": mesh,
            "body": body,
            "bounds": (min_x, min_y, max_x, max_y),
            "water_level": water_level,
            "terrain_code": terrain_code,
        }
    except (ValueError, IndexError):
        return None


# ── Helper: parse a 1815 scenes.txt scene header line ─────────────────
def parse_1815_scene_header(line):
    line = line.rstrip("\r\n")
    if not line or not line.startswith("scn_town_"):
        return None
    parts = line.split()
    if len(parts) < 11:
        return None
    try:
        flags = int(parts[2])
        mesh = parts[3] if parts[3] != "none" else None
        body = parts[4] if len(parts) > 4 and parts[4] != "none" else None
        min_x, min_y, max_x, max_y = float(parts[5]), float(parts[6]), float(parts[7]), float(parts[8])
        water_level = float(parts[9])
        terrain_code = parts[10]
        return {
            "scene_name": parts[0],
            "display_name": parts[1],
            "flags": flags,
            "mesh": mesh,
            "body": body,
            "bounds": (min_x, min_y, max_x, max_y),
            "water_level": water_level,
            "terrain_code": terrain_code,
        }
    except (ValueError, IndexError):
        return None


# ── Load 1794 source metadata ─────────────────────────────────────────
seventy_nine_metadata = {}
src_scene_path = "/agent_data/GOG Games/Mount Blade Warband/game/Modules/1794/scenes.txt"

with open(src_scene_path, "r", encoding="utf-8", errors="replace") as f:
    src_lines = f.readlines()

for line in src_lines:
    parsed = parse_1794_scene_line(line)
    if parsed is None:
        continue
    m = re.match(r"scn_town_(\d+)_(\w+)", parsed["scene_name"])
    if m is None:
        continue
    town_num = int(m.group(1))
    role = m.group(2)
    if town_num not in TOWN_RANGE:
        continue
    if role not in MIGRATE_ROLES:
        continue
    key = f"town_{town_num}_{role}"
    seventy_nine_metadata[key] = parsed

print(f"[1794] Parsed {len(seventy_nine_metadata)} town scene entries from source (towns {min(TOWN_RANGE)}-{max(TOWN_RANGE)}, roles {MIGRATE_ROLES})")

# ── Parse 1815 destination scenes.txt: identify record blocks ──────────
dest_scene_path = "scenes.txt"
with open(dest_scene_path, "r", encoding="utf-8", errors="replace") as f:
    dest_lines = f.readlines()

# Identify which lines are town/arena scene headers
town_header_indices = []
for i, line in enumerate(dest_lines):
    if re.match(r"scn_town_\d+_\w+", line.strip()):
        town_header_indices.append(i)

print(f"[1815] Found {len(town_header_indices)} town/arena header lines in scenes.txt")

# Build role -> {town_num: line_index} mapping for roles we'll migrate
dest_role_towns = {role: {} for role in MIGRATE_ROLES}
for idx in town_header_indices:
    line = dest_lines[idx].strip()
    m = re.match(r"scn_town_(\d+)_(\w+)", line)
    if m is None:
        continue
    town_num = int(m.group(1))
    role = m.group(2)
    if role in MIGRATE_ROLES and town_num in TOWN_RANGE:
        dest_role_towns[role][town_num] = idx

# ── Dry-run: show proposed changes ────────────────────────────────────
print("\n=== DRY-RUN: Proposed metadata changes ===")
proposed_changes = []

for role in MIGRATE_ROLES:
    role_records = dest_role_towns[role]
    for town_num in sorted(TOWN_RANGE):
        if town_num not in role_records:
            print(f"  [INFO]  1815 town_{town_num}_{role}: not found in destination")
            continue
        if f"town_{town_num}_{role}" not in seventy_nine_metadata:
            print(f"  [INFO]  town_{town_num}_{role}: no 1794 source data, skipping")
            continue

        line_idx = role_records[town_num]
        old_header = dest_lines[line_idx].strip()
        old_parsed = parse_1815_scene_header(old_header)
        if old_parsed is None:
            print(f"  [WARN]  Could not parse 1815 header for town_{town_num}_{role}")
            continue

        src_meta = seventy_nine_metadata[f"town_{town_num}_{role}"]

        new_mesh = src_meta.get("mesh")
        new_body = src_meta.get("body")
        new_terrain = src_meta.get("terrain_code")

        mesh_changed = old_parsed["mesh"] != new_mesh
        body_changed = old_parsed["body"] != new_body
        terrain_changed = old_parsed["terrain_code"] != new_terrain

        if not (mesh_changed or body_changed or terrain_changed):
            print(f"  [OK]    town_{town_num}_{role}: no changes needed "
                  f"(mesh={old_parsed['mesh']}, body={old_parsed['body']}, terrain={old_parsed['terrain_code']})")
            continue

        proposed_changes.append((town_num, role, "mesh", old_parsed["mesh"], new_mesh))
        proposed_changes.append((town_num, role, "body", old_parsed["body"], new_body))
        proposed_changes.append((town_num, role, "terrain_code", old_parsed["terrain_code"], new_terrain))

        print(f"  [CHG]   town_{town_num}_{role}:")
        print(f"           mesh:      {old_parsed['mesh']} -> {new_mesh}")
        print(f"           body:      {old_parsed['body']} -> {new_body}")
        print(f"           terrain:   {old_parsed['terrain_code']} -> {new_terrain}")

# ── Summary ────────────────────────────────────────────────────────────
print(f"\n=== Summary ===")
total_town_roles = sum(1 for i, _ in enumerate(proposed_changes) if i % 3 == 0)
print(f"Total towns/roles proposed for change: {total_town_roles}")
print(f"  - mesh changes: {sum(1 for i in range(len(proposed_changes)) if i % 3 == 0)}")
print(f"  - body changes: {sum(1 for i in range(len(proposed_changes)) if i % 3 == 1)}")
print(f"  - terrain_code changes: {sum(1 for i in range(len(proposed_changes)) if i % 3 == 2)}")
print(f"  - arena records: kept completely unchanged")

if not APPLY:
    print("\n[DRY-RUN ONLY] No files were modified. Set APPLY=True in the script to apply changes.")
    sys.exit(0)

# ── Apply changes ─────────────────────────────────────────────────────
# Strategy: rebuild the entire file record by record.
# For each town/arena record:
#   - If migrating: replace mesh/body/terrain_code in the header line,
#     keep all trailing lines exactly as-is
#   - If arena or other role: keep header and all trailing lines exactly as-is
#   - If non-town record: keep as-is

migrated_records = set()
for role in MIGRATE_ROLES:
    for town_num in TOWN_RANGE:
        if f"town_{town_num}_{role}" in seventy_nine_metadata:
            migrated_records.add((town_num, role))

print(f"\n[APPLY] Records to migrate: {sorted(migrated_records)}")

new_lines = []
i = 0
while i < len(dest_lines):
    line = dest_lines[i].rstrip("\r\n")

    # Check if this is a town/arena scene header
    town_match = re.match(r"(scn_town_\d+_\w+)\s+.+", line)
    if town_match:
        full_name = town_match.group(1)
        role_match = re.match(r"scn_town_(\d+)_(.+)", full_name)
        if role_match:
            town_num = int(role_match.group(1))
            role = role_match.group(2)

            if (town_num, role) in migrated_records:
                # Migrate this record: modify header, keep trailing lines as-is
                # Parse and modify the header parts
                old_parts = line.split()
                if len(old_parts) > 3:
                    old_parts[3] = seventy_nine_metadata[f"town_{town_num}_{role}"].get("mesh")
                if len(old_parts) > 4:
                    old_parts[4] = seventy_nine_metadata[f"town_{town_num}_{role}"].get("body")
                if len(old_parts) > 10:
                    old_parts[10] = seventy_nine_metadata[f"town_{town_num}_{role}"].get("terrain_code")

                new_header = " ".join(old_parts)
                new_lines.append(new_header)

                # Now copy all trailing lines until the next scn_town_ record or EOF
                i += 1
                while i < len(dest_lines):
                    next_line_stripped = dest_lines[i].strip()
                    if re.match(r"scn_town_\d+_\w+", next_line_stripped):
                        # Next record starts; stop copying trailing lines
                        break
                    # Copy the trailing line exactly as-is (preserves passages, chest, outer_terrain)
                    new_lines.append(dest_lines[i].rstrip("\r\n"))
                    i += 1
                continue  # i is already at the next record header (or EOF)

            else:
                # Arena record or other role we're not migrating — keep as-is
                new_lines.append(line)
                # Copy trailing lines until next scn_town_ or EOF
                i += 1
                while i < len(dest_lines):
                    next_line_stripped = dest_lines[i].strip()
                    if re.match(r"scn_town_\d+_\w+", next_line_stripped):
                        break
                    new_lines.append(dest_lines[i].rstrip("\r\n"))
                    i += 1
                continue
        else:
            # Not a town record — copy as-is
            new_lines.append(line)
            i += 1
            continue
    else:
        # Not a town record — copy as-is
        new_lines.append(line)
        i += 1
        continue

# Write the new file
output_path = "scenes.txt"
with open(output_path, "w", encoding="utf-8", newline="") as f:
    f.write("\n".join(new_lines) + "\n")
print(f"\n[APPLY] Written {len(new_lines)} lines to {output_path}")
print("[APPLY] Migration complete. Verify the result manually.")