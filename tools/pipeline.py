#!/usr/bin/env python3
"""
Warband Mod Engineering Pipeline (wxm0394/warband-mod-1815)

Unified CLI entry point:
  python3 tools/pipeline.py build    [--check-id-drift] [--report PATH]
  python3 tools/pipeline.py validate [--skip-large-assets] [--report PATH]
  python3 tools/pipeline.py audit    [--strict] [--skip-large-assets] [--audit-out PATH] [--report PATH]
  python3 tools/pipeline.py package  [--output PATH] [--include-local-assets]
"""
import argparse
import csv
import datetime
import hashlib
import json
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
MS_DIR = REPO_ROOT / "Module_system"

KNOWN_CRASHING_TERRAIN_CODE = "0x0000000030044e900003dd02000077b20000400100005697"
LOCAL_ONLY_PHASE_BRF_PREFIXES = ("phase1_", "phase2a_", "phase2b_", "phase3_", "phase4_", "phase5_")

CORE_HASH_FILES = [
    "module.ini",
    "map.txt",
    "parties.txt",
    "scenes.txt",
    "scene_props.txt",
    "item_kinds1.txt",
    "troops.txt",
    "map_icons.txt",
    "music.txt",
    "scripts.txt",
]


def git_revision() -> str:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"], cwd=str(REPO_ROOT), text=True
        ).strip()
    except Exception:
        return "unknown"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def collect_core_hashes() -> dict[str, str]:
    out: dict[str, str] = {}
    for rel in CORE_HASH_FILES:
        p = REPO_ROOT / rel
        if p.exists():
            out[rel] = sha256_file(p)
    return out


# ============================================================
# Gate 1: Map + module.ini + parties.txt consistency
# ============================================================
def check_map_and_parties() -> dict:
    errors: list[str] = []
    ini_path = REPO_ROOT / "module.ini"
    map_path = REPO_ROOT / "map.txt"
    parties_path = REPO_ROOT / "parties.txt"

    ini_text = ini_path.read_text(encoding="utf-8", errors="replace")
    bounds: dict[str, float] = {}
    for k in ("map_min_x", "map_max_x", "map_min_y", "map_max_y"):
        m = re.search(rf"^\s*{k}\s*=\s*([-0-9.]+)", ini_text, re.M)
        if not m:
            errors.append(f"module.ini missing {k}")
        else:
            bounds[k] = float(m.group(1))

    if not map_path.exists():
        errors.append("map.txt missing")
        return {"name": "map_and_parties", "passed": False, "errors": errors}

    map_lines = map_path.read_text(encoding="utf-8", errors="replace").splitlines()
    n_verts = int(map_lines[0].strip())
    xs: list[float] = []
    ys: list[float] = []
    zs: list[float] = []
    for l in map_lines[1 : 1 + n_verts]:
        x, y, z = map(float, l.split())
        xs.append(x)
        ys.append(y)
        zs.append(z)
    n_faces = int(map_lines[1 + n_verts].strip())
    actual_faces = len([l for l in map_lines[2 + n_verts :] if l.strip()])
    if actual_faces != n_faces:
        errors.append(f"map.txt face count mismatch: declared={n_faces}, actual={actual_faces}")

    map_bbox = {
        "min_x": round(min(xs), 2),
        "max_x": round(max(xs), 2),
        "min_y": round(min(ys), 2),
        "max_y": round(max(ys), 2),
        "min_z": round(min(zs), 2),
        "max_z": round(max(zs), 2),
    }

    if len(bounds) == 4:
        if bounds["map_min_x"] < map_bbox["min_x"] or bounds["map_max_x"] > map_bbox["max_x"]:
            errors.append(f"module.ini X bounds {bounds} exceed map.txt mesh X [{map_bbox['min_x']}, {map_bbox['max_x']}]")
        if bounds["map_min_y"] < map_bbox["min_y"] or bounds["map_max_y"] > map_bbox["max_y"]:
            errors.append(f"module.ini Y bounds {bounds} exceed map.txt mesh Y [{map_bbox['min_y']}, {map_bbox['max_y']}]")

    party_lines = parties_path.read_text(encoding="utf-8", errors="replace").splitlines()
    oob_parties: list[str] = []
    party_count = 0
    for l in party_lines[2:]:
        s = l.strip()
        if s.startswith("1 "):
            toks = s.split()
            pid = toks[2]
            floats = [float(t) for t in toks if re.fullmatch(r"-?\d+\.\d+", t)]
            if len(floats) >= 2:
                party_count += 1
                px, py = floats[0], floats[1]
                if len(bounds) == 4 and not (
                    bounds["map_min_x"] <= px <= bounds["map_max_x"]
                    and bounds["map_min_y"] <= py <= bounds["map_max_y"]
                ):
                    oob_parties.append(f"{pid} ({px}, {py})")

    if oob_parties:
        errors.append(f"{len(oob_parties)} parties outside module.ini bounds: {', '.join(oob_parties[:5])}")

    return {
        "name": "map_and_parties",
        "passed": len(errors) == 0,
        "metrics": {
            "verts": n_verts,
            "faces": n_faces,
            "map_bbox": map_bbox,
            "ini_bounds": bounds,
            "parties_checked": party_count,
            "parties_oob": len(oob_parties),
        },
        "errors": errors,
    }


# ============================================================
# Gate 2: Scenes & terrain code integrity
# ============================================================
def check_scenes() -> dict:
    errors: list[str] = []
    text = (REPO_ROOT / "scenes.txt").read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines()
    declared = int(lines[1].strip())
    parsed = 0
    bad_headers: list[str] = []
    crashing_scenes: list[str] = []

    i = 2
    while i < len(lines):
        if lines[i].startswith("scn_"):
            toks = lines[i].split()
            parsed += 1
            if len(toks) < 11:
                bad_headers.append(toks[0])
            elif toks[10] == KNOWN_CRASHING_TERRAIN_CODE:
                crashing_scenes.append(toks[0])
            i += 4
        else:
            i += 1

    if declared != parsed:
        errors.append(f"scenes.txt count mismatch: declared={declared}, parsed={parsed}")
    if bad_headers:
        errors.append(f"scenes.txt malformed headers: {', '.join(bad_headers[:5])}")
    if crashing_scenes:
        errors.append(
            f"{len(crashing_scenes)} scenes still use crashing terrain code {KNOWN_CRASHING_TERRAIN_CODE}: "
            f"{', '.join(crashing_scenes[:5])}"
        )

    return {
        "name": "scenes_and_terrain",
        "passed": len(errors) == 0,
        "metrics": {
            "declared": declared,
            "parsed": parsed,
            "crashing_terrain_hits": len(crashing_scenes),
        },
        "errors": errors,
    }


# ============================================================
# Gate 3: Core compiled game data (items, troops, scene_props, music, map_icons)
# ============================================================
def check_game_data() -> dict:
    errors: list[str] = []

    # item_kinds1.txt
    it_lines = (REPO_ROOT / "item_kinds1.txt").read_text(encoding="utf-8", errors="replace").splitlines()
    it_decl = int(it_lines[1].strip())
    it_actual = sum(1 for l in it_lines[2:] if l.startswith(" itm_"))
    if it_decl != it_actual:
        errors.append(f"item_kinds1.txt mismatch: declared={it_decl}, actual={it_actual}")

    # troops.txt + OOB item ID check
    tr_lines = (REPO_ROOT / "troops.txt").read_text(encoding="utf-8", errors="replace").splitlines()
    tr_decl = int(tr_lines[1].strip())
    tr_actual = 0
    oob_items: list[str] = []
    i = 2
    while i < len(tr_lines):
        if tr_lines[i].startswith("trp_"):
            tid = tr_lines[i].split()[0]
            tr_actual += 1
            inv = [int(x) for x in tr_lines[i + 1].split()]
            for k in range(0, len(inv), 2):
                item_id = inv[k]
                if item_id != -1 and not (0 <= item_id < it_actual):
                    oob_items.append(f"{tid}:{item_id}")
            i += 6
        else:
            i += 1
    if tr_decl != tr_actual:
        errors.append(f"troops.txt mismatch: declared={tr_decl}, actual={tr_actual}")
    if oob_items:
        errors.append(f"{len(oob_items)} OOB troop equipped item IDs: {', '.join(oob_items[:5])}")

    # scene_props.txt + duplicate name check
    sp_lines = (REPO_ROOT / "scene_props.txt").read_text(encoding="utf-8", errors="replace").splitlines()
    sp_decl = int(sp_lines[1].strip())
    sp_names = [l.split()[0] for l in sp_lines[2:] if l.startswith("spr_")]
    sp_actual = len(sp_names)
    sp_dups = len(sp_names) - len(set(sp_names))
    if sp_decl != sp_actual:
        errors.append(f"scene_props.txt mismatch: declared={sp_decl}, actual={sp_actual}")
    if sp_dups > 0:
        errors.append(f"scene_props.txt has {sp_dups} duplicate prop names")

    # music.txt
    mu_lines = (REPO_ROOT / "music.txt").read_text(encoding="utf-8", errors="replace").splitlines()
    mu_decl = int(mu_lines[0].strip())
    mu_actual = sum(1 for l in mu_lines[1:] if l.strip())
    if mu_decl != mu_actual:
        errors.append(f"music.txt mismatch: declared={mu_decl}, actual={mu_actual}")

    # map_icons.txt
    mi_lines = [l.strip() for l in (REPO_ROOT / "map_icons.txt").read_text(encoding="utf-8", errors="replace").splitlines() if l.strip()]
    mi_decl = int(mi_lines[1])

    return {
        "name": "game_data",
        "passed": len(errors) == 0,
        "metrics": {
            "items": it_actual,
            "troops": tr_actual,
            "troop_oob_items": len(oob_items),
            "scene_props": sp_actual,
            "scene_prop_dups": sp_dups,
            "music_tracks": mu_actual,
            "map_icons_declared": mi_decl,
        },
        "errors": errors,
    }


# ============================================================
# Gate 4: Localization (CNS) & font glyph coverage
# ============================================================
def check_localization() -> dict:
    errors: list[str] = []
    cns_dir = REPO_ROOT / "languages" / "cns"
    if not cns_dir.exists():
        return {"name": "localization_cns", "passed": True, "metrics": {"files": 0}, "errors": []}

    font_xml = REPO_ROOT / "Data" / "font_data.xml"
    font_chars: set[str] | None = None
    if font_xml.exists():
        # Warband BMFont XML comments can contain "--", which fails strict XML parsers.
        xml_text = font_xml.read_text(encoding="utf-8", errors="replace")
        font_chars = {chr(int(c)) for c in re.findall(r'<character\b[^>]*\bcode="(\d+)"', xml_text)}

    csv_files = sorted(cns_dir.glob("*.csv"))
    total_entries = 0
    dup_keys: list[str] = []
    missing_glyphs: set[str] = set()

    for f in csv_files:
        seen: set[str] = set()
        for lineno, raw in enumerate(f.read_text(encoding="utf-8-sig", errors="replace").splitlines(), 1):
            if not raw.strip() or "|" not in raw:
                continue
            key, val = raw.split("|", 1)
            total_entries += 1
            if key in seen:
                dup_keys.append(f"{f.name}:{lineno}:{key}")
            seen.add(key)
            if font_chars is not None:
                for ch in val:
                    if ord(ch) >= 32 and ch not in font_chars:
                        missing_glyphs.add(ch)

    # Cross-check real player-visible items in item_kinds1.txt against item_kinds.csv
    missing_item_keys: list[str] = []
    item_csv = cns_dir / "item_kinds.csv"
    item_txt = REPO_ROOT / "item_kinds1.txt"
    if item_csv.exists() and item_txt.exists():
        cns_item_keys = {
            line.split("|", 1)[0]
            for line in item_csv.read_text(encoding="utf-8-sig", errors="replace").splitlines()
            if "|" in line
        }
        for line in item_txt.read_text(encoding="utf-8", errors="replace").splitlines():
            if line.startswith(" itm_"):
                parts = line.split()
                if len(parts) >= 2:
                    key, disp = parts[0], parts[1]
                    if key in ("itm_no_item", "itm_items_end") or disp.startswith("{!}") or "INVALID" in disp:
                        continue
                    if key not in cns_item_keys:
                        missing_item_keys.append(key)
                    if f"{key}_pl" not in cns_item_keys:
                        missing_item_keys.append(f"{key}_pl")

    if dup_keys:
        errors.append(f"{len(dup_keys)} duplicate CNS keys: {', '.join(dup_keys[:5])}")
    if missing_glyphs:
        sample = "".join(sorted(missing_glyphs)[:12])
        errors.append(f"{len(missing_glyphs)} characters missing from Data/font_data.xml: {sample!r}")
    if missing_item_keys:
        errors.append(
            f"{len(missing_item_keys)} real-item CNS keys missing in item_kinds.csv: "
            f"{', '.join(missing_item_keys[:6])}"
        )

    return {
        "name": "localization_cns",
        "passed": len(errors) == 0,
        "metrics": {
            "csv_files": len(csv_files),
            "entries": total_entries,
            "duplicate_keys": len(dup_keys),
            "missing_font_glyphs": len(missing_glyphs),
            "missing_real_item_keys": len(missing_item_keys),
        },
        "errors": errors,
    }


# ============================================================
# Gate 5: module.ini resource declarations (repo-tracked vs local-only)
# ============================================================
def check_module_ini(skip_large_assets: bool = False) -> dict:
    errors: list[str] = []
    ini_text = (REPO_ROOT / "module.ini").read_text(encoding="utf-8", errors="replace")
    mod_res: list[str] = []
    for raw_line in ini_text.splitlines():
        line = raw_line.split("##", 1)[0].split("#", 1)[0].strip()
        m = re.match(r"^load_mod_resource\s*=\s*(\S+)$", line)
        if m:
            mod_res.append(m.group(1))

    res_dir = REPO_ROOT / "Resource"
    local_only_declared = [r for r in mod_res if r.startswith(LOCAL_ONLY_PHASE_BRF_PREFIXES)]
    repo_expected = [r for r in mod_res if not r.startswith(LOCAL_ONLY_PHASE_BRF_PREFIXES)]

    missing_repo_brfs: list[str] = []
    missing_phase_brfs: list[str] = []

    if skip_large_assets:
        print("INFO: Skipping large/phase asset existence checks (--skip-large-assets)")
        if res_dir.exists():
            existing_lower = {p.stem.lower() for p in res_dir.glob("*.brf")}
            for r in repo_expected:
                if r.lower() not in existing_lower:
                    missing_repo_brfs.append(r)
        if missing_repo_brfs:
            errors.append(f"Missing non-local BRFs in Resource/: {', '.join(missing_repo_brfs[:10])}")
    else:
        existing_lower = {p.stem.lower() for p in res_dir.glob("*.brf")} if res_dir.exists() else set()
        for r in repo_expected:
            if r.lower() not in existing_lower:
                missing_repo_brfs.append(r)
        for r in local_only_declared:
            if r.lower() not in existing_lower:
                missing_phase_brfs.append(r)
        missing_all = missing_repo_brfs + missing_phase_brfs
        if missing_all:
            errors.append(
                f"Missing {len(missing_all)} BRFs in Resource/: {', '.join(missing_all[:10])}. "
                "Run: python3 tools/fetch_assets.py"
            )

    return {
        "name": "module_ini",
        "passed": len(errors) == 0,
        "metrics": {
            "load_mod_resource_total": len(mod_res),
            "local_only_phase_brfs": len(local_only_declared),
            "resource_dir_present": res_dir.exists(),
            "skip_large_assets": skip_large_assets,
            "missing_repo_brfs": len(missing_repo_brfs),
            "missing_phase_brfs": len(missing_phase_brfs),
        },
        "errors": errors,
    }


# ============================================================
# Gate 6: music.txt .ogg file existence
# ============================================================
def _load_lockfile_music_names() -> set[str]:
    lock_path = REPO_ROOT / "assets.lock.json"
    if not lock_path.exists():
        return set()
    try:
        data = json.loads(lock_path.read_text(encoding="utf-8", errors="replace"))
    except Exception:
        return set()
    names: set[str] = set()
    for archive in data.get("archives", []):
        for entry in archive.get("files", []):
            rel = entry.get("path", "")
            if rel.startswith("Music/"):
                names.add(Path(rel).name.lower())
    return names


def check_music_ogg(skip_large_assets: bool = False) -> dict:
    errors: list[str] = []
    music_txt = REPO_ROOT / "music.txt"
    if not music_txt.exists():
        return {
            "name": "music_ogg",
            "passed": False,
            "metrics": {"referenced_oggs": 0, "skip_large_assets": skip_large_assets},
            "errors": ["music.txt missing"],
        }

    lines = music_txt.read_text(encoding="utf-8", errors="replace").splitlines()
    referenced_oggs: list[str] = []
    seen_lower: set[str] = set()
    for raw_line in lines[1:]:
        for tok in raw_line.split():
            if tok.lower().endswith(".ogg"):
                if tok.lower() != "cant_find_this.ogg" and tok.lower() not in seen_lower:
                    seen_lower.add(tok.lower())
                    referenced_oggs.append(tok)
                break

    music_dir = REPO_ROOT / "Music"
    missing_oggs: list[str] = []
    skipped_lock_oggs: list[str] = []

    if not music_dir.exists():
        if skip_large_assets:
            print("INFO: Music/ directory not present; skipping music .ogg existence checks (--skip-large-assets)")
        else:
            errors.append(
                f"Music/ directory missing ({len(referenced_oggs)} referenced .ogg files). "
                "Run: python3 tools/fetch_assets.py"
            )
    else:
        missing_all = [fn for fn in referenced_oggs if not (music_dir / fn).is_file()]
        if skip_large_assets:
            lock_music = _load_lockfile_music_names()
            skipped_lock_oggs = [fn for fn in missing_all if fn.lower() in lock_music]
            missing_oggs = [fn for fn in missing_all if fn.lower() not in lock_music]
            if skipped_lock_oggs:
                print(
                    f"INFO: Skipping {len(skipped_lock_oggs)} lockfile-managed music .ogg checks "
                    "(--skip-large-assets)"
                )
            if missing_oggs:
                errors.append(
                    f"Missing {len(missing_oggs)} non-lockfile music .ogg files in Music/: "
                    f"{', '.join(missing_oggs[:10])}"
                )
        else:
            missing_oggs = missing_all
            if missing_oggs:
                errors.append(
                    f"Missing {len(missing_oggs)} music .ogg files in Music/: "
                    f"{', '.join(missing_oggs[:10])}. Run: python3 tools/fetch_assets.py"
                )

    return {
        "name": "music_ogg",
        "passed": len(errors) == 0,
        "metrics": {
            "referenced_oggs": len(referenced_oggs),
            "music_dir_present": music_dir.exists(),
            "skip_large_assets": skip_large_assets,
            "skipped_lockfile_oggs": len(skipped_lock_oggs),
            "missing_oggs": len(missing_oggs),
        },
        "errors": errors,
    }


def write_report(path: str | None, payload: dict) -> None:
    if not path:
        return
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Report written to {p}")


def cmd_build(args: argparse.Namespace) -> int:
    cmd = [sys.executable, str(MS_DIR / "build_module.py")]
    if args.check_id_drift:
        cmd.append("--check-id-drift")
    res = subprocess.run(cmd, cwd=str(REPO_ROOT))
    payload = {
        "command": "build",
        "git_rev": git_revision(),
        "timestamp_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "passed": res.returncode == 0,
        "sha256": collect_core_hashes(),
    }
    write_report(args.report, payload)
    return res.returncode


def cmd_validate(args: argparse.Namespace) -> int:
    skip_large_assets = getattr(args, "skip_large_assets", False)
    gates = [
        check_map_and_parties(),
        check_scenes(),
        check_game_data(),
        check_localization(),
        check_module_ini(skip_large_assets=skip_large_assets),
        check_music_ogg(skip_large_assets=skip_large_assets),
    ]
    all_passed = all(g["passed"] for g in gates)
    for g in gates:
        status = "PASS" if g["passed"] else "FAIL"
        print(f"[{status}] {g['name']}: {json.dumps(g.get('metrics', {}), ensure_ascii=False)}")
        for err in g.get("errors", []):
            print(f"       ERROR: {err}", file=sys.stderr)

    payload = {
        "command": "validate",
        "git_rev": git_revision(),
        "timestamp_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "passed": all_passed,
        "gates": gates,
        "sha256": collect_core_hashes(),
    }
    write_report(args.report, payload)
    return 0 if all_passed else 1


def cmd_audit(args: argparse.Namespace) -> int:
    rc = cmd_validate(args)
    audit_script = REPO_ROOT / "tools" / "audit_assets.py"
    if not audit_script.exists():
        print("WARN: tools/audit_assets.py not found; skipped deep asset audit.", file=sys.stderr)
        return rc
    if not (REPO_ROOT / "Resource").exists():
        print("INFO: Resource/ directory not present in this checkout; skipping local BRF/DDS audit.")
        return rc
    audit_out_arg = getattr(args, "audit_out", None)
    audit_out = Path(audit_out_arg) if audit_out_arg else (REPO_ROOT / ".mcp-trash" / "audit_assets.json")
    if not audit_out.is_absolute():
        audit_out = REPO_ROOT / audit_out
    audit_out.parent.mkdir(parents=True, exist_ok=True)
    print("\n--- Running tools/audit_assets.py ---")
    res = subprocess.run(
        [sys.executable, str(audit_script), "--out", str(audit_out)],
        cwd=str(REPO_ROOT),
    )
    if rc != 0:
        return rc
    if res.returncode != 0:
        return res.returncode
    return 0


def cmd_package(args: argparse.Namespace) -> int:
    skip_large_assets = getattr(args, "skip_large_assets", False)
    rc = cmd_validate(argparse.Namespace(report=None, skip_large_assets=skip_large_assets))
    if rc != 0:
        print("PACKAGE ABORTED: validation failed.", file=sys.stderr)
        return rc

    out_path = Path(args.output)
    if not out_path.is_absolute():
        out_path = REPO_ROOT / out_path
    out_path.parent.mkdir(parents=True, exist_ok=True)

    exclude_dirs = {
        ".git",
        ".github",
        ".assets-src",
        ".cache",
        ".mcp-trash",
        ".pytest_cache",
        "Module_system",
        "tools",
        "docs",
        "tests",
        "backups",
        "dist",
        "artifacts",
        "__pycache__",
    }
    manifest: dict[str, str] = {}
    with zipfile.ZipFile(out_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for root, dirs, files in os.walk(REPO_ROOT):
            rel_root = Path(root).relative_to(REPO_ROOT)
            dirs[:] = [
                d for d in sorted(dirs)
                if d not in exclude_dirs and not d.startswith("_backup_phase")
            ]
            for fn in sorted(files):
                if fn.endswith((".bak", ".pyc", ".backup", ".zip")) or fn in {".gitignore"}:
                    continue
                fp = Path(root) / fn
                rel = fp.relative_to(REPO_ROOT).as_posix()
                zf.write(fp, arcname=f"1815/{rel}")
                manifest[rel] = sha256_file(fp)

    manifest_path = out_path.with_suffix(".manifest.json")
    manifest_path.write_text(
        json.dumps(
            {
                "git_rev": git_revision(),
                "timestamp_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                "archive": out_path.name,
                "archive_sha256": sha256_file(out_path),
                "file_count": len(manifest),
                "files": manifest,
            },
            indent=2,
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )
    print(f"Packaged {len(manifest)} files -> {out_path} (manifest: {manifest_path.name})")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Warband 1815 Mod Engineering Pipeline")
    sub = parser.add_subparsers(dest="command", required=True)

    p_build = sub.add_parser("build", help="Compile Module System and verify outputs & IDs")
    p_build.add_argument("--check-id-drift", action="store_true")
    p_build.add_argument("--report", default=None)

    p_val = sub.add_parser("validate", help="Run cloud-safe deterministic quality gates")
    p_val.add_argument("--skip-large-assets", action="store_true", help="Skip existence checks for large/phase assets")
    p_val.add_argument("--report", default=None)

    p_aud = sub.add_parser("audit", help="Run validate + full local asset audit (audit_assets.py)")
    p_aud.add_argument("--strict", action="store_true", help="Fail on any validation or audit error (default; kept for compatibility)")
    p_aud.add_argument("--skip-large-assets", action="store_true", help="Skip existence checks for large/phase assets")
    p_aud.add_argument("--audit-out", default=None, help="Output JSON path for audit_assets.py (default: .mcp-trash/audit_assets.json)")
    p_aud.add_argument("--report", default=None)

    p_pkg = sub.add_parser("package", help="Validate and package runtime mod archive + SHA256 manifest")
    p_pkg.add_argument("--output", default="dist/warband-1815-runtime.zip")
    p_pkg.add_argument("--skip-large-assets", action="store_true", help="Skip existence checks for large/phase assets")

    args = parser.parse_args()
    handlers = {
        "build": cmd_build,
        "validate": cmd_validate,
        "audit": cmd_audit,
        "package": cmd_package,
    }
    return handlers[args.command](args)


if __name__ == "__main__":
    sys.exit(main())
