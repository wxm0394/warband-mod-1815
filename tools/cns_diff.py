#!/usr/bin/env python3
"""P2-B Step 1: Precise CNS localization gap & legacy-term audit for Modules/1815."""

import argparse
import json
import os
import re
import subprocess
import sys

MOD_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MS_DIR = os.path.join(MOD_DIR, "Module_system")
CNS_DIR = os.path.join(MOD_DIR, "languages", "cns")

LEGACY_TERMS = [
    "卡拉迪亚",
    "卡拉德",
    "斯瓦迪亚",
    "维吉亚",
    "库吉特",
    "诺德",
    "罗多克",
    "萨兰德",
    "哈老斯",
    "哈林哥斯",
    "艾美拉",
    "诺德兰",
    "长船",
    "可汗",
    "苏丹",
    "封建",
    "弓箭手",
    "弩手",
    "十字弩",
]

PLACEHOLDER_ONLY_RE = re.compile(
    r"^[\s_\-\.\,\:\;\!\?\(\)\[\]\/]*(\{(?:s\d+|reg\d+|playername|!)\}[\s_\-\.\,\:\;\!\?\(\)\[\]\/]*)+$"
)


def decode_txt_text(raw):
    return raw.replace("_", " ").strip()


def is_ignored_text(raw_text):
    if raw_text is None:
        return True
    s = raw_text.strip()
    if not s or s == "_":
        return True
    if s.startswith("{!}"):
        return True
    decoded = decode_txt_text(s)
    if not decoded:
        return True
    low = decoded.lower()
    if low in {"no string!", "invalid item", "reserved", "dummy", "none", "(no_trans)", "na", "n/a"}:
        return True
    if low.startswith("reserved ") or low.startswith("dummy "):
        return True
    if PLACEHOLDER_ONLY_RE.match(decoded):
        return True
    return False


def audit_csv_file(path):
    with open(path, "rb") as f:
        raw_bytes = f.read()

    has_bom = raw_bytes.startswith(b"\xef\xbb\xbf")
    text = raw_bytes[3:].decode("utf-8", errors="replace") if has_bom else raw_bytes.decode("utf-8", errors="replace")

    has_crlf_double = "\r\n\r\n" in text
    lines = text.splitlines()
    total_lines = len(lines)
    blank_lines = sum(1 for ln in lines if not ln.strip())
    blank_ratio = round(blank_lines / total_lines, 4) if total_lines else 0.0
    has_double_crlf = has_crlf_double or (blank_ratio > 0.20)

    entries = {}
    duplicate_keys = []
    malformed_lines = []

    for lineno, ln in enumerate(lines, 1):
        if not ln.strip():
            continue
        if "|" not in ln:
            malformed_lines.append({"line": lineno, "raw": ln[:120]})
            continue
        key, val = ln.split("|", 1)
        key = key.strip()
        if not key:
            malformed_lines.append({"line": lineno, "raw": ln[:120]})
            continue
        if key in entries:
            duplicate_keys.append(key)
        entries[key] = val

    health = {
        "file": os.path.basename(path),
        "has_utf8_bom": has_bom,
        "total_lines": total_lines,
        "blank_lines": blank_lines,
        "blank_ratio": blank_ratio,
        "has_double_crlf": has_double_crlf,
        "valid_entries": len(entries),
        "duplicate_key_count": len(duplicate_keys),
        "duplicate_keys_sample": duplicate_keys[:20],
        "malformed_line_count": len(malformed_lines),
        "malformed_lines_sample": malformed_lines[:20],
    }
    return health, entries


def parse_quick_strings(path):
    res = {}
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        lines = [ln.strip() for ln in f if ln.strip()]
    for ln in lines[1:]:
        parts = ln.split(None, 1)
        if len(parts) == 2 and parts[0].startswith("qstr_"):
            res[parts[0]] = parts[1]
    return res


def parse_strings(path):
    res = {}
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        lines = [ln.strip() for ln in f if ln.strip()]
    for ln in lines[2:]:
        parts = ln.split(None, 1)
        if len(parts) == 2 and parts[0].startswith("str_"):
            res[parts[0]] = parts[1]
    return res


def parse_item_kinds(path):
    res = {}
    pat = re.compile(r"^\s*(itm_\S+)\s+(\S+)\s+(\S+)\s+\d+")
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        for ln in f:
            m = pat.match(ln)
            if m:
                key, name, name_pl = m.group(1), m.group(2), m.group(3)
                res[key] = name
                res[f"{key}_pl"] = name_pl
    return res


def parse_troops(path):
    res = {}
    order = {}
    pat = re.compile(r"^(trp_\S+)\s+(\S+)\s+(\S+)\s+")
    idx = 0
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        for ln in f:
            m = pat.match(ln)
            if m:
                key, name, name_pl = m.group(1), m.group(2), m.group(3)
                res[key] = name
                res[f"{key}_pl"] = name_pl
                order[key] = idx
                order[f"{key}_pl"] = idx
                idx += 1
    return res, order


def parse_id_troops(path):
    mapping = {}
    if not os.path.exists(path):
        return mapping
    pat = re.compile(r"^\s*(trp_\w+)\s*=\s*(\d+)")
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        for ln in f:
            m = pat.match(ln)
            if m:
                mapping[m.group(1)] = int(m.group(2))
    return mapping


def parse_conversation(path):
    res = {}
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        lines = [ln.strip() for ln in f if ln.strip()]
    for ln in lines[2:]:
        toks = ln.split()
        if len(toks) < 6 or not toks[0].startswith("dlga_"):
            continue
        key = toks[0]
        try:
            pos = 3
            num_conds = int(toks[pos])
            pos += 1
            for _ in range(num_conds):
                pos += 1  # opcode
                n_args = int(toks[pos])
                pos += 1 + n_args
            text = toks[pos]
            res[key] = text
        except (ValueError, IndexError):
            continue
    return res


def _skip_op_block(toks, pos):
    num_ops = int(toks[pos])
    pos += 1
    for _ in range(num_ops):
        pos += 1  # opcode
        n_args = int(toks[pos])
        pos += 1 + n_args
    return pos


def parse_menus(path):
    res = {}
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        toks = f.read().split()
    # Header: menusfile version 1 <num_menus>
    pos = 3
    num_menus = int(toks[pos])
    pos += 1
    for _ in range(num_menus):
        menu_id = toks[pos]
        pos += 2  # menu_id, flags
        menu_text = toks[pos]
        pos += 2  # menu_text, mesh_name
        res[menu_id] = menu_text
        pos = _skip_op_block(toks, pos)
        num_opts = int(toks[pos])
        pos += 1
        for _ in range(num_opts):
            opt_id = toks[pos]
            pos += 1
            pos = _skip_op_block(toks, pos)
            opt_text = toks[pos]
            pos += 1
            pos = _skip_op_block(toks, pos)
            pos += 1  # door_name
            if opt_id not in res or is_ignored_text(res[opt_id]):
                res[opt_id] = opt_text
    return res


def parse_info_pages(path):
    res = {}
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        lines = [ln.strip() for ln in f if ln.strip()]
    for ln in lines[2:]:
        parts = ln.split(None, 2)
        if len(parts) >= 3 and parts[0].startswith("ip_"):
            res[parts[0]] = parts[1]
            res[f"{parts[0]}_text"] = parts[2]
    return res


def parse_factions(path):
    res = {}
    pat = re.compile(r"(fac_\S+)\s+(\S+)\s+\d+\s+\d+")
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        for ln in f:
            m = pat.search(ln)
            if m:
                res[m.group(1)] = m.group(2)
    return res


def parse_parties(path):
    res = {}
    pat = re.compile(r"^\s*\d+\s+\d+\s+\d+\s+(p_\S+)\s+(\S+)\s+")
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        for ln in f:
            m = pat.match(ln)
            if m:
                res[m.group(1)] = m.group(2)
    return res


def parse_party_templates(path):
    res = {}
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        lines = [ln.strip() for ln in f if ln.strip()]
    for ln in lines[2:]:
        parts = ln.split()
        if len(parts) >= 2 and parts[0].startswith("pt_"):
            res[parts[0]] = parts[1]
    return res


def build_1815_custom_index():
    """Index symbols & quick-string literals originating in 1815 custom Module_system files."""
    custom_files = [
        ("napoleonic_battle.py", "napoleonic_battle.py"),
        ("napoleonic_economy.py", "napoleonic_economy.py"),
        ("nwe_gear_items.py", "nwe_gear_items.py"),
        ("formations_scripts_wb.py", "formations"),
        ("formAI_scripts_wb.py", "formations"),
        ("formations_constants.py", "formations"),
    ]
    qstr_texts = {}
    str_ids = {}
    item_ids = {}
    troop_ids = {}

    qstr_pat = re.compile(r"""['"]@([^'"]+)['"]""")
    str_pat = re.compile(r"""['"](str_[a-zA-Z0-9_]+)['"]""")
    itm_pat = re.compile(r"""['"](?:itm_)?([a-zA-Z0-9_]+)['"]""")
    trp_pat = re.compile(r"""['"](trp_[a-zA-Z0-9_]+)['"]""")

    for fname, tag in custom_files:
        fpath = os.path.join(MS_DIR, fname)
        if not os.path.exists(fpath):
            continue
        with open(fpath, "r", encoding="utf-8", errors="replace") as f:
            content = f.read()

        for m in qstr_pat.finditer(content):
            norm = m.group(1).strip()
            qstr_texts.setdefault(norm, tag)
            qstr_texts.setdefault(norm.replace(" ", "_"), tag)

        for m in str_pat.finditer(content):
            str_ids.setdefault(m.group(1), tag)

        for m in trp_pat.finditer(content):
            troop_ids.setdefault(m.group(1), tag)

        if fname == "nwe_gear_items.py":
            for m in re.finditer(r"""\[\s*["']([a-zA-Z0-9_]+)["']\s*,""", content):
                item_ids[f"itm_{m.group(1)}"] = tag
        else:
            for m in re.finditer(r"""['"](itm_[a-zA-Z0-9_]+)['"]""", content):
                item_ids.setdefault(m.group(1), tag)

    return {
        "qstr_texts": qstr_texts,
        "str_ids": str_ids,
        "item_ids": item_ids,
        "troop_ids": troop_ids,
    }


def classify_source(table, key, raw_text, custom_idx):
    base_key = key[:-3] if key.endswith("_pl") else key
    decoded = decode_txt_text(raw_text)
    low_key = base_key.lower()
    low_txt = decoded.lower()

    if table == "quick_strings":
        if raw_text in custom_idx["qstr_texts"]:
            return True, custom_idx["qstr_texts"][raw_text]
        if decoded in custom_idx["qstr_texts"]:
            return True, custom_idx["qstr_texts"][decoded]
        if any(tok in low_txt for tok in ("1815", "napoleon", "volley", "bayonet", "musket", "formation", "franc", "coalition", "regiment", "battalion", "cossack", "waterloo", "brussels", "artillery", "canister", "grape")):
            return True, "1815_custom_keyword"
        return False, "native_or_other"

    if table == "game_strings":
        if base_key in custom_idx["str_ids"]:
            return True, custom_idx["str_ids"][base_key]
        if any(tok in low_key for tok in ("1815", "napoleonic", "nwe_", "civ1815", "formation", "volley", "artillery", "coalition", "franc")):
            return True, "1815_custom_id"
        if any(tok in low_txt for tok in ("1815", "napoleon", "waterloo", "hundred days", "coalition", "volley", "musket", "francs")):
            return True, "1815_custom_keyword"
        return False, "native_or_other"

    if table == "item_kinds":
        if base_key in custom_idx["item_ids"]:
            return True, custom_idx["item_ids"][base_key]
        if "nwe_" in low_key:
            return True, "nwe_gear_items.py"
        if "civ1815" in low_key or "1815" in low_key:
            return True, "civ1815"
        if any(tok in low_key for tok in (
            "french_", "british_", "prussian_", "austrian_", "russian_", "dutch_",
            "hungarian_", "bavarian_", "brunswick", "kgl_", "polish_", "musket",
            "shako", "bicorne", "bearskin", "czapka", "hussar", "cuirassier",
            "voltigeur", "grenadier", "dragoon", "jaeger", "landwehr", "carabine",
            "bayonet", "sabre", "saber", "pistol", "cartridge", "wellington", "streetwalker",
        )):
            return True, "1815_mod_item"
        return False, "native_or_other"

    if table == "troops":
        if base_key in custom_idx["troop_ids"]:
            return True, custom_idx["troop_ids"][base_key]
        if any(tok in low_key for tok in (
            "1815", "french_", "british_", "prussian_", "austrian_", "russian_",
            "dutch_", "hungarian_", "bavarian_", "brunswick", "kgl_", "cossack",
            "kalmyk", "bashkir", "landwehr", "hussar", "cuirassier", "grenadier",
            "voltigeur", "dragoon", "jaeger", "uhlan", "lancer", "scots_grey",
        )):
            return True, "1815_mod_troop"
        return False, "native_or_other"

    return False, "standard"


def is_mp_or_tutorial_troop(key, raw_text):
    base = key[:-3] if key.endswith("_pl") else key
    low = base.lower()
    if any(tok in low for tok in ("multiplayer", "_mp_", "tutorial_", "quick_battle_", "quickbattle_", "coop_", "custom_")):
        return True
    if "multiplayer" in raw_text.lower() or "tutorial" in raw_text.lower():
        return True
    return False


def scan_legacy_terms(cns_entries_by_file):
    results = {}
    for fname, entries in sorted(cns_entries_by_file.items()):
        hits = []
        for key, val in entries.items():
            compact = val.replace(" ", "")
            matched = [term for term in LEGACY_TERMS if term in compact]
            if matched:
                hits.append({
                    "key": key,
                    "terms": matched,
                    "cns_text": val,
                })
        results[fname] = hits
    return results


def audit_p2a_sync(cns_entries_by_file):
    """Inspect keys modified in P2-A commit 9817564 (and any subsequent edits) vs current CNS CSVs."""
    report = {
        "git_ref": "9817564",
        "available": False,
        "keys_checked": 0,
        "entries": [],
    }
    try:
        repo_root = subprocess.check_output(
            ["git", "rev-parse", "--show-toplevel"], cwd=MOD_DIR, text=True, stderr=subprocess.DEVNULL
        ).strip()
        # Verify 9817564 exists
        subprocess.check_output(
            ["git", "cat-file", "-e", "9817564^{commit}"], cwd=repo_root, stderr=subprocess.DEVNULL
        )
        diff_files = [
            "Module_system/module_strings.py",
            "Module_system/module_dialogs.py",
            "Module_system/module_info_pages.py",
        ]
        # Compare 9817564~1 against working tree so P2-A + P2-A refinement are both included
        rel_prefix = os.path.relpath(MOD_DIR, repo_root).replace(os.sep, "/")
        git_paths = [
            f"{rel_prefix}/{p}" if rel_prefix != "." else p for p in diff_files
        ]
        diff_out = subprocess.check_output(
            ["git", "diff", "-U0", "9817564~1", "--"] + git_paths,
            cwd=repo_root,
            text=True,
            errors="replace",
        )
        report["available"] = True
    except Exception as exc:
        report["error"] = str(exc)
        return report

    cur_file = None
    str_keys = set()
    ip_keys = set()
    dlg_texts = []

    for ln in diff_out.splitlines():
        if ln.startswith("+++ b/"):
            cur_file = ln[6:]
            continue
        if not ln.startswith("+") or ln.startswith("+++"):
            continue
        body = ln[1:]
        if cur_file and cur_file.endswith("module_strings.py"):
            m = re.match(r"""^\s*\(\s*['"]([a-zA-Z0-9_]+)['"]\s*,""", body)
            if m:
                str_keys.add(f"str_{m.group(1)}")
        elif cur_file and cur_file.endswith("module_info_pages.py"):
            m = re.match(r"""^\s*\(\s*['"]([a-zA-Z0-9_]+)['"]\s*,""", body)
            if m:
                ip_keys.add(f"ip_{m.group(1)}")
                ip_keys.add(f"ip_{m.group(1)}_text")
        elif cur_file and cur_file.endswith("module_dialogs.py"):
            # Capture changed dialog snippet (including continuation lines) to match conversation.txt
            m = re.search(r'"([^"]{20,})"', body)
            if m:
                dlg_texts.append(m.group(1))
            else:
                cleaned = re.split(r'"\s*,', body, maxsplit=1)[0].strip().lstrip('"').rstrip("\\").strip()
                if len(cleaned) >= 20 and not cleaned.startswith("("):
                    dlg_texts.append(cleaned)

    entries = []
    gs_map = cns_entries_by_file.get("game_strings.csv", {})
    ip_map = cns_entries_by_file.get("info_pages.csv", {})
    dlg_map = cns_entries_by_file.get("dialogs.csv", {})

    for k in sorted(str_keys):
        cns_val = gs_map.get(k)
        compact = (cns_val or "").replace(" ", "")
        matched = [t for t in LEGACY_TERMS if t in compact]
        entries.append({
            "csv": "game_strings.csv",
            "key": k,
            "present_in_cns": cns_val is not None,
            "legacy_terms": matched,
            "cns_text": cns_val,
        })

    for k in sorted(ip_keys):
        cns_val = ip_map.get(k)
        compact = (cns_val or "").replace(" ", "")
        matched = [t for t in LEGACY_TERMS if t in compact]
        entries.append({
            "csv": "info_pages.csv",
            "key": k,
            "present_in_cns": cns_val is not None,
            "legacy_terms": matched,
            "cns_text": cns_val,
        })

    # Match changed dialog lines to dlga_* keys via conversation.txt
    conv_map = parse_conversation(os.path.join(MOD_DIR, "conversation.txt"))
    matched_dlg_keys = set()
    for snippet in dlg_texts:
        needle = snippet.strip().replace(" ", "_")[:45]
        for dk, dtxt in conv_map.items():
            if needle and needle in dtxt:
                matched_dlg_keys.add(dk)

    for k in sorted(matched_dlg_keys):
        cns_val = dlg_map.get(k)
        compact = (cns_val or "").replace(" ", "")
        matched = [t for t in LEGACY_TERMS if t in compact]
        entries.append({
            "csv": "dialogs.csv",
            "key": k,
            "present_in_cns": cns_val is not None,
            "legacy_terms": matched,
            "cns_text": cns_val,
        })

    report["keys_checked"] = len(entries)
    report["legacy_hit_count"] = sum(1 for e in entries if e["legacy_terms"])
    report["entries"] = entries
    return report


def main():
    parser = argparse.ArgumentParser(description="Audit Modules/1815 CNS localization gaps & legacy terms.")
    parser.add_argument("--out", default="tools/cns_gap_report.json", help="Output JSON report path")
    args = parser.parse_args()

    out_path = args.out if os.path.isabs(args.out) else os.path.join(MOD_DIR, args.out)

    # 1. Format health across all CSVs in languages/cns/
    format_health = {}
    cns_entries_by_file = {}
    for fname in sorted(os.listdir(CNS_DIR)):
        if not fname.endswith(".csv"):
            continue
        health, entries = audit_csv_file(os.path.join(CNS_DIR, fname))
        format_health[fname] = health
        cns_entries_by_file[fname] = entries

    # 2. Exact key-by-key diffs for 10 core tables
    custom_idx = build_1815_custom_index()
    id_troops = parse_id_troops(os.path.join(MS_DIR, "ID_troops.py"))

    troops_txt_map, troops_order = parse_troops(os.path.join(MOD_DIR, "troops.txt"))
    tables = [
        ("quick_strings", "quick_strings.csv", parse_quick_strings(os.path.join(MOD_DIR, "quick_strings.txt"))),
        ("game_strings", "game_strings.csv", parse_strings(os.path.join(MOD_DIR, "strings.txt"))),
        ("item_kinds", "item_kinds.csv", parse_item_kinds(os.path.join(MOD_DIR, "item_kinds1.txt"))),
        ("troops", "troops.csv", troops_txt_map),
        ("dialogs", "dialogs.csv", parse_conversation(os.path.join(MOD_DIR, "conversation.txt"))),
        ("game_menus", "game_menus.csv", parse_menus(os.path.join(MOD_DIR, "menus.txt"))),
        ("info_pages", "info_pages.csv", parse_info_pages(os.path.join(MOD_DIR, "info_pages.txt"))),
        ("factions", "factions.csv", parse_factions(os.path.join(MOD_DIR, "factions.txt"))),
        ("parties", "parties.csv", parse_parties(os.path.join(MOD_DIR, "parties.txt"))),
        ("party_templates", "party_templates.csv", parse_party_templates(os.path.join(MOD_DIR, "party_templates.txt"))),
    ]

    gaps = {}
    for table_name, csv_name, txt_map in tables:
        cns_map = cns_entries_by_file.get(csv_name, {})
        cns_keys = set(cns_map.keys())
        cns_keys_lower = {k.lower() for k in cns_keys}

        must_translate = []
        mp_or_tutorial = []
        ignored_internal_count = 0

        for key, raw_text in txt_map.items():
            # Warband keys are case-sensitive in some loaders and lowercase in others;
            # match exact first, and for parties/factions also accept lowercase match.
            if key in cns_keys or key.lower() in cns_keys_lower:
                continue

            if is_ignored_text(raw_text):
                ignored_internal_count += 1
                continue

            if table_name == "troops":
                base_trp = key[:-3] if key.endswith("_pl") else key
                trp_idx = id_troops.get(base_trp, troops_order.get(key, -1))
                if 1153 <= trp_idx <= 1221:
                    ignored_internal_count += 1
                    continue

            is_custom, source_tag = classify_source(table_name, key, raw_text, custom_idx)
            item_rec = {
                "key": key,
                "english_text": decode_txt_text(raw_text),
            }
            if table_name in {"quick_strings", "game_strings", "item_kinds", "troops"}:
                item_rec["is_1815_custom"] = is_custom
                item_rec["source"] = source_tag

            if table_name == "troops" and is_mp_or_tutorial_troop(key, raw_text):
                item_rec["category"] = "mp_or_tutorial"
                mp_or_tutorial.append(item_rec)
            else:
                must_translate.append(item_rec)

        custom_count = sum(1 for r in must_translate if r.get("is_1815_custom"))
        entry = {
            "csv_file": csv_name,
            "txt_key_count": len(txt_map),
            "cns_key_count": len(cns_keys),
            "must_translate_count": len(must_translate),
            "custom_1815_must_translate_count": custom_count,
            "ignored_internal_count": ignored_internal_count,
            "must_translate": must_translate,
        }
        if table_name == "troops":
            entry["mp_or_tutorial_count"] = len(mp_or_tutorial)
            entry["mp_or_tutorial"] = mp_or_tutorial
        gaps[table_name] = entry

    # 3. Legacy Calradia/medieval terms in all cns/*.csv
    cns_legacy_terms = scan_legacy_terms(cns_entries_by_file)
    p2a_sync = audit_p2a_sync(cns_entries_by_file)

    double_crlf_files = [
        fname for fname, info in format_health.items() if info["has_double_crlf"]
    ]
    total_legacy_hits = sum(len(v) for v in cns_legacy_terms.values())

    report = {
        "summary": {
            "csv_files_checked": len(format_health),
            "double_crlf_files": double_crlf_files,
            "must_translate_by_table": {k: v["must_translate_count"] for k, v in gaps.items()},
            "custom_1815_must_translate_by_table": {
                k: v["custom_1815_must_translate_count"] for k, v in gaps.items()
            },
            "total_must_translate": sum(v["must_translate_count"] for v in gaps.values()),
            "total_legacy_hits": total_legacy_hits,
            "p2a_sync_keys_checked": p2a_sync.get("keys_checked", 0),
            "p2a_sync_legacy_hits": p2a_sync.get("legacy_hit_count", 0),
        },
        "format_health": format_health,
        "gaps": gaps,
        "cns_legacy_terms": cns_legacy_terms,
        "p2a_sync_check": p2a_sync,
    }

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    # 4. Compact stdout summary
    print("=== CNS Localization Gap & Legacy-Term Audit ===")
    print(f"CSV files checked: {len(format_health)} | Double-CRLF files ({len(double_crlf_files)}): {', '.join(double_crlf_files) or 'none'}")
    print("Gaps (must_translate / 1815_custom / ignored_internal):")
    for k, v in gaps.items():
        extra = f", mp_or_tutorial={v['mp_or_tutorial_count']}" if "mp_or_tutorial_count" in v else ""
        print(
            f"  - {k:16s}: must={v['must_translate_count']:4d}, "
            f"1815_custom={v['custom_1815_must_translate_count']:4d}, "
            f"ignored={v['ignored_internal_count']:4d}{extra}"
        )
    print(f"Legacy Calradia/medieval hits in cns/*.csv: {total_legacy_hits}")
    for fname, hits in cns_legacy_terms.items():
        if hits:
            print(f"  - {fname:20s}: {len(hits)}")
    print(
        f"P2-A sync check (ref {p2a_sync['git_ref']}): "
        f"keys_checked={p2a_sync.get('keys_checked', 0)}, "
        f"legacy_hits={p2a_sync.get('legacy_hit_count', 0)}"
    )
    print(f"Report written to: {out_path}")


if __name__ == "__main__":
    main()
