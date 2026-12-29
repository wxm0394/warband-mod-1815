#!/usr/bin/env bash
set -euo pipefail

# Configure local Git settings recommended for Europe 1815 (Plan B artifact workflow).
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

git config merge.ours.driver true

echo "Configured Git for this repository:"
echo "  merge.ours.driver = $(git config --get merge.ours.driver)"
echo ""
echo "Effect: merge conflicts on the 32 generated root *.txt files in .gitattributes"
echo "keep the current branch copy, after which you should run ./build.sh (or"
echo "python3 tools/pipeline.py build) to regenerate deterministic outputs from Module_system/."
