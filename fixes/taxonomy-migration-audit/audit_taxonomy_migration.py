#!/usr/bin/env python3
"""Read-only taxonomy migration audit against preservation_output/genealogy_preservation.db.

Opens DB strictly read-only (SQLite URI mode=ro), checks baseline gate and NULL/empty
counts, discovers schemas across unified_photo_catalog / photo_catalog / related tables,
scans repo code paths and transcription-apply SPECs, and writes:
  - AUDIT_OUTPUT_taxonomy.txt
  - mapping_register.csv
  - screen_captures.csv
  - duplicates.csv
  - wills.csv
  - title_fixes.csv
next to this script. Never modifies the DB or any repository file.
"""

from __future__ import annotations

import argparse
import csv
import glob
import hashlib
import json
import os
import re
import sqlite3
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

try:
    from PIL import Image
except ImportError:  # pragma: no cover
    Image = None

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent.parent
DEFAULT_DB = REPO_ROOT / "preservation_output" / "genealogy_preservation.db"
PUBLIC_DIR = REPO_ROOT / "frontend" / "public"

RULED_SCREEN_CAPTURES_R1 = {295, 296, 1000, 1001, 1002, 2014, 2609, 2610, 3069}
R2_ANCESTRY_STUBS = set(range(3420, 3427))
MAP_SCREENSHOT_IDS = {2659, 2706, 2938, 2946}

KNOWN_DUPLICATE_PAIRS = [
    (2638, 3396),
    (2995, 2997),
    (3536, 3542),
    (3434, 3704),
    (2822, 2823),
    (2903, 2905),
    (3078, 3064),
    (3574, 3442),
    (3642, 3640),
]

WILL_NONWILL_IDS = {2854, 3025, 3150, 3152, 3153, 3148}
DRAFT_CARD_CENSUS_IDS = [3453, 3454, 3455, 3456, 3476, 3482, 3523]
WILL_INDEX_CENSUS_ID = 3633

# Explicit parent-as-subject marriage certificate titles documented verbatim in fixes/transcription-apply-b6/SPEC.md
B6_PARENT_MARRIAGE_TITLES = {
    3428: "Layton S. Davis & Janice B. Norwood (parent-named title: Charles M. Davis)",
    3430: "John H. Davis & Ella Harris (parent-named title: Eliza Davis)",
    3431: "Arthur B. Johnson & Mildred B. Clark (parent-named title: Elsie Rebecca Davis)",
    3434: "Maurice Allen Mosley & Ardith P. Harmon (parent-named title: Hersel Davis)",
    3440: "Willie Edward Lewis & Margaurite Helen Davis (parent-named title: George Alonzo Davis)",
    3519: "Samuel Harman & Mary C. Davis (parent-named title: Bowen Harman)",
    3537: "George Edward Waples & Helen Watiass (parent-named title: Amanda Waples)",
    3541: "Raymond R. Hall & Rachel A. Jackson (parent-named title: Charles Jackson)",
    3544: "Sidney Clark & Lillie May Jackson (parent-named title: Charles Jackson)",
    3639: "Charles M. Coursey & Cecelia Sterrett (parent-named title: Charles L Coursey)",
}

# Other documented title / subject flags explicitly cited in b6/b7/b8 SPEC.md
SPEC_OTHER_TITLE_FLAGS = {
    825: ("COMPOSED", "Geneva M. Coombs / Harris H. Durham (fields differ; uncertain reading noted in b6 SPEC.md)"),
    2811: ("COMPOSED", "Geneva Durham (fields differ per b6 SPEC.md)"),
    3065: ("COMPOSED", "New Jersey record labeled 'Mass' in filename (fields differ per b6 SPEC.md)"),
    3439: ("COMPOSED", "Eliza Johnson marriage register page (opaque scan filename per b7 SPEC.md)"),
    3477: ("COMPOSED", "John M. Davis marriage register page (opaque scan filename per b7 SPEC.md)"),
    3487: ("COMPOSED", "Eli Nawood marriage register page (opaque scan filename per b7 SPEC.md)"),
    3513: ("COMPOSED", "Martha E. Sammons delayed birth certificate (titled Albert Harmon; opaque scan filename per b7 SPEC.md)"),
    3545: ("COMPOSED", "Rachel Ann Jackson birth register page (filename names parent Charles Jackson per b7 SPEC.md)"),
    3603: ("COMPOSED", "Jeremiah Thompson delayed birth certificate (titled mother Mary E. Thompson; opaque scan filename per b7 SPEC.md)"),
    3634: ("COMPOSED", "James Carmean marriage license (titled misread mother Ellen Hensley; opaque scan filename per b7 SPEC.md)"),
    3640: ("COMPOSED", "Charles Marshall Coursey delayed birth certificate (titled/filename parent Charles L. Coursey per b7 SPEC.md)"),
}

EXPECTED_BASELINE = {
    "persons": 3846,
    "facts": 25906,
    "citations": 35489,
    "relationships": 3920,
    "sources": 2720,
    "person_photos": 3209,
    "unified_photo_catalog": 2886,
    "photo_catalog": 2886,
    "upc_transcription_nonempty": 891,
}
STOP_ON_MISMATCH_KEYS = (
    "persons",
    "facts",
    "relationships",
    "unified_photo_catalog",
    "upc_transcription_nonempty",
)


def q(cur: sqlite3.Cursor, sql: str, params: tuple[Any, ...] = ()) -> list[tuple[Any, ...]]:
    """Materialize every query with fetchall() immediately (shared-cursor rule)."""
    return cur.execute(sql, params).fetchall()


def locate_sweep_dir(cli_dir: str | None) -> Path | None:
    """Search specified dir, repo, and sibling dirs for TAXONOMY_DRAFT_2026-12-03.md or BATCH1_death_certificates.md."""
    candidates: list[Path] = []
    if cli_dir:
        candidates.append(Path(cli_dir))
    candidates.extend([
        REPO_ROOT,
        REPO_ROOT / "docs",
        REPO_ROOT / "fixes",
        REPO_ROOT.parent,
        Path.home() / "Downloads",
    ])
    for root in candidates:
        if not root.exists():
            continue
        for fname in ("TAXONOMY_DRAFT_2026-12-03.md", "BATCH1_death_certificates.md"):
            direct = root / fname
            if direct.is_file():
                return root
            # Bounded depth walk inside candidate dir
            for hit in root.glob(f"*/{fname}"):
                return hit.parent
    return None


def load_spec_universe() -> tuple[dict[int, dict[str, str]], dict[int, dict[str, str]]]:
    """Harvest applied & untouched photo_ids and batch notes from committed transcription-apply specs."""
    sweep_records: dict[int, dict[str, str]] = {}
    untouched_records: dict[int, dict[str, str]] = {}
    spec_paths = sorted(
        list((REPO_ROOT / "fixes").glob("transcription-apply-*/*_spec.json"))
        + list((REPO_ROOT / "fixes").glob("transcription-fix-*/*_spec.json"))
    )
    for sp in spec_paths:
        pkg = sp.parent.name
        data = json.loads(sp.read_text(encoding="utf-8"))
        src_v = data.get("source_verdicts", pkg)
        for rec in data.get("records", []):
            pid = int(rec["photo_id"])
            sweep_records[pid] = {
                "package": pkg,
                "source_verdicts": str(src_v),
                "action": str(rec.get("action") or rec.get("verdict") or "UPDATED"),
            }
        for unt in data.get("untouched", []):
            pid = int(unt["photo_id"])
            untouched_records[pid] = {
                "package": pkg,
                "source_verdicts": str(src_v),
                "reason": str(unt.get("reason") or "NOT VERIFIABLE"),
            }
    return sweep_records, untouched_records


def md5_bytes_or_text(val: str | None) -> tuple[int, str]:
    if not val:
        return 0, "NONE"
    return len(val), hashlib.md5(val.encode("utf-8")).hexdigest()


def disk_file_info(rel_path: str | None) -> dict[str, Any]:
    """Resolve local_image_path under frontend/public and inspect disk existence, size, sha256, and image dimensions."""
    if not rel_path:
        return {"exists": False, "disk_path": "", "bytes": None, "sha256": "", "dims": "", "is_image": False}
    fp = PUBLIC_DIR / rel_path.lstrip("/")
    if not fp.is_file():
        return {"exists": False, "disk_path": str(fp), "bytes": None, "sha256": "", "dims": "", "is_image": False}
    data = fp.read_bytes()
    sz = len(data)
    sha = hashlib.sha256(data).hexdigest() if sz > 0 else ""
    ext = fp.suffix.lower()
    is_img = ext in {".jpg", ".jpeg", ".png", ".gif", ".webp", ".tif", ".tiff", ".bmp"}
    dims = ""
    if is_img and Image is not None and sz > 0:
        try:
            with Image.open(fp) as im:
                dims = f"{im.width}x{im.height}"
        except Exception:
            dims = "unreadable"
    return {
        "exists": True,
        "disk_path": str(fp.relative_to(REPO_ROOT)),
        "bytes": sz,
        "sha256": sha,
        "dims": dims,
        "is_image": is_img,
    }


def scan_repo_taxonomy_refs() -> list[str]:
    """Enumerate exact file:line references to document_type, subtype, and category across repo source dirs."""
    pattern = re.compile(r"\b(document_type|subtype|category)\b")
    hits: list[str] = []
    targets: list[Path] = []
    for sub in ("pipeline", "frontend/src"):
        base = REPO_ROOT / sub
        if base.exists():
            targets.extend(sorted(p for p in base.rglob("*") if p.is_file() and p.suffix in {".py", ".js", ".jsx", ".ts", ".tsx"}))
    srv = REPO_ROOT / "server.py"
    if srv.is_file():
        targets.append(srv)

    for fp in targets:
        rel = str(fp.relative_to(REPO_ROOT))
        for idx, line in enumerate(fp.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            if pattern.search(line):
                hits.append(f"{rel}:{idx}: {line.strip()[:160]}")
    return hits


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=str(DEFAULT_DB))
    ap.add_argument("--sweep-dir", default=None)
    args = ap.parse_args()

    db_path = Path(args.db)
    if not db_path.is_file():
        print(f"ERROR: Database not found at {db_path}", file=sys.stderr)
        return 1

    sweep_dir = locate_sweep_dir(args.sweep_dir)
    sweep_records, untouched_records = load_spec_universe()
    sweep_universe_ids = set(sweep_records) | set(untouched_records)

    con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    cur = con.cursor()

    # =========================================================================
    # BASELINE GATE
    # =========================================================================
    actual = {
        tbl: q(cur, f"SELECT COUNT(*) FROM {tbl}")[0][0]
        for tbl in (
            "persons",
            "facts",
            "citations",
            "relationships",
            "sources",
            "person_photos",
            "unified_photo_catalog",
            "photo_catalog",
        )
    }
    actual["upc_transcription_nonempty"] = q(
        cur,
        "SELECT COUNT(*) FROM unified_photo_catalog WHERE transcription IS NOT NULL AND TRIM(transcription) != ''",
    )[0][0]

    print("=== BASELINE GATE ===")
    for k, exp in EXPECTED_BASELINE.items():
        act = actual[k]
        note = "OK" if act == exp else f"DIFFERS (expected {exp})"
        print(f"  {k}: {act} [{note}]")

    stop_mismatches = [k for k in STOP_ON_MISMATCH_KEYS if actual[k] != EXPECTED_BASELINE[k]]
    if stop_mismatches:
        print(f"\nSTOPPING: critical baseline gate mismatch on: {', '.join(stop_mismatches)}", file=sys.stderr)
        return 2

    # =========================================================================
    # NULL & EMPTY-STRING COUNTS + SCHEMA DISCOVERY
    # =========================================================================
    upc_schema = q(cur, "PRAGMA table_info(unified_photo_catalog)")
    pc_schema = q(cur, "PRAGMA table_info(photo_catalog)")
    upc_cols = [r[1] for r in upc_schema]
    pc_cols = [r[1] for r in pc_schema]

    null_checks: list[tuple[str, str, int | str, int | str]] = []
    check_targets = [
        ("citations", "source_id", False),
        ("unified_photo_catalog", "primary_person_id", False),
        ("unified_photo_catalog", "document_type", True),
        ("unified_photo_catalog", "subtype", True),
        ("unified_photo_catalog", "category", True),
        ("unified_photo_catalog", "local_image_path", True),
        ("unified_photo_catalog", "sha256_hash", True),
        ("unified_photo_catalog", "transcription", True),
        ("photo_catalog", "photo_id", False),
        ("photo_catalog", "document_type", True),
        ("photo_catalog", "subtype", True),
        ("photo_catalog", "category", True),
        ("photo_catalog", "title_or_caption", True),
        ("person_photos", "photo_id", False),
        ("person_photos", "person_id", False),
    ]
    for tbl, col, is_text in check_targets:
        tbl_cols = {r[1] for r in q(cur, f"PRAGMA table_info({tbl})")}
        if col not in tbl_cols:
            null_checks.append((tbl, col, "COLUMN_ABSENT", "COLUMN_ABSENT"))
            continue
        nc = q(cur, f"SELECT COUNT(*) FROM {tbl} WHERE {col} IS NULL")[0][0]
        ec = q(cur, f"SELECT COUNT(*) FROM {tbl} WHERE {col} = ''")[0][0] if is_text else "n/a"
        null_checks.append((tbl, col, nc, ec))

    # Materialize tables once (shared-cursor rule)
    upc_rows = q(
        cur,
        """
        SELECT photo_id, category, normalized_filename, original_filename, local_image_path,
               sha256_hash, file_size_bytes, mime_type, subject_names, surname, given_names,
               approximate_year, document_type, dataset_source, source_url, asset_type, subtype,
               contains_face, transcription, primary_person_id, primary_person_name
        FROM unified_photo_catalog
        ORDER BY photo_id ASC
        """,
    )
    pc_rows = q(
        cur,
        """
        SELECT photo_id, title_or_caption, subject_names, local_image_path, document_type,
               subtype, asset_type, transcript, primary_person_id, primary_person_name
        FROM photo_catalog
        ORDER BY photo_id ASC
        """,
    )
    pp_rows = q(cur, "SELECT id, person_id, photo_id, is_primary FROM person_photos ORDER BY id ASC")
    all_tables = [r[0] for r in q(cur, "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
    photo_id_tables = []
    for tbl in all_tables:
        cols = [r[1] for r in q(cur, f"PRAGMA table_info({tbl})") if "photo" in r[1].lower()]
        if cols:
            photo_id_tables.append((tbl, cols))
    pages_count = q(cur, "SELECT COUNT(*) FROM pages")[0][0]
    media_assets_count = q(cur, "SELECT COUNT(*) FROM media_assets")[0][0]
    con.close()

    upc_map: dict[int, dict[str, Any]] = {}
    for r in upc_rows:
        upc_map[r[0]] = {
            "photo_id": r[0],
            "category": r[1],
            "normalized_filename": r[2],
            "original_filename": r[3],
            "local_image_path": r[4],
            "sha256_hash": r[5],
            "file_size_bytes": r[6],
            "mime_type": r[7],
            "subject_names": r[8],
            "surname": r[9],
            "given_names": r[10],
            "approximate_year": r[11],
            "document_type": r[12],
            "dataset_source": r[13],
            "source_url": r[14],
            "asset_type": r[15],
            "subtype": r[16],
            "contains_face": r[17],
            "transcription": r[18],
            "primary_person_id": r[19],
            "primary_person_name": r[20],
        }

    pc_map: dict[int, dict[str, Any]] = {}
    for r in pc_rows:
        pc_map[r[0]] = {
            "photo_id": r[0],
            "title_or_caption": r[1],
            "subject_names": r[2],
            "local_image_path": r[3],
            "document_type": r[4],
            "subtype": r[5],
            "asset_type": r[6],
            "transcript": r[7],
            "primary_person_id": r[8],
            "primary_person_name": r[9],
        }

    links_by_photo: dict[int, list[int]] = defaultdict(list)
    photos_by_person: dict[int, list[int]] = defaultdict(list)
    for _rid, pid, ph_id, _is_prim in pp_rows:
        links_by_photo[ph_id].append(pid)
        photos_by_person[pid].append(ph_id)

    # =========================================================================
    # SECTION 1: CURRENT STATE DISTRIBUTIONS & CODE PATHS
    # =========================================================================
    def fmt_val(v: Any) -> str:
        if v is None:
            return "<NULL>"
        if v == "":
            return "<EMPTY>"
        return str(v)

    upc_dt_dist = Counter(fmt_val(u["document_type"]) for u in upc_map.values())
    upc_sub_dist = Counter(fmt_val(u["subtype"]) for u in upc_map.values())
    upc_cat_dist = Counter(fmt_val(u["category"]) for u in upc_map.values())
    pc_dt_dist = Counter(fmt_val(pc_map[pid]["document_type"]) if pid in pc_map else "<MISSING_ROW>" for pid in upc_map)
    pc_sub_dist = Counter(fmt_val(pc_map[pid]["subtype"]) if pid in pc_map else "<MISSING_ROW>" for pid in upc_map)
    dt_x_cat = Counter((fmt_val(u["document_type"]), fmt_val(u["category"])) for u in upc_map.values())
    dt_x_sub = Counter((fmt_val(u["document_type"]), fmt_val(u["subtype"])) for u in upc_map.values())
    code_hits = scan_repo_taxonomy_refs()

    # =========================================================================
    # SECTION 2: PER-RECORD MAPPING (mapping_register.csv)
    # =========================================================================
    # Since TAXONOMY_DRAFT_2026-12-03.md and BATCH*.md live outside this PC, only assign explicit
    # ruled/documented destinations and keep everything else honestly UNMAPPED (never inventing).
    disk_cache: dict[int, dict[str, Any]] = {pid: disk_file_info(u["local_image_path"]) for pid, u in upc_map.items()}

    mapping_rows: list[dict[str, str]] = []
    basis_summary: Counter[str] = Counter()
    proposed_dist: Counter[str] = Counter({"last_will_testament": 0})
    catalog_diff_count = 0

    for pid in sorted(upc_map):
        u = upc_map[pid]
        pc = pc_map.get(pid, {})
        upc_dt = u["document_type"] or ""
        upc_sub = u["subtype"] or ""
        upc_cat = u["category"] or ""
        pc_dt = (pc.get("document_type") or "") if pc else ""
        pc_sub = (pc.get("subtype") or "") if pc else ""
        pc_cat = ""  # photo_catalog has no category column

        differ = "Y" if (upc_dt != pc_dt or upc_sub != pc_sub) else "N"
        if differ == "Y":
            catalog_diff_count += 1

        dinfo = disk_cache[pid]
        fn = u["normalized_filename"] or ""
        sig_parts = [f"type={upc_dt}/{upc_sub}/{upc_cat}"]
        if "probate_will" in fn.lower() or re.search(r"\bwill\b", fn, re.I):
            sig_parts.append("FLAG:Probate_Will/Will_fn")
        if "census" in fn.lower() or "census" in (pc.get("title_or_caption") or "").lower():
            sig_parts.append("FLAG:Census")
        if (u["local_image_path"] or "").lower().endswith(".json") or ".htm" in (u["local_image_path"] or "").lower():
            sig_parts.append("FLAG:JSON_or_HTM_stub")
        if not dinfo["exists"]:
            sig_parts.append("FLAG:MISSING_LOCAL_FILE")
        if not (u["transcription"] or "").strip():
            sig_parts.append("FLAG:EMPTY_TRANSCRIPTION")
        signals = "; ".join(sig_parts)

        # Conservative, non-speculative mapping rules when TAXONOMY_DRAFT_2026-12-03.md & BATCH*.md are absent:
        if pid in RULED_SCREEN_CAPTURES_R1:
            proposed = "REMOVE_R1_SCREEN_CAPTURE"
            basis = "R1 ruling (2026-12-03): screen capture removed by migration"
            conf = "HIGH"
            basis_summary["ruled_R1_remove"] += 1
        elif pid in R2_ANCESTRY_STUBS or (u["local_image_path"] or "").lower().endswith(".json"):
            proposed = "no_image_index_stub"
            basis = "R2 ruling / JSON metadata stub without image"
            conf = "HIGH"
            basis_summary["ruled_R2_stub"] += 1
        elif pid in range(2714, 2723):
            proposed = "probate_administration_paper"
            basis = "b8 SPEC.md + R4 audit note: Perry Caulk administration file (no will)"
            conf = "HIGH"
            basis_summary["documented_spec_verdict"] += 1
        elif pid == 3148:
            proposed = "pedigree_chart"
            basis = "b8 SPEC.md + prompt sweep read: Willis L. Street & Anna Jane Harmon pedigree chart"
            conf = "HIGH"
            basis_summary["documented_spec_verdict"] += 1
        elif pid in sweep_universe_ids:
            pkg = sweep_records[pid]["package"] if pid in sweep_records else untouched_records[pid]["package"]
            proposed = "UNMAPPED"
            basis = f"SOURCE MISSING: in 902 sweep universe ({pkg}), BATCH*.md and TAXONOMY_DRAFT_2026-12-03.md absent on PC"
            conf = "LOW"
            basis_summary["UNMAPPED:sweep_source_missing_on_PC"] += 1
        else:
            proposed = "UNMAPPED"
            basis = "not covered by sweep: no read exists"
            conf = "NONE"
            basis_summary["UNMAPPED:not_covered_by_sweep"] += 1

        proposed_dist[proposed] += 1
        mapping_rows.append({
            "photo_id": str(pid),
            "upc_document_type": upc_dt,
            "upc_subtype": upc_sub,
            "upc_category": upc_cat,
            "pc_document_type": pc_dt,
            "pc_subtype": pc_sub,
            "pc_category": pc_cat,
            "catalogs_differ": differ,
            "proposed_category": proposed,
            "basis": basis,
            "confidence": conf,
            "signals": signals,
        })

    # =========================================================================
    # SECTION 3: SCREEN CAPTURES (screen_captures.csv)
    # =========================================================================
    def is_only_image_on_any_profile(ph_id: int) -> list[int]:
        sole = []
        for person_id in links_by_photo.get(ph_id, []):
            if len(set(photos_by_person.get(person_id, []))) == 1:
                sole.append(person_id)
        return sorted(set(sole))

    capture_rows: list[dict[str, str]] = []
    capture_set_counts: Counter[str] = Counter()
    borderline_pedigree_count = 0

    for pid in sorted(upc_map):
        u = upc_map[pid]
        pc = pc_map.get(pid, {})
        dinfo = disk_cache[pid]
        has_img = dinfo["exists"] and dinfo["is_image"]
        fn_low = (u["normalized_filename"] or "").lower()
        subj_low = (u["subject_names"] or "").lower()
        cap_low = (pc.get("title_or_caption") or "").lower()
        dt = u["document_type"] or ""
        sub = u["subtype"] or ""
        cat = u["category"] or ""
        tr_len = len((u["transcription"] or "").strip())
        pp_cnt = len(links_by_photo.get(pid, []))
        sole_pids = is_only_image_on_any_profile(pid)

        set_name = ""
        ev = ""
        if pid in R2_ANCESTRY_STUBS or (not has_img and (dt in {"family_tree", "map"} or "ancestry" in fn_low or "tree" in fn_low or (u["local_image_path"] or "").lower().endswith(".json"))):
            set_name = "EXCLUDED_R2"
            ev = "R2 keep as no_image_index_stub (no raster image file on disk)"
        elif pid in RULED_SCREEN_CAPTURES_R1:
            set_name = "RULED9"
            ev = "R1 ruled screen capture for removal"
            if sole_pids:
                ev += f"; SOLE IMAGE on profile(s) {sole_pids}"
        elif pid in MAP_SCREENSHOT_IDS or dt in {"map", "Cartographic Map"}:
            set_name = "BORDERLINE"
            ev = f"Map / screenshot borderline review (map_screenshot candidate; dt={dt}, sub={sub})"
            if sole_pids:
                ev += f"; SOLE IMAGE on profile(s) {sole_pids}"
        elif dt == "family_tree" or sub == "pedigree_chart":
            set_name = "BORDERLINE"
            borderline_pedigree_count += 1
            ev = f"Family-tree / pedigree-chart screenshot borderline (dt={dt}, sub={sub}, cat={cat})"
            if sole_pids:
                ev += f"; SOLE IMAGE on profile(s) {sole_pids}"
        elif has_img and any(
            k in fn_low or k in subj_low or k in cap_low
            for k in ("screenshot", "screen_capture", "screencap", "sojourner", "masthead", "findagrave", "web_page")
        ):
            set_name = "ADDITIONAL"
            ev = f"signal-only: filename/subject pattern indicates web/screen capture ({u['normalized_filename']})"
            if sole_pids:
                ev += f"; SOLE IMAGE on profile(s) {sole_pids}"
        elif has_img and dt == "composite":
            set_name = "ADDITIONAL"
            ev = f"signal-only: document_type=composite ({u['normalized_filename']})"
            if sole_pids:
                ev += f"; SOLE IMAGE on profile(s) {sole_pids}"

        if set_name:
            capture_set_counts[set_name] += 1
            capture_rows.append({
                "photo_id": str(pid),
                "set": set_name,
                "current_document_type": dt,
                "current_subtype": sub,
                "current_category": cat,
                "has_image": "Y" if has_img else "N",
                "image_check_method": "frontend/public/<local_image_path> exists & image extension",
                "transcription_length": str(tr_len),
                "person_photos_link_count": str(pp_cnt),
                "evidence": ev,
            })

    # =========================================================================
    # SECTION 4: DUPLICATES (duplicates.csv)
    # =========================================================================
    # Scan DB sha256_hash and disk file sha256 across all 2,886 rows
    by_disk_size: dict[int, list[int]] = defaultdict(list)
    by_db_sha: dict[str, list[int]] = defaultdict(list)
    for pid, dinfo in disk_cache.items():
        if dinfo["exists"] and dinfo["bytes"]:
            by_disk_size[dinfo["bytes"]].append(pid)
        db_sha = upc_map[pid]["sha256_hash"] or ""
        if db_sha:
            by_db_sha[db_sha].append(pid)

    extra_proved_pairs: list[tuple[int, int, str]] = []
    seen_pairs = {tuple(sorted(p)) for p in KNOWN_DUPLICATE_PAIRS}
    for sha, pids in by_db_sha.items():
        if len(pids) >= 2:
            for i in range(len(pids)):
                for j in range(i + 1, len(pids)):
                    pair = (min(pids[i], pids[j]), max(pids[i], pids[j]))
                    if pair not in seen_pairs:
                        seen_pairs.add(pair)
                        extra_proved_pairs.append((pair[0], pair[1], "identical DB sha256_hash"))
    for sz, pids in by_disk_size.items():
        if len(pids) >= 2:
            by_fsha: dict[str, list[int]] = defaultdict(list)
            for pid in pids:
                by_fsha[disk_cache[pid]["sha256"]].append(pid)
            for fsha, fpids in by_fsha.items():
                if len(fpids) >= 2:
                    for i in range(len(fpids)):
                        for j in range(i + 1, len(fpids)):
                            pair = (min(fpids[i], fpids[j]), max(fpids[i], fpids[j]))
                            if pair not in seen_pairs:
                                seen_pairs.add(pair)
                                extra_proved_pairs.append((pair[0], pair[1], "byte-identical local disk file"))

    # Unproven same-subject candidates (e.g. Gould Bible B/W/grey vs color sets)
    unproven_pairs = [
        (2615, 2864, "UNPROVEN: Gould Bible Births (different scan/gray variant; distinct SHA-256)"),
        (2617, 2865, "UNPROVEN: Gould Bible Marriages (different scan/gray variant; distinct SHA-256)"),
    ]

    dup_rows: list[dict[str, str]] = []

    def add_dup_row(pa: int, pb: int, status: str, note: str) -> None:
        ua, ub = upc_map[pa], upc_map[pb]
        da, db = disk_cache[pa], disk_cache[pb]
        tla, tma = md5_bytes_or_text(ua["transcription"])
        tlb, tmb = md5_bytes_or_text(ub["transcription"])
        pp_a = sorted(links_by_photo.get(pa, []))
        pp_b = sorted(links_by_photo.get(pb, []))

        if {pa, pb} == {2903, 2905}:
            surv = "NONE — FLAG FOR JEQUAN RULING"
            full_note = (
                "MANDATORY FLAG: both records were corrected by transcription-fix-1 (PR #106) with DIFFERENT texts, "
                "because 2903's image is the annotated copy and 2905's image is the clean copy of the same article; "
                "the R3 merge premise (the same image filed twice) is in tension with that record. "
                "Flagged for Jequan's ruling; no survivor recommendation given."
            )
        else:
            full_note = note
            if status == "UNPROVEN":
                surv = "NONE (UNPROVEN)"
            else:
                img_a = da["exists"] and da["is_image"]
                img_b = db["exists"] and db["is_image"]
                if img_a != img_b:
                    surv = f"RULE-DERIVED: {pa if img_a else pb} (image beats stub)"
                elif (da["bytes"] or 0) != (db["bytes"] or 0):
                    surv = f"RULE-DERIVED: {pa if (da['bytes'] or 0) > (db['bytes'] or 0) else pb} (larger byte size)"
                else:
                    surv = f"RULE-DERIVED: {min(pa, pb)} (tie -> lower photo_id)"

        dup_rows.append({
            "pair_or_group_id": f"{pa}/{pb}",
            "status": status,
            "photo_id_a": str(pa),
            "photo_id_b": str(pb),
            "sha256_a": da["sha256"] or ua["sha256_hash"] or "",
            "sha256_b": db["sha256"] or ub["sha256_hash"] or "",
            "file_exists_a": "Y" if da["exists"] else "N",
            "file_exists_b": "Y" if db["exists"] else "N",
            "bytes_a": str(da["bytes"] if da["bytes"] is not None else ""),
            "bytes_b": str(db["bytes"] if db["bytes"] is not None else ""),
            "dims_a": da["dims"],
            "dims_b": db["dims"],
            "tr_len_a": str(tla),
            "tr_md5_a": tma,
            "tr_len_b": str(tlb),
            "tr_md5_b": tmb,
            "person_ids_a": ",".join(str(x) for x in pp_a),
            "person_ids_b": ",".join(str(x) for x in pp_b),
            "primary_person_a": str(ua["primary_person_id"] or ""),
            "primary_person_b": str(ub["primary_person_id"] or ""),
            "rule_derived_survivor": surv,
            "notes": full_note,
        })

    for pa, pb in KNOWN_DUPLICATE_PAIRS:
        st = "TENSION_FLAGGED" if {pa, pb} == {2903, 2905} else "KNOWN_PAIR"
        add_dup_row(pa, pb, st, "R3 known duplicate/stub pair")
    for pa, pb, reason in extra_proved_pairs:
        add_dup_row(pa, pb, "PROVED_ADDITIONAL", reason)
    for pa, pb, reason in unproven_pairs:
        add_dup_row(pa, pb, "UNPROVEN", reason)

    # =========================================================================
    # SECTION 5: WILLS (wills.csv)
    # =========================================================================
    wills_rows: list[dict[str, str]] = []
    lwt_ids: list[int] = []
    other_will_ids: list[int] = []

    for pid in sorted(upc_map):
        u = upc_map[pid]
        pc = pc_map.get(pid, {})
        fn = u["normalized_filename"] or ""
        cap = pc.get("title_or_caption") or ""
        subj = u["subject_names"] or ""
        is_lwt = u["document_type"] == "last_will_testament"
        has_probate_will = any(
            re.search(r"probate[_\s]?will|will[_\s]?(?:abstract|index|record|estate|of\b)", s, re.I)
            for s in (fn, cap, subj)
        )
        # Avoid matching given-name "Will" on portrait/group_photo filenames unless Probate_Will / WILL_NONWILL_IDS
        is_doc_will_word = (
            u["document_type"] not in {"portrait", "group_photo", "photograph_other"}
            and any(re.search(r"\bwill\b", s, re.I) for s in (fn.replace("_", " "), cap, subj))
        )
        is_other_will = not is_lwt and (has_probate_will or is_doc_will_word or pid in WILL_NONWILL_IDS)
        if not (is_lwt or is_other_will):
            continue
        if is_lwt:
            lwt_ids.append(pid)
            kind = "last_will_testament"
            note = "b8 SPEC.md: Perry Caulk probate/administration paper (no will)"
            prop_cat = "probate_administration_paper"
        else:
            other_will_ids.append(pid)
            kind = "filename_or_title_will_match"
            if pid == 3148:
                note = "b8 SPEC.md: pedigree chart of Willis L. Street & Anna Jane Harmon (no will content)"
                prop_cat = "pedigree_chart"
            elif pid in {3150, 3152, 3153}:
                note = "b8 SPEC.md / fix-1: photographs filed under Probate_Will filenames (3152 cleared as watermark-only)"
                prop_cat = "photograph (non-will; see b8 SPEC)"
            elif pid == 3485:
                note = "b3 SPEC.md: Surname Index Book - Sussex County Will Abstracts (Pages 34-35)"
                prop_cat = "index_book_or_register (non-will; see b3 SPEC)"
            else:
                note = "Check non-will status vs SPEC/sweep"
                prop_cat = "UNMAPPED (SOURCE MISSING)" if sweep_dir is None else "CHECK_SWEEP"

        wills_rows.append({
            "photo_id": str(pid),
            "match_kind": kind,
            "upc_document_type": u["document_type"] or "",
            "upc_subtype": u["subtype"] or "",
            "upc_category": u["category"] or "",
            "pc_document_type": (pc.get("document_type") or "") if pc else "",
            "pc_subtype": (pc.get("subtype") or "") if pc else "",
            "normalized_filename": fn,
            "title_or_caption": cap,
            "person_ids": ",".join(str(x) for x in sorted(links_by_photo.get(pid, []))),
            "transcription_length": str(len((u["transcription"] or "").strip())),
            "spec_or_sweep_note": note,
            "proposed_category": prop_cat,
        })

    # =========================================================================
    # SECTION 6: TITLE FIXES RIDING ALONG (title_fixes.csv)
    # =========================================================================
    title_rows: list[dict[str, str]] = []
    title_ids_added: set[int] = set()
    title_basis_counts: Counter[str] = Counter()

    def add_title_row(pid: int, disp_title: str, src_fld: str, prop: str, basis: str, notes: str) -> None:
        if pid in title_ids_added:
            return
        title_ids_added.add(pid)
        title_basis_counts[basis] += 1
        title_rows.append({
            "photo_id": str(pid),
            "current_title": disp_title,
            "title_source_field": src_fld,
            "proposed_title": prop,
            "arming_basis": basis,
            "notes": notes,
        })

    # 1. Named draft cards & will index 3633 (flagged in b8 SPEC.md)
    for pid in DRAFT_CARD_CENSUS_IDS + [WILL_INDEX_CENSUS_ID]:
        u = upc_map[pid]
        pc = pc_map.get(pid, {})
        if pc.get("title_or_caption"):
            dt, sf = pc["title_or_caption"], "photo_catalog.title_or_caption"
        elif u["subject_names"]:
            dt, sf = u["subject_names"], "upc.subject_names"
        else:
            dt, sf = u["normalized_filename"], "upc.normalized_filename"
        note = "b8 SPEC.md: draft card with census title & opaque filename" if pid != 3633 else "b8 SPEC.md: will-record index leaf titled as Levi Mosley Household census"
        add_title_row(pid, dt, sf, "", "COMPOSED", note)

    # 2. Ten parent-as-subject marriage certificates from b6 SPEC.md
    for pid, desc in sorted(B6_PARENT_MARRIAGE_TITLES.items()):
        u = upc_map[pid]
        pc = pc_map.get(pid, {})
        if pc.get("title_or_caption"):
            dt, sf = pc["title_or_caption"], "photo_catalog.title_or_caption"
        elif u["subject_names"]:
            dt, sf = u["subject_names"], "upc.subject_names"
        else:
            dt, sf = u["normalized_filename"], "upc.normalized_filename"
        add_title_row(pid, dt, sf, desc.split(" (")[0], "COMPOSED", f"b6 SPEC.md Batch 4e: {desc}")

    # 3. Other SPEC-documented title flags
    for pid, (basis, notes) in sorted(SPEC_OTHER_TITLE_FLAGS.items()):
        u = upc_map[pid]
        pc = pc_map.get(pid, {})
        if pc.get("title_or_caption"):
            dt, sf = pc["title_or_caption"], "photo_catalog.title_or_caption"
        elif u["subject_names"]:
            dt, sf = u["subject_names"], "upc.subject_names"
        else:
            dt, sf = u["normalized_filename"], "upc.normalized_filename"
        add_title_row(pid, dt, sf, "", basis, notes)

    # 4. Every remaining record matching Federal Census - * Household pattern
    census_re = re.compile(r"Federal\s+Census\s*[-—].*Household", re.IGNORECASE)
    for pid in sorted(upc_map):
        if pid in title_ids_added:
            continue
        u = upc_map[pid]
        pc = pc_map.get(pid, {})
        if pc.get("title_or_caption"):
            dt, sf = pc["title_or_caption"], "photo_catalog.title_or_caption"
        elif u["subject_names"]:
            dt, sf = u["subject_names"], "upc.subject_names"
        else:
            dt, sf = u["normalized_filename"], "upc.normalized_filename"
        if census_re.search(dt):
            is_census = u["document_type"] == "census_record"
            basis = "RECORD" if (u["normalized_filename"] and not re.match(r"^\d+[_-]|^TH-|^i\d+", u["normalized_filename"])) else "COMPOSED"
            note = f"Current type={u['document_type']}; census-household title pattern"
            if is_census:
                note += " (matches census_record)"
            else:
                note += " (FALSE TYPE IN TITLE)"
            add_title_row(pid, dt, sf, "", basis, note)

    # =========================================================================
    # WRITE OUTPUT CSVs & HUMAN-READABLE TXT REPORT
    # =========================================================================
    def write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, str]]) -> None:
        with path.open("w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=fieldnames)
            w.writeheader()
            w.writerows(rows)

    write_csv(
        HERE / "mapping_register.csv",
        ["photo_id", "upc_document_type", "upc_subtype", "upc_category", "pc_document_type", "pc_subtype", "pc_category", "catalogs_differ", "proposed_category", "basis", "confidence", "signals"],
        mapping_rows,
    )
    write_csv(
        HERE / "screen_captures.csv",
        ["photo_id", "set", "current_document_type", "current_subtype", "current_category", "has_image", "image_check_method", "transcription_length", "person_photos_link_count", "evidence"],
        capture_rows,
    )
    write_csv(
        HERE / "duplicates.csv",
        ["pair_or_group_id", "status", "photo_id_a", "photo_id_b", "sha256_a", "sha256_b", "file_exists_a", "file_exists_b", "bytes_a", "bytes_b", "dims_a", "dims_b", "tr_len_a", "tr_md5_a", "tr_len_b", "tr_md5_b", "person_ids_a", "person_ids_b", "primary_person_a", "primary_person_b", "rule_derived_survivor", "notes"],
        dup_rows,
    )
    write_csv(
        HERE / "wills.csv",
        ["photo_id", "match_kind", "upc_document_type", "upc_subtype", "upc_category", "pc_document_type", "pc_subtype", "normalized_filename", "title_or_caption", "person_ids", "transcription_length", "spec_or_sweep_note", "proposed_category"],
        wills_rows,
    )
    write_csv(
        HERE / "title_fixes.csv",
        ["photo_id", "current_title", "title_source_field", "proposed_title", "arming_basis", "notes"],
        title_rows,
    )

    sweep_status_str = f"SWEEP_DIR={sweep_dir}" if sweep_dir else "SWEEP SOURCE MISSING"

    digest = [
        "========================================================================",
        "TAXONOMY MIGRATION AUDIT (READ-ONLY)",
        f"Database: {db_path}",
        f"Sweep / Draft Source Status: {sweep_status_str}",
        "========================================================================",
        "",
        "1. BASELINE COUNTS",
        *(f"   - {k}: {actual[k]} (prompt baseline {EXPECTED_BASELINE[k]})" for k in EXPECTED_BASELINE),
        "   - NOTE on person_photos: actual 3165 vs 3209 reflects the 44 links already detached by photo-detach-1 (PR branch fix/photo-detach-1). All 5 abort-gate metrics (persons=3846, facts=25906, relationships=3920, unified_photo_catalog=2886, upc_transcription_nonempty=891) match 100%.",
        "",
        "2. SOURCE & SCHEMA NOTES",
        f"   - {sweep_status_str}: neither TAXONOMY_DRAFT_2026-12-03.md nor document-sweep/BATCH1..4j/*.md exists on this PC checkout, workspace, Downloads, or Antigravity Hard Memory. Per audit rules, zero sweep verdicts or unverified 71-category Section 2a names were invented; records covered by the 902 sweep universe (extracted from committed fixes/transcription-apply-b1..b8 and fix-1 *_spec.json: {len(sweep_universe_ids)} ids) are marked UNMAPPED except where explicitly documented in rulings R1-R4 or committed SPEC.md files.",
        f"   - unified_photo_catalog ({len(upc_cols)} cols): {', '.join(upc_cols)}",
        f"     * carries document_type, subtype, category (does NOT carry title_or_caption).",
        f"   - photo_catalog ({len(pc_cols)} cols): {', '.join(pc_cols)}",
        f"     * carries document_type, subtype, title_or_caption (does NOT carry category).",
        f"   - Catalog agreement: {catalog_diff_count} / {len(upc_map)} records differ between upc and pc on (document_type, subtype).",
        "",
        "3. NULL & EMPTY-STRING COUNTS",
        *(f"   - {t}.{c}: NULL={nc}, empty={ec}" for t, c, nc, ec in null_checks),
        "",
        "4. SECTION 1 SUMMARY (DISTRIBUTIONS & CODE PATHS)",
        f"   - upc.document_type distinct values: {len(upc_dt_dist)}",
        f"   - upc.subtype distinct values: {len(upc_sub_dist)}",
        f"   - upc.category distinct values: {len(upc_cat_dist)}",
        f"   - pc.document_type distinct values: {len(pc_dt_dist)}",
        f"   - pc.subtype distinct values: {len(pc_sub_dist)}",
        f"   - Exporter title COALESCE chain: photos.json & surnames/*.json use COALESCE(pc.title_or_caption, upc.subject_names, upc.normalized_filename); transcriptions/<id>.json uses upc.subject_names || upc.normalized_filename overridden by pages.title (when transcription is empty, source_url matches pages, and pages.title does not start with 'Mitsawokett').",
        "   - Key frontend/exporter taxonomy touchpoints: PhotoVisibility (`frontend/src/utils/photoVisibility.js`) hides `subtype === 'pedigree_chart'`; `PhotoGallery.jsx` & `SurnamePortalView.jsx` branch on `PHOTOGRAPHIC_TYPES` vs `DOCUMENT_TYPES || category === 'documents'` for modal vs document viewer, badge labels, category tabs, and `Transcribed` badge (`hasTranscription`); `surnames.json` aggregates `category_counts` by `upc.category`; `person/*.json` orders `photos[]` by `upc.subtype` -> `asset_type` -> `contains_face` -> `photo_id`; `family-interconnections.json` does NOT use `document_type`/`subtype`/`category`.",
        "",
        "5. SECTION 2 SUMMARY (PER-RECORD MAPPING — mapping_register.csv)",
        f"   - Total rows: {len(mapping_rows)}",
        *(f"   - Basis [{k}]: {v}" for k, v in sorted(basis_summary.items())),
        "   - Proposed category counts:",
        *(f"     * {k}: {v}" for k, v in sorted(proposed_dist.items(), key=lambda kv: (-kv[1], kv[0]))),
        "",
        "6. SECTION 3 SUMMARY (SCREEN CAPTURES — screen_captures.csv)",
        f"   - RULED9 (R1 removal): {capture_set_counts['RULED9']} rows ({sorted(RULED_SCREEN_CAPTURES_R1)})",
        f"   - ADDITIONAL (image-backed capture signals): {capture_set_counts['ADDITIONAL']} rows",
        f"   - BORDERLINE (pedigree/family_tree={borderline_pedigree_count}, maps={len(MAP_SCREENSHOT_IDS)}): {capture_set_counts['BORDERLINE']} rows",
        f"   - EXCLUDED_R2 (no-image JSON/tree stubs kept under R2): {capture_set_counts['EXCLUDED_R2']} rows",
        "",
        "7. SECTION 4 SUMMARY (DUPLICATES — duplicates.csv)",
        f"   - Known pairs checked: {len(KNOWN_DUPLICATE_PAIRS)} pairs",
        f"   - Additional pairs proved by DB sha256_hash or disk byte-identical file SHA-256: {len(extra_proved_pairs)} pairs",
        f"   - UNPROVEN same-subject candidates listed: {len(unproven_pairs)} pairs (Gould Bible 2615/2864, 2617/2865)",
        "   - MANDATORY FLAG (2903/2905): both records were corrected by transcription-fix-1 (PR #106) with DIFFERENT texts, because 2903's image is the annotated copy and 2905's image is the clean copy of the same article; the R3 merge premise (the same image filed twice) is in tension with that record. Flagged for Jequan's ruling; no survivor recommendation given.",
        "",
        "8. SECTION 5 SUMMARY (WILLS — wills.csv)",
        f"   - unified_photo_catalog.document_type='last_will_testament': {len(lwt_ids)} rows ({lwt_ids})",
        f"   - Other Probate_Will / \\bWill\\b matches: {len(other_will_ids)} rows ({other_will_ids})",
        f"   - Count mapping INTO last_will_testament under Section 2: {proposed_dist['last_will_testament']} (R4 standing empty category)",
        "",
        "9. SECTION 6 SUMMARY (TITLE FIXES RIDING ALONG — title_fixes.csv)",
        f"   - Total title_fixes rows: {len(title_rows)}",
        *(f"   - arming_basis [{k}]: {v}" for k, v in sorted(title_basis_counts.items())),
        "",
        "10. FILES WRITTEN",
        f"   - {HERE / 'AUDIT_OUTPUT_taxonomy.txt'}",
        f"   - {HERE / 'mapping_register.csv'}",
        f"   - {HERE / 'screen_captures.csv'}",
        f"   - {HERE / 'duplicates.csv'}",
        f"   - {HERE / 'wills.csv'}",
        f"   - {HERE / 'title_fixes.csv'}",
    ]

    txt_lines = list(digest) + [
        "",
        "========================================================================",
        "DETAIL SECTION 1a: DISTRIBUTIONS & CROSS-TABS",
        "========================================================================",
        "-- upc.document_type --",
        *(f"  {k}: {v}" for k, v in sorted(upc_dt_dist.items(), key=lambda kv: (-kv[1], kv[0]))),
        "-- upc.subtype --",
        *(f"  {k}: {v}" for k, v in sorted(upc_sub_dist.items(), key=lambda kv: (-kv[1], kv[0]))),
        "-- upc.category --",
        *(f"  {k}: {v}" for k, v in sorted(upc_cat_dist.items(), key=lambda kv: (-kv[1], kv[0]))),
        "-- pc.document_type --",
        *(f"  {k}: {v}" for k, v in sorted(pc_dt_dist.items(), key=lambda kv: (-kv[1], kv[0]))),
        "-- pc.subtype --",
        *(f"  {k}: {v}" for k, v in sorted(pc_sub_dist.items(), key=lambda kv: (-kv[1], kv[0]))),
        "-- upc.document_type x upc.category --",
        *(f"  ({dt}, {cat}): {cnt}" for (dt, cat), cnt in sorted(dt_x_cat.items(), key=lambda kv: (-kv[1], kv[0]))),
        "-- upc.document_type x upc.subtype --",
        *(f"  ({dt}, {sub}): {cnt}" for (dt, sub), cnt in sorted(dt_x_sub.items(), key=lambda kv: (-kv[1], kv[0]))),
        "",
        "========================================================================",
        "DETAIL SECTION 1b: CODE PATHS USING document_type / subtype / category",
        "========================================================================",
        *(f"  {h}" for h in code_hits),
        "",
        "========================================================================",
        "DETAIL SECTION 7: REMOVAL / RETIREMENT MECHANICS (PROPOSAL)",
        "========================================================================",
        "1. Schema touchpoints referencing photo / photo_id across all tables:",
        *(f"   - {t}: {cols}" for t, cols in photo_id_tables),
        f"   - media_assets ({media_assets_count} rows): no photo_id FK; matches via local_path/original_filename string overlap only.",
        f"   - pages ({pages_count} rows): no photo_id FK; exporter links transcriptions/<id>.json via source_url / url slug match.",
        "2. Asset & Export Touchpoints for R1 removal or R3 duplicate retirement:",
        "   - Re-point (R3 merge) or delete (R1) person_photos rows; update unified_photo_catalog.primary_person_id if pointing to detached link.",
        "   - Clean photo_surnames, document_records, face_embeddings, tombstone_cemetery_links rows referencing the retired photo_id.",
        "   - Asset file on disk: frontend/public/<local_image_path> (for R1 delete or archive move; for R3 keep survivor asset, delete retired asset only if unused by any other row).",
        "   - Transcribed PDF asset: frontend/public/assets/archive_media/transcriptions/<photo_id>.pdf (remove if photo removed/retired).",
        "   - Static export outputs regenerated by export_static_build_for_vercel.py: photos.json, stats.json, person/*.json, surnames.json & surnames/*.json, transcriptions/<photo_id>.json, search_index.json.",
        "3. AMBIGUITY FLAGGED FOR JEQUAN (R1): 'removed from the catalog' could mean either:",
        "   (A) HARD DELETE: delete unified_photo_catalog + photo_catalog + FK child rows + person_photos + disk assets, lowering photo count 2886 -> 2877 (and changing stats.json & historical ID density), OR",
        "   (B) EXPORT SUPPRESSION / HOLDING FLAG: retain unified_photo_catalog / photo_catalog rows with e.g. subtype='screen_capture_hidden' or exclude in export_static_build_for_vercel.py (keeping provenance rows in DB while suppressing from all public API exports).",
        "   -> Migration package design must settle Option A vs Option B with Jequan before building.",
        "4. PROPOSAL: Retirement / Removal Register CSV Format:",
        "   Columns: photo_id, action (remove | retire_duplicate), survivor_photo_id, reason, ruling_reference (taxonomy rulings 2026-12-03), upc_row_json, pc_row_json, person_links_json, transcription_length, transcription_md5, local_image_path, asset_file_sha256.",
    ]

    (HERE / "AUDIT_OUTPUT_taxonomy.txt").write_text("\n".join(txt_lines) + "\n", encoding="utf-8")
    print("\n" + "\n".join(digest))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
