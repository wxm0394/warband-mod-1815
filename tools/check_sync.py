#!/usr/bin/env python3
"""Verify that Module_system/*.py compiles byte-for-byte into committed *.txt & ID_*.py.

Compiles inside a temporary directory so the repository working tree is never mutated.
Standard library only.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

GENERATED_ROOT_TXTS: tuple[str, ...] = (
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
    "tag_uses.txt",
    "triggers.txt",
    "troops.txt",
    "variable_uses.txt",
    "variables.txt",
)

READONLY_LINKS: tuple[str, ...] = (
    "Data",
    "languages",
    "module.ini",
    "requirements.txt",
)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def link_or_copy(src: Path, dst: Path) -> None:
    try:
        os.symlink(src, dst, target_is_directory=src.is_dir())
    except OSError:
        if src.is_dir():
            shutil.copytree(src, dst)
        else:
            shutil.copy2(src, dst)


def stage_temp_repo(tmp_root: Path) -> None:
    src_ms = REPO_ROOT / "Module_system"
    dst_ms = tmp_root / "Module_system"
    shutil.copytree(
        src_ms,
        dst_ms,
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo"),
    )
    for rel in READONLY_LINKS:
        src = REPO_ROOT / rel
        if src.exists():
            link_or_copy(src, tmp_root / rel)


def compare_outputs(tmp_root: Path, verbose: bool = False) -> tuple[list[dict], int]:
    """Compare all 32 generated .txt files and Module_system/ID_*.py byte-for-byte."""
    mismatches: list[dict] = []
    checked = 0

    for name in GENERATED_ROOT_TXTS:
        checked += 1
        repo_f = REPO_ROOT / name
        built_f = tmp_root / name
        if not built_f.is_file():
            mismatches.append({"file": name, "reason": "missing_in_build"})
            continue
        if not repo_f.is_file():
            mismatches.append({"file": name, "reason": "missing_in_repo"})
            continue
        rb = repo_f.read_bytes()
        bb = built_f.read_bytes()
        if rb != bb:
            mismatches.append({
                "file": name,
                "reason": "content_mismatch",
                "repo_sha256": sha256_bytes(rb)[:12],
                "built_sha256": sha256_bytes(bb)[:12],
                "repo_bytes": len(rb),
                "built_bytes": len(bb),
            })
        elif verbose:
            print(f"[OK] {name} ({len(rb)} bytes)")

    repo_ids = {p.name: p for p in sorted((REPO_ROOT / "Module_system").glob("ID_*.py"))}
    built_ids = {p.name: p for p in sorted((tmp_root / "Module_system").glob("ID_*.py"))}
    all_id_names = sorted(set(repo_ids) | set(built_ids))

    for name in all_id_names:
        rel = f"Module_system/{name}"
        checked += 1
        repo_f = repo_ids.get(name)
        built_f = built_ids.get(name)
        if built_f is None:
            mismatches.append({"file": rel, "reason": "extra_in_repo"})
            continue
        if repo_f is None:
            mismatches.append({"file": rel, "reason": "missing_in_repo"})
            continue
        rb = repo_f.read_bytes()
        bb = built_f.read_bytes()
        if rb != bb:
            mismatches.append({
                "file": rel,
                "reason": "content_mismatch",
                "repo_sha256": sha256_bytes(rb)[:12],
                "built_sha256": sha256_bytes(bb)[:12],
                "repo_bytes": len(rb),
                "built_bytes": len(bb),
            })
        elif verbose:
            print(f"[OK] {rel} ({len(rb)} bytes)")

    return mismatches, checked


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Verify Module_system/*.py outputs match committed *.txt and ID_*.py without dirtying workspace."
    )
    parser.add_argument("--report", default=None, help="Optional JSON report path")
    parser.add_argument("--verbose", action="store_true", help="Print every checked file")
    args = parser.parse_args()

    with tempfile.TemporaryDirectory(prefix="warband1815_sync_") as tmpdir:
        tmp_root = Path(tmpdir)
        stage_temp_repo(tmp_root)

        proc = subprocess.run(
            [sys.executable, "-B", str(tmp_root / "Module_system" / "process_all.py")],
            cwd=str(tmp_root),
            capture_output=True,
            text=True,
        )
        if proc.returncode != 0:
            print("ERROR: Module_system build failed inside temp directory:", file=sys.stderr)
            if proc.stdout:
                print(proc.stdout, file=sys.stderr)
            if proc.stderr:
                print(proc.stderr, file=sys.stderr)
            return 1

        mismatches, checked = compare_outputs(tmp_root, verbose=args.verbose)

    passed = len(mismatches) == 0
    if args.report:
        rp = Path(args.report)
        rp.parent.mkdir(parents=True, exist_ok=True)
        rp.write_text(
            json.dumps(
                {
                    "passed": passed,
                    "checked_files": checked,
                    "mismatch_count": len(mismatches),
                    "mismatches": mismatches,
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )

    if not passed:
        print(
            f"[FAIL] {len(mismatches)}/{checked} generated file(s) out of sync with Module_system/:",
            file=sys.stderr,
        )
        for m in mismatches:
            detail = m["reason"]
            if m["reason"] == "content_mismatch":
                detail = (
                    f"repo={m['repo_sha256']} ({m['repo_bytes']}B) "
                    f"!= built={m['built_sha256']} ({m['built_bytes']}B)"
                )
            print(f"  - {m['file']}: {detail}", file=sys.stderr)
        print("Fix: run ./build.sh (or python3 tools/pipeline.py build) and commit regenerated outputs.", file=sys.stderr)
        return 1

    print(f"[PASS] All {checked} generated files (32 root *.txt + ID_*.py) are byte-for-byte in sync.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
