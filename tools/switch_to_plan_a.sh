#!/usr/bin/env bash
set -euo pipefail

# Switch compiled Module_system root *.txt artifacts from Plan B (tracked) to Plan A (gitignored, CI-built).
# Dry-run by default; pass --apply to actually modify git index and .gitignore.

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

APPLY=0
for arg in "$@"; do
  case "$arg" in
    --apply)
      APPLY=1
      ;;
    -h|--help)
      cat <<'EOF'
Usage: bash tools/switch_to_plan_a.sh [--apply]

Default (dry-run): prints exact git rm --cached and .gitignore changes for the
32 Module_system-generated root *.txt files without modifying anything.
Pass --apply to execute. Never touches map.txt, game_variables.txt, or requirements.txt.
EOF
      exit 0
      ;;
    *)
      echo "ERROR: Unknown argument: $arg" >&2
      exit 2
      ;;
  esac
done

GENERATED_TXTS=(
  actions.txt
  conversation.txt
  dialog_states.txt
  factions.txt
  info_pages.txt
  item_kinds1.txt
  map_icons.txt
  menus.txt
  meshes.txt
  mission_templates.txt
  music.txt
  particle_systems.txt
  parties.txt
  party_templates.txt
  postfx.txt
  presentations.txt
  quests.txt
  quick_strings.txt
  scene_props.txt
  scenes.txt
  scripts.txt
  simple_triggers.txt
  skills.txt
  skins.txt
  sounds.txt
  strings.txt
  tableau_materials.txt
  tag_uses.txt
  triggers.txt
  troops.txt
  variable_uses.txt
  variables.txt
)

TRACKED_TARGETS=()
for f in "${GENERATED_TXTS[@]}"; do
  if git ls-files --error-unmatch "$f" >/dev/null 2>&1; then
    TRACKED_TARGETS+=("$f")
  fi
done

MARKER="# Plan A: ignore compiled Module_system root *.txt outputs"

if [ "$APPLY" -eq 0 ]; then
  echo "[DRY-RUN] No files will be modified. Re-run with --apply to execute."
  echo ""
  echo "1. Would untrack ${#TRACKED_TARGETS[@]} generated root .txt file(s) (keeping working tree files):"
  if [ "${#TRACKED_TARGETS[@]}" -gt 0 ]; then
    printf '   git rm --cached %s\n' "${TRACKED_TARGETS[*]}"
  else
    echo "   (none currently tracked)"
  fi
  echo ""
  echo "2. Would append to .gitignore (if not already present):"
  echo "   $MARKER"
  for f in "${GENERATED_TXTS[@]}"; do
    echo "   /$f"
  done
  echo ""
  echo "3. Manual follow-up after --apply:"
  echo "   - Remove tools/check_sync.py check from .github/workflows/ci.yml"
  echo "   - Commit changes and rely on .github/workflows/release.yml for compiled player builds"
  exit 0
fi

if [ "${#TRACKED_TARGETS[@]}" -gt 0 ]; then
  git rm --cached "${TRACKED_TARGETS[@]}"
else
  echo "INFO: No generated root .txt files are currently tracked."
fi

if ! grep -Fq "$MARKER" .gitignore 2>/dev/null; then
  {
    echo ""
    echo "$MARKER"
    for f in "${GENERATED_TXTS[@]}"; do
      echo "/$f"
    done
  } >> .gitignore
  echo "Appended 32 Plan A ignore rules to .gitignore."
else
  echo "INFO: Plan A rules already present in .gitignore."
fi

echo ""
echo "Plan A switch staged. Next steps:"
echo "  1. Remove check_sync.py gate from .github/workflows/ci.yml"
echo "  2. Run: python3 tools/pipeline.py build && python3 tools/pipeline.py validate --skip-large-assets"
echo "  3. Commit: git commit -m 'chore: switch compiled *.txt outputs to Plan A'"
