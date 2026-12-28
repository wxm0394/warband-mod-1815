#!/usr/bin/env bash
set -euo pipefail

# Supports explicit build modes:
#   ./build.sh                  (auto-detects full-build if Resource/ exists, else source-only)
#   ./build.sh --mode=source-only
#   ./build.sh --mode=full-build
BUILD_MODE="auto"
for arg in "$@"; do
  case "$arg" in
    --mode=source-only|--source-only)
      BUILD_MODE="source-only"
      ;;
    --mode=full-build|--full-build)
      BUILD_MODE="full-build"
      ;;
  esac
done

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export WARBAND_1815_BUILD_MODE="$BUILD_MODE"

echo "=== [1/3] Syntax Check (Module_system, tools, tests) ==="
python3 -m compileall -q "$ROOT_DIR/Module_system" "$ROOT_DIR/tools" "$ROOT_DIR/tests"

echo "=== [2/3] Compiling Module System (single-process fast builder + 4-layer validator) ==="
python3 -B "$ROOT_DIR/Module_system/process_all.py"

echo "=== [3/3] Running Deterministic Quality Gates ==="
python3 "$ROOT_DIR/tools/pipeline.py" validate

if [ "$BUILD_MODE" = "full-build" ] || { [ "$BUILD_MODE" = "auto" ] && [ -d "$ROOT_DIR/Resource" ]; }; then
  echo "=== [Bonus] Running Full Local Asset Audit ==="
  python3 "$ROOT_DIR/tools/pipeline.py" audit || true
fi

echo "=== Build & Validation Complete ==="
