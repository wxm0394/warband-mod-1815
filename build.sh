#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

usage() {
  cat <<'EOF'
Usage: ./build.sh [MODE]

Supported build modes:
  (default / --mode=auto)            Auto-detect: full-build if Resource/ exists, else source-only
  --mode=full-build  | --full-build  Compile + strict validate + strict asset audit
  --mode=source-only | --source-only Compile + validate --skip-large-assets (skip audit)
  --mode=quick       | --quick       Syntax check + compile + validate --skip-large-assets (skip audit)
  -h | --help                        Show this help message
EOF
}

BUILD_MODE="auto"
for arg in "$@"; do
  case "$arg" in
    --mode=auto|--auto)
      BUILD_MODE="auto"
      ;;
    --mode=source-only|--source-only)
      BUILD_MODE="source-only"
      ;;
    --mode=full-build|--full-build)
      BUILD_MODE="full-build"
      ;;
    --mode=quick|--quick)
      BUILD_MODE="quick"
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "ERROR: Unknown argument: $arg" >&2
      usage >&2
      exit 2
      ;;
  esac
done

EFFECTIVE_MODE="$BUILD_MODE"
if [ "$BUILD_MODE" = "auto" ]; then
  if [ -d "$ROOT_DIR/Resource" ]; then
    EFFECTIVE_MODE="full-build"
  else
    EFFECTIVE_MODE="source-only"
  fi
fi

export WARBAND_1815_BUILD_MODE="$BUILD_MODE"

echo "=== [1/3] Syntax Check (Module_system, tools, tests) ==="
python3 -m compileall -q "$ROOT_DIR/Module_system" "$ROOT_DIR/tools" "$ROOT_DIR/tests"

echo "=== [2/3] Compiling Module System (single-process fast builder + 4-layer validator) ==="
python3 -B "$ROOT_DIR/Module_system/process_all.py"

if [ "$EFFECTIVE_MODE" = "source-only" ] || [ "$EFFECTIVE_MODE" = "quick" ]; then
  echo "=== [3/3] Running Deterministic Quality Gates (--skip-large-assets) ==="
  python3 "$ROOT_DIR/tools/pipeline.py" validate --skip-large-assets
else
  echo "=== [3/3] Running Deterministic Quality Gates + Full Local Asset Audit ==="
  python3 "$ROOT_DIR/tools/pipeline.py" validate
  python3 "$ROOT_DIR/tools/pipeline.py" audit --strict
fi

echo "=== Build & Validation Complete ==="
