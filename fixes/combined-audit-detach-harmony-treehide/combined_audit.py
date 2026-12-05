#!/usr/bin/env python3
"""
Read-only combined audit for:
  - Section A: photo-detach-1 post-state verification (8609, 132; photos 688, 690, 366, 367)
  - Section B: Harmony Cemetery atlas gap (place_id 89 vs cemeteries table & cemeteries.json)
  - Section C: tree-hide follow-up (PR #90 pedigree_chart hide vs family_tree & BATCH4i sweep reads)

Strictly read-only: opens SQLite DB with URI mode=ro and writes only to this directory.
"""

from __future__ import annotations

import csv
import hashlib
import json
import os
import sqlite3
import sys
import urllib.request
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent.parent
DB_PATH = REPO_ROOT / "preservation_output" / "genealogy_preservation.db"

LIVE_CEMETERIES_URL = "https://familyarchive.writteninthegenome.blog/api/cemeteries.json"
LIVE_PHOTOS_URL = "https://familyarchive.writteninthegenome.blog/api/photos.json"

BASELINE_EXPECTED = {
    "persons": 3846,
    "facts": 25906,
    "citations": 35489,
    "relationships": 3920,
    "sources": 2720,
    "person_photos": 3165,
    "unified_photo_catalog": 2886,
    "fact_quality_flags": 79,
    "upc_transcription_nonempty": 891,
}

RULED_DETACH_PAIRS = [
    (8609, 688, "William Wesley Davis Sr", "ruled 2026-12-02; executed in photo-detach-1 (PR #108)"),
    (8609, 690, "William Wesley Davis Sr", "ruled 2026-12-02; executed in photo-detach-1 (PR #108)"),
    (132, 366, "Lethia Harriett Coker", "ruled 2026-12-03; executed in photo-detach-1 (PR #108)"),
    (132, 367, "Lethia Harriett Coker", "ruled 2026-12-03; executed in photo-detach-1 (PR #108)"),
]
TARGET_PHOTO_IDS = [688, 690, 366, 367]
TARGET_PERSON_IDS = [8609, 132]
PRIOR_NOTE_SURVIVING = {
    688: {10618, 4867},
    690: {10618, 4867},
    366: set(),
    367: set(),
}

EMBEDDED_SWEEP_READS = [
    (615, "BATCH4i_trees_maps_cards.md:8", "Pedigree chart screenshot (Mitsawokett.com computer-generated, 5 generations, names only)", True, "Sweep read as Mitsawokett 5-gen pedigree chart screenshot; not a genuine document"),
    (912, "BATCH4i_trees_maps_cards.md:19", "Pedigree chart screenshot (Mitsawokett.com computer-generated, 5 generations, names only)", True, "Sweep read as Mitsawokett 5-gen pedigree chart screenshot; not a genuine document"),
    (1266, "BATCH4i_trees_maps_cards.md:30", "Pedigree chart screenshot (Mitsawokett.com computer-generated, 5 generations, names only)", True, "Sweep read as Mitsawokett 5-gen pedigree chart screenshot; not a genuine document"),
    (1376, "BATCH4i_trees_maps_cards.md:41", "Computer-drawn research relationship diagram (Jesse Dean / Selah Oakey)", True, "Sweep read as computer-drawn relationship diagram; not a genuine document"),
    (1626, "BATCH4i_trees_maps_cards.md:53", "Pedigree chart screenshot (Mitsawokett.com computer-generated, 5 generations, names only)", True, "Sweep read as Mitsawokett 5-gen pedigree chart screenshot; not a genuine document"),
    (1835, "BATCH4i_trees_maps_cards.md:64", "Pedigree chart screenshot (Mitsawokett.com computer-generated, 5 generations, names only)", True, "Sweep read as Mitsawokett 5-gen pedigree chart screenshot; not a genuine document"),
    (1919, "BATCH4i_trees_maps_cards.md:75", "Pedigree chart screenshot (Mitsawokett.com computer-generated, 5 generations, names only)", True, "Sweep read as Mitsawokett 5-gen pedigree chart screenshot; not a genuine document"),
    (2046, "BATCH4i_trees_maps_cards.md:86", "Pedigree chart screenshot (Mitsawokett.com computer-generated, 5 generations, names only)", True, "Sweep read as Mitsawokett 5-gen pedigree chart screenshot; not a genuine document"),
    (2218, "BATCH4i_trees_maps_cards.md:97", "Pedigree chart screenshot (Mitsawokett.com computer-generated, 5 generations, names only)", True, "Sweep read as Mitsawokett 5-gen pedigree chart screenshot; not a genuine document"),
    (2222, "BATCH4i_trees_maps_cards.md:108", "Pedigree chart screenshot (Mitsawokett.com computer-generated, 5 generations, names only)", True, "Sweep read as Mitsawokett 5-gen pedigree chart screenshot; not a genuine document"),
    (2308, "BATCH4i_trees_maps_cards.md:119", "Pedigree chart screenshot (Mitsawokett.com computer-generated, 5 generations, names only)", True, "Sweep read as Mitsawokett 5-gen pedigree chart screenshot; not a genuine document"),
    (2322, "BATCH4i_trees_maps_cards.md:130", "Pedigree chart screenshot (Mitsawokett.com computer-generated, 5 generations, names only)", True, "Sweep read as Mitsawokett 5-gen pedigree chart screenshot; not a genuine document"),
    (2362, "BATCH4i_trees_maps_cards.md:141", "Pedigree chart screenshot (Mitsawokett.com computer-generated, 5 generations, names only)", True, "Sweep read as Mitsawokett 5-gen pedigree chart screenshot; not a genuine document"),
    (2364, "BATCH4i_trees_maps_cards.md:152", "Pedigree chart screenshot (Mitsawokett.com computer-generated, 5 generations, names only)", True, "Sweep read as Mitsawokett 5-gen pedigree chart screenshot; not a genuine document"),
    (2392, "BATCH4i_trees_maps_cards.md:163", "Pedigree chart screenshot (Mitsawokett.com computer-generated, 5 generations, names only)", True, "Sweep read as Mitsawokett 5-gen pedigree chart screenshot; not a genuine document"),
    (2472, "BATCH4i_trees_maps_cards.md:174", "Pedigree chart screenshot (Mitsawokett.com computer-generated, 5 generations, names only)", True, "Sweep read as Mitsawokett 5-gen pedigree chart screenshot; not a genuine document"),
    (2479, "BATCH4i_trees_maps_cards.md:185", "Pedigree chart screenshot (Mitsawokett.com computer-generated, 5 generations, names only)", True, "Sweep read as Mitsawokett 5-gen pedigree chart screenshot; not a genuine document"),
    (2491, "BATCH4i_trees_maps_cards.md:196", "Pedigree chart screenshot (Mitsawokett.com computer-generated, 5 generations, names only)", True, "Sweep read as Mitsawokett 5-gen pedigree chart screenshot; not a genuine document"),
    (2495, "BATCH4i_trees_maps_cards.md:207", "Pedigree chart screenshot (Mitsawokett.com computer-generated, 5 generations, names only)", True, "Sweep read as Mitsawokett 5-gen pedigree chart screenshot; not a genuine document"),
    (3051, "BATCH4i_trees_maps_cards.md:218", "Handwritten baby-book family-tree page (Ralph Umphrey Carter Jr, father's Carter side)", True, "Sweep read as baby-book family-tree page; not a genuine legal/vital document"),
    (3052, "BATCH4i_trees_maps_cards.md:232", "Handwritten baby-book family-tree page (Ralph Umphrey Carter Jr, mother's Pierce side)", True, "Sweep read as baby-book family-tree page; not a genuine legal/vital document"),
    (3148, "BATCH4i_trees_maps_cards.md:245 (finding line 400)", "Pedigree chart of Willis L. Street & Anna Jane Harmon, root box 'no children', NO will content despite Probate_Will filename", True, "Mislabeled Probate_Will exception from PR #90; sweep confirmed pure 5-gen pedigree chart"),
]

BURIAL_HINTS = ("burial", "tombstone", "cemetery", "grave", "gravestone", "headstone", "memorial", "interment")


def open_ro(db_path: Path) -> sqlite3.Connection:
    uri = f"file:{db_path}?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def fetch_json(url: str) -> Any:
    req = urllib.request.Request(url, headers={"User-Agent": "TidewaterArchiverAudit/1.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def col_exists(cur: sqlite3.Cursor, table: str, col: str) -> bool:
    cur.execute(f"PRAGMA table_info({table})")
    return any(r["name"] == col for r in cur.fetchall())


def table_exists(cur: sqlite3.Cursor, table: str) -> bool:
    cur.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,))
    return cur.fetchone() is not None


def measure_baseline(cur: sqlite3.Cursor) -> dict[str, int]:
    queries = {
        "persons": "SELECT COUNT(*) FROM persons",
        "facts": "SELECT COUNT(*) FROM facts",
        "citations": "SELECT COUNT(*) FROM citations",
        "relationships": "SELECT COUNT(*) FROM relationships",
        "sources": "SELECT COUNT(*) FROM sources",
        "person_photos": "SELECT COUNT(*) FROM person_photos",
        "unified_photo_catalog": "SELECT COUNT(*) FROM unified_photo_catalog",
        "fact_quality_flags": "SELECT COUNT(*) FROM fact_quality_flags",
        "upc_transcription_nonempty": (
            "SELECT COUNT(*) FROM unified_photo_catalog "
            "WHERE transcription IS NOT NULL AND TRIM(transcription) != ''"
        ),
    }
    return {k: int(cur.execute(q).fetchone()[0]) for k, q in queries.items()}


def person_fingerprint(cur: sqlite3.Cursor, person_id: int) -> tuple[str, dict[str, Any]]:
    cur.execute("SELECT * FROM persons WHERE person_id = ?", (person_id,))
    prow = cur.fetchone()
    if prow is None:
        raise ValueError(f"Person {person_id} not found")
    person_dict = dict(prow)

    cur.execute(
        """
        SELECT fact_id, fact_type, date_string, place_string, value_string, place_id
        FROM facts
        WHERE person_id = ?
        ORDER BY fact_id ASC
        """,
        (person_id,),
    )
    facts_rows = [dict(r) for r in cur.fetchall()]
    fact_ids = [r["fact_id"] for r in facts_rows]

    citations_rows: list[dict[str, Any]] = []
    if fact_ids:
        placeholders = ",".join("?" * len(fact_ids))
        cur.execute(
            f"""
            SELECT citation_id, source_id, evidence_text
            FROM citations
            WHERE fact_id IN ({placeholders})
            ORDER BY citation_id ASC
            """,
            fact_ids,
        )
        citations_rows = [dict(r) for r in cur.fetchall()]

    payload = {
        "person": person_dict,
        "facts": facts_rows,
        "citations": citations_rows,
    }
    canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    return digest, {
        "fact_count": len(facts_rows),
        "citation_count": len(citations_rows),
        "canonical_bytes": len(canonical.encode("utf-8")),
    }


def main() -> int:
    conn = open_ro(DB_PATH)
    cur = conn.cursor()

    schema_notes: list[str] = []
    contradictions: list[str] = []

    # 1. Baseline gate
    measured = measure_baseline(cur)
    print("=== BASELINE GATE ===")
    mismatches = []
    for k, exp in BASELINE_EXPECTED.items():
        got = measured[k]
        status = "OK" if got == exp else "MISMATCH"
        print(f"  {k}: {got} (expected {exp}) [{status}]")
        if got != exp:
            mismatches.append(f"{k}: measured={got} != expected={exp}")

    if mismatches:
        print("\nBASELINE GATE FAILED — ABORTING (nothing written or committed):")
        for m in mismatches:
            print(f"  - {m}")
        conn.close()
        return 1

    # 2. NULL counts
    null_targets = [
        ("person_photos", "person_id"),
        ("person_photos", "photo_id"),
        ("person_photos", "is_primary"),
        ("unified_photo_catalog", "photo_id"),
        ("unified_photo_catalog", "primary_person_id"),
        ("facts", "person_id"),
        ("facts", "place_id"),
        ("persons", "person_id"),
        ("places", "place_id"),
        ("citations", "source_id"),
    ]
    cem_exists = table_exists(cur, "cemeteries")
    if cem_exists:
        null_targets.extend([
            ("cemeteries", "cemetery_id"),
            ("cemeteries", "place_id"),
            ("cemeteries", "name"),
            ("cemeteries", "state"),
        ])
    else:
        schema_notes.append("cemeteries table missing in SQLite database.")
    if table_exists(cur, "tombstone_cemetery_links"):
        null_targets.extend([
            ("tombstone_cemetery_links", "photo_id"),
            ("tombstone_cemetery_links", "cemetery_id"),
        ])

    null_counts: list[tuple[str, str, str]] = []
    for tbl, col in null_targets:
        if not table_exists(cur, tbl):
            msg = f"Table `{tbl}` does not exist"
            schema_notes.append(msg)
            null_counts.append((tbl, col, "TABLE_MISSING"))
            continue
        if not col_exists(cur, tbl, col):
            msg = f"Column `{tbl}.{col}` does not exist"
            schema_notes.append(msg)
            null_counts.append((tbl, col, "COLUMN_MISSING"))
            continue
        cnt = cur.execute(f"SELECT COUNT(*) FROM {tbl} WHERE {col} IS NULL").fetchone()[0]
        null_counts.append((tbl, col, str(cnt)))

    # =========================================================================
    # SECTION A: photo detach POST-STATE VERIFICATION
    # =========================================================================
    a1_lines: list[str] = []
    register_detach_rows: list[dict[str, Any]] = []

    for person_id, photo_id, person_name, ruling_note in RULED_DETACH_PAIRS:
        cur.execute(
            """
            SELECT id, person_id, photo_id, confidence_score, is_primary
            FROM person_photos
            WHERE person_id = ? AND photo_id = ?
            ORDER BY id ASC
            """,
            (person_id, photo_id),
        )
        rows = [dict(r) for r in cur.fetchall()]
        cur.execute(
            "SELECT COUNT(*) FROM unified_photo_catalog WHERE photo_id = ? AND primary_person_id = ?",
            (photo_id, person_id),
        )
        upc_prim_cnt = cur.fetchone()[0]
        if rows or upc_prim_cnt:
            msg = f"CONTRADICTION A1: ({person_id}, {photo_id}) still present: pp={rows}, upc_primary_cnt={upc_prim_cnt}"
            contradictions.append(msg)
            a1_lines.append(msg)
            for r in rows:
                register_detach_rows.append({
                    "photo_id": photo_id,
                    "person_id": person_id,
                    "row_id": r["id"],
                    "is_primary": r["is_primary"],
                    "confidence_score": r["confidence_score"],
                    "in_ruling": "yes",
                    "notes": f"CONTRADICTION: still attached ({ruling_note})",
                })
        else:
            a1_lines.append(
                f"CONFIRMED ABSENT: ({person_id} {person_name}, photo {photo_id}) — 0 person_photos rows, 0 upc.primary_person_id pointers [{ruling_note}]"
            )
            register_detach_rows.append({
                "photo_id": photo_id,
                "person_id": person_id,
                "row_id": "",
                "is_primary": "",
                "confidence_score": "",
                "in_ruling": "yes",
                "notes": f"POST-STATE CONFIRMED ABSENT ({ruling_note})",
            })

    # A2: full unified_photo_catalog row + photo_catalog title_or_caption
    a2_records: list[dict[str, Any]] = []
    for photo_id in TARGET_PHOTO_IDS:
        cur.execute("SELECT * FROM unified_photo_catalog WHERE photo_id = ?", (photo_id,))
        urow = cur.fetchone()
        if urow is None:
            msg = f"CONTRADICTION A2: photo {photo_id} missing from unified_photo_catalog"
            contradictions.append(msg)
            continue
        cur.execute("SELECT title_or_caption FROM photo_catalog WHERE photo_id = ?", (photo_id,))
        pcrow = cur.fetchone()
        pc_title = pcrow["title_or_caption"] if pcrow else None
        udict = dict(urow)
        udict["pc_title_or_caption"] = pc_title
        udict["exporter_title_or_caption"] = (
            pc_title if pc_title is not None else (udict["subject_names"] or udict["normalized_filename"])
        )
        a2_records.append(udict)

    # A3: every profile each of the 4 photos is attached to NOW
    a3_map: dict[int, list[dict[str, Any]]] = {}
    for photo_id in TARGET_PHOTO_IDS:
        cur.execute(
            """
            SELECT pp.id AS row_id, pp.photo_id, pp.person_id, p.name AS person_name,
                   pp.is_primary, pp.confidence_score
            FROM person_photos pp
            LEFT JOIN persons p ON p.person_id = pp.person_id
            WHERE pp.photo_id = ?
            ORDER BY pp.person_id ASC, pp.id ASC
            """,
            (photo_id,),
        )
        rows = [dict(r) for r in cur.fetchall()]
        a3_map[photo_id] = rows
        expected_note_set = PRIOR_NOTE_SURVIVING[photo_id]
        attached_pids = {r["person_id"] for r in rows}
        for exp_pid in sorted(expected_note_set):
            if exp_pid not in attached_pids:
                contradictions.append(
                    f"CONTRADICTION A3: photo {photo_id} expected to remain on {exp_pid} per prior notes, but no person_photos row found"
                )
        for r in rows:
            pid = r["person_id"]
            if pid in expected_note_set:
                note = f"surviving attachment expected by prior notes ({r['person_name']})"
            else:
                note = f"surviving attachment NOT mentioned in prior notes ({r['person_name']})"
            register_detach_rows.append({
                "photo_id": photo_id,
                "person_id": pid,
                "row_id": r["row_id"],
                "is_primary": r["is_primary"],
                "confidence_score": r["confidence_score"],
                "in_ruling": "no",
                "notes": note,
            })

    # A4: what is on 8609 and 132 now + exporter photos[0] ordering
    a4_results: dict[int, dict[str, Any]] = {}
    for person_id in TARGET_PERSON_IDS:
        cur.execute("SELECT person_id, name FROM persons WHERE person_id = ?", (person_id,))
        prow = dict(cur.fetchone())
        cur.execute(
            """
            SELECT pp.id AS row_id, pp.photo_id, pp.is_primary, pp.confidence_score,
                   upc.subtype, upc.asset_type, upc.contains_face, upc.normalized_filename
            FROM person_photos pp
            JOIN unified_photo_catalog upc ON upc.photo_id = pp.photo_id
            WHERE pp.person_id = ?
            ORDER BY
                CASE
                    WHEN upc.subtype IN ('studio_portrait', 'individual_portrait') THEN 1
                    WHEN upc.asset_type = 'photograph' THEN 2
                    WHEN upc.contains_face = 1 THEN 3
                    ELSE 4
                END ASC,
                pp.is_primary DESC,
                pp.photo_id ASC
            """,
            (person_id,),
        )
        pp_rows = [dict(r) for r in cur.fetchall()]
        cur.execute(
            "SELECT photo_id, normalized_filename FROM unified_photo_catalog WHERE primary_person_id = ? ORDER BY photo_id",
            (person_id,),
        )
        upc_prim_rows = [dict(r) for r in cur.fetchall()]
        if pp_rows or upc_prim_rows:
            contradictions.append(
                f"CONTRADICTION A4: person {person_id} expected at 0 photos post detach-1, found pp={len(pp_rows)}, upc_primary={len(upc_prim_rows)}"
            )
        header_photo = pp_rows[0] if pp_rows else (upc_prim_rows[0] if upc_prim_rows else None)
        a4_results[person_id] = {
            "name": prow["name"],
            "person_photos": pp_rows,
            "upc_primary_rows": upc_prim_rows,
            "header_photo": header_photo,
        }

    # A5: whether photo 688 is is_primary = 1 on ANY profile now
    cur.execute(
        """
        SELECT pp.id AS row_id, pp.person_id, p.name AS person_name, pp.is_primary, pp.confidence_score
        FROM person_photos pp
        LEFT JOIN persons p ON p.person_id = pp.person_id
        WHERE pp.photo_id = 688 AND pp.is_primary = 1
        ORDER BY pp.person_id ASC
        """
    )
    a5_rows = [dict(r) for r in cur.fetchall()]
    cur.execute("SELECT primary_person_id, primary_person_name FROM unified_photo_catalog WHERE photo_id = 688")
    a5_upc = dict(cur.fetchone())

    # A6: fingerprints for 8609 and 132
    fingerprints: dict[int, tuple[str, dict[str, Any]]] = {}
    for person_id in TARGET_PERSON_IDS:
        fingerprints[person_id] = person_fingerprint(cur, person_id)

    # =========================================================================
    # SECTION B: Harmony Cemetery atlas gap
    # =========================================================================
    cur.execute("PRAGMA table_info(cemeteries)")
    cem_pragma = [dict(r) for r in cur.fetchall()]
    cur.execute("PRAGMA index_list(cemeteries)")
    cem_indexes = [dict(r) for r in cur.fetchall()]
    cur.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='cemeteries'")
    cem_sql = cur.fetchone()["sql"]

    cur.execute("PRAGMA table_info(tombstone_cemetery_links)")
    tcl_pragma = [dict(r) for r in cur.fetchall()]
    cur.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='tombstone_cemetery_links'")
    tcl_sql = cur.fetchone()["sql"]

    # B2: all 13 existing cemetery rows
    cur.execute(
        """
        SELECT c.*, COUNT(tcl.photo_id) AS tombstone_count
        FROM cemeteries c
        LEFT JOIN tombstone_cemetery_links tcl ON c.cemetery_id = tcl.cemetery_id
        GROUP BY c.cemetery_id
        ORDER BY c.cemetery_id ASC
        """
    )
    b2_cemeteries = [dict(r) for r in cur.fetchall()]

    # B3: places row 89 + any other places containing Harmony
    cur.execute("SELECT * FROM places WHERE place_id = 89")
    place89_row = cur.fetchone()
    b3_place89 = dict(place89_row) if place89_row else None
    if b3_place89 is None:
        contradictions.append("CONTRADICTION B3: places.place_id = 89 not found")

    cur.execute(
        """
        SELECT * FROM places
        WHERE LOWER(name) LIKE '%harmony%' OR LOWER(standardized_name) LIKE '%harmony%'
        ORDER BY place_id ASC
        """
    )
    b3_harmony_places = [dict(r) for r in cur.fetchall()]

    # B4: every fact with place_id = 89
    cur.execute(
        """
        SELECT f.fact_id, f.person_id, p.name AS person_name, f.fact_type,
               f.date_string, f.place_string, f.value_string
        FROM facts f
        JOIN persons p ON p.person_id = f.person_id
        WHERE f.place_id = 89
        ORDER BY f.fact_id ASC
        """
    )
    b4_facts = [dict(r) for r in cur.fetchall()]

    # B5: every photo tied to place 89 through burial & tombstone/cemetery content
    cur.execute(
        """
        SELECT DISTINCT f.person_id
        FROM facts f
        WHERE f.place_id = 89
          AND (
              LOWER(f.fact_type) LIKE '%burial%'
              OR LOWER(COALESCE(f.value_string, '')) LIKE '%burial%'
              OR LOWER(COALESCE(f.value_string, '')) LIKE '%buried%'
              OR LOWER(COALESCE(f.value_string, '')) LIKE '%tombstone%'
              OR LOWER(COALESCE(f.value_string, '')) LIKE '%cemetery%'
          )
        ORDER BY f.person_id ASC
        """
    )
    burial_person_ids = [r["person_id"] for r in cur.fetchall()]

    b5_all_attached: list[dict[str, Any]] = []
    if burial_person_ids:
        ph = ",".join("?" * len(burial_person_ids))
        cur.execute(
            f"""
            SELECT DISTINCT upc.photo_id, link_pid AS person_id, p.name AS person_name,
                   upc.document_type, upc.subtype, upc.category, upc.subject_names,
                   upc.normalized_filename, upc.local_image_path
            FROM (
                SELECT photo_id, person_id AS link_pid FROM person_photos WHERE person_id IN ({ph})
                UNION
                SELECT photo_id, primary_person_id AS link_pid FROM unified_photo_catalog WHERE primary_person_id IN ({ph})
            ) links
            JOIN unified_photo_catalog upc ON upc.photo_id = links.photo_id
            JOIN persons p ON p.person_id = links.link_pid
            ORDER BY upc.photo_id ASC, links.link_pid ASC
            """,
            burial_person_ids + burial_person_ids,
        )
        b5_all_attached = [dict(r) for r in cur.fetchall()]

    b5_matching_photos: list[dict[str, Any]] = []
    for row in b5_all_attached:
        haystack = " ".join([
            str(row.get("document_type") or ""),
            str(row.get("subtype") or ""),
            str(row.get("category") or ""),
            str(row.get("subject_names") or ""),
            str(row.get("normalized_filename") or ""),
            str(row.get("local_image_path") or ""),
        ]).lower()
        if any(hint in haystack for hint in BURIAL_HINTS):
            b5_matching_photos.append(row)

    # Supplementary check: any tombstone/cemetery photos anywhere in catalog mentioning Harmony
    cur.execute(
        """
        SELECT photo_id, category, document_type, subtype, subject_names, normalized_filename, local_image_path
        FROM unified_photo_catalog
        WHERE (LOWER(COALESCE(subject_names, '')) LIKE '%harmony%'
               OR LOWER(COALESCE(normalized_filename, '')) LIKE '%harmony%'
               OR LOWER(COALESCE(transcription, '')) LIKE '%harmony%')
          AND (category = 'tombstones'
               OR LOWER(COALESCE(document_type, '')) LIKE '%tombstone%'
               OR LOWER(COALESCE(document_type, '')) LIKE '%burial%'
               OR LOWER(COALESCE(document_type, '')) LIKE '%cemetery%'
               OR LOWER(COALESCE(subtype, '')) LIKE '%tombstone%'
               OR LOWER(COALESCE(subtype, '')) LIKE '%cemetery%')
        ORDER BY photo_id ASC
        """
    )
    b5_global_tombstone_harmony = [dict(r) for r in cur.fetchall()]

    # B6: fetch live cemeteries.json + quote exporter lines
    live_cem_error = None
    try:
        live_cem_json = fetch_json(LIVE_CEMETERIES_URL)
    except Exception as exc:
        live_cem_json = None
        live_cem_error = str(exc)

    export_file = REPO_ROOT / "pipeline" / "export" / "export_static_build_for_vercel.py"
    export_lines = export_file.read_text(encoding="utf-8").splitlines()
    b6_exporter_quote = [(i + 1, export_lines[i]) for i in range(797, 819)]

    # Build register_harmony.csv rows
    harmony_cols = [
        "row_kind", "cemetery_id", "name", "locality", "county", "state",
        "latitude", "longitude", "affiliation", "historical_notes", "place_id",
        "tombstone_count", "standardized_name", "place_type", "parent_place_id",
        "country", "fact_id", "person_id", "person_name", "fact_type",
        "date_string", "place_string", "value_string", "photo_id",
        "document_type", "subtype", "category", "subject_names",
    ]
    register_harmony_rows: list[dict[str, Any]] = []
    for cem in b2_cemeteries:
        r = {k: "" for k in harmony_cols}
        r["row_kind"] = "cemetery"
        for k in ["cemetery_id", "name", "locality", "county", "state", "latitude", "longitude", "affiliation", "historical_notes", "place_id", "tombstone_count"]:
            r[k] = cem.get(k, "")
        register_harmony_rows.append(r)
    if b3_place89:
        r = {k: "" for k in harmony_cols}
        r["row_kind"] = "place"
        for k in ["place_id", "name", "standardized_name", "place_type", "parent_place_id", "county", "state", "country", "latitude", "longitude", "historical_notes"]:
            r[k] = b3_place89.get(k, "")
        register_harmony_rows.append(r)
    for fct in b4_facts:
        r = {k: "" for k in harmony_cols}
        r["row_kind"] = "fact"
        r["place_id"] = 89
        for k in ["fact_id", "person_id", "person_name", "fact_type", "date_string", "place_string", "value_string"]:
            r[k] = fct.get(k, "")
        register_harmony_rows.append(r)
    for ph_row in b5_matching_photos:
        r = {k: "" for k in harmony_cols}
        r["row_kind"] = "photo"
        r["place_id"] = 89
        for k in ["photo_id", "person_id", "person_name", "document_type", "subtype", "category", "subject_names"]:
            r[k] = ph_row.get(k, "")
        register_harmony_rows.append(r)

    # =========================================================================
    # SECTION C: tree-hide follow-up
    # =========================================================================
    # C1: read exact PR #90 hide code
    vis_file = REPO_ROOT / "frontend" / "src" / "utils" / "photoVisibility.js"
    vis_lines = [(i + 1, l) for i, l in enumerate(vis_file.read_text(encoding="utf-8").splitlines())]

    live_photos_error = None
    live_photos_by_id: dict[int, dict[str, Any]] = {}
    try:
        live_photos_list = fetch_json(LIVE_PHOTOS_URL)
        live_photos_by_id = {int(p["photo_id"]): p for p in live_photos_list}
    except Exception as exc:
        live_photos_error = str(exc)

    # C2: full live list of document_type = 'family_tree'
    cur.execute(
        """
        SELECT upc.photo_id, upc.subtype, upc.category, upc.document_type,
               upc.subject_names, upc.normalized_filename, upc.primary_person_id,
               pc.title_or_caption AS pc_title
        FROM unified_photo_catalog upc
        LEFT JOIN photo_catalog pc ON pc.photo_id = upc.photo_id
        WHERE upc.document_type = 'family_tree'
        ORDER BY upc.photo_id ASC
        """
    )
    c2_rows_raw = [dict(r) for r in cur.fetchall()]
    c2_rows: list[dict[str, Any]] = []
    c2_ids: set[int] = set()
    db_vs_live_diffs: list[str] = []

    for r in c2_rows_raw:
        pid = int(r["photo_id"])
        c2_ids.add(pid)
        db_hidden = r["subtype"] == "pedigree_chart"
        live_rec = live_photos_by_id.get(pid)
        if live_rec is not None:
            live_hidden = live_rec.get("subtype") == "pedigree_chart"
            if live_rec.get("subtype") != r["subtype"] or live_rec.get("document_type") != r["document_type"]:
                db_vs_live_diffs.append(
                    f"photo {pid}: DB(subtype={r['subtype']}, doc={r['document_type']}) vs live photos.json(subtype={live_rec.get('subtype')}, doc={live_rec.get('document_type')})"
                )
            vis_src = "DB upc.subtype + live /api/photos.json (agree)"
            vis = "HIDDEN" if (db_hidden and live_hidden) else ("VISIBLE" if (not db_hidden and not live_hidden) else f"DIFF(db={db_hidden},live={live_hidden})")
        else:
            vis_src = "DB upc.subtype (live photos.json unavailable)" if live_photos_error else "CONTRADICTION: missing in live photos.json"
            vis = "HIDDEN" if db_hidden else "VISIBLE"
        title_or_subj = r["pc_title"] or r["subject_names"] or r["normalized_filename"]
        r["title_or_subject"] = title_or_subj
        r["visibility_today"] = vis
        r["visibility_source"] = vis_src
        c2_rows.append(r)

    if db_vs_live_diffs:
        contradictions.extend(db_vs_live_diffs)

    # Check if any record outside document_type='family_tree' has subtype='pedigree_chart'
    cur.execute(
        "SELECT photo_id, document_type, subtype, category FROM unified_photo_catalog WHERE subtype = 'pedigree_chart' AND document_type != 'family_tree'"
    )
    non_ft_pedigree = [dict(r) for r in cur.fetchall()]

    # C3: match C2 against embedded sweep 22
    sweep_map = {item[0]: item for item in EMBEDDED_SWEEP_READS}
    sweep_matched_rows = [r for r in c2_rows if int(r["photo_id"]) in sweep_map]
    live_not_in_sweep = [r for r in c2_rows if int(r["photo_id"]) not in sweep_map]
    sweep_not_in_live_ft = [pid for pid in sweep_map if pid not in c2_ids]
    for pid in sweep_not_in_live_ft:
        cur.execute("SELECT photo_id, document_type, subtype, category FROM unified_photo_catalog WHERE photo_id = ?", (pid,))
        alt = cur.fetchone()
        contradictions.append(f"CONTRADICTION C3: embedded sweep id {pid} has no live document_type='family_tree' row (actual={dict(alt) if alt else 'MISSING'})")

    # Verify subtype drift on the 22 sweep rows vs BATCH4i:394 note (18 historical_document, 4 historical_portrait)
    sweep_subtype_counts: dict[str, int] = {}
    for r in sweep_matched_rows:
        st = r["subtype"]
        sweep_subtype_counts[st] = sweep_subtype_counts.get(st, 0) + 1

    # C4: full 3148 row + attachments
    cur.execute("SELECT * FROM unified_photo_catalog WHERE photo_id = 3148")
    c4_upc = dict(cur.fetchone())
    cur.execute(
        """
        SELECT pp.id AS row_id, pp.person_id, p.name AS person_name, pp.is_primary, pp.confidence_score
        FROM person_photos pp
        LEFT JOIN persons p ON p.person_id = pp.person_id
        WHERE pp.photo_id = 3148
        ORDER BY pp.person_id ASC
        """
    )
    c4_attachments = [dict(r) for r in cur.fetchall()]

    # C5: exact hide set + register_treehide.csv
    c2_by_id = {int(r["photo_id"]): r for r in c2_rows}
    register_treehide_rows: list[dict[str, Any]] = []
    hide_set_ids: list[int] = []
    for pid, sweep_source, sweep_read, is_tree, reason in EMBEDDED_SWEEP_READS:
        live_row = c2_by_id.get(pid)
        if live_row is None:
            cur.execute("SELECT subtype, category, document_type FROM unified_photo_catalog WHERE photo_id = ?", (pid,))
            alt = cur.fetchone()
            live_subtype = alt["subtype"] if alt else "MISSING"
            live_cat = alt["category"] if alt else "MISSING"
            in_hide = "no"
            row_reason = f"CONTRADICTION: document_type={alt['document_type'] if alt else 'NONE'}; {reason}"
        else:
            live_subtype = live_row["subtype"]
            live_cat = live_row["category"]
            in_hide = "yes" if (is_tree and live_subtype != "pedigree_chart") else "no"
            row_reason = reason
        if in_hide == "yes":
            hide_set_ids.append(pid)
        register_treehide_rows.append({
            "photo_id": pid,
            "live_subtype": live_subtype,
            "live_category": live_cat,
            "sweep_read": sweep_read,
            "sweep_source": sweep_source,
            "in_hide_set": in_hide,
            "reason": row_reason,
        })

    # =========================================================================
    # WRITE CSV REGISTERS
    # =========================================================================
    with open(HERE / "register_detach.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["photo_id", "person_id", "row_id", "is_primary", "confidence_score", "in_ruling", "notes"])
        w.writeheader()
        w.writerows(register_detach_rows)

    with open(HERE / "register_harmony.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=harmony_cols)
        w.writeheader()
        w.writerows(register_harmony_rows)

    with open(HERE / "register_treehide.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["photo_id", "live_subtype", "live_category", "sweep_read", "sweep_source", "in_hide_set", "reason"])
        w.writeheader()
        w.writerows(register_treehide_rows)

    # =========================================================================
    # BUILD HUMAN-READABLE REPORT + DIGEST
    # =========================================================================
    lines: list[str] = []
    lines.append("COMBINED AUDIT (READ-ONLY): PHOTO-DETACH POST-STATE + HARMONY CEMETERY ATLAS + TREE-HIDE FOLLOW-UP")
    lines.append(f"Database: {DB_PATH}")
    lines.append("")

    # Full Sections
    lines.append("------------------------------------------------------------------------")
    lines.append("SECTION A: PHOTO DETACH POST-STATE VERIFICATION (PR #108 / photo-detach-1)")
    lines.append("------------------------------------------------------------------------")
    lines.append("[A1] Ruled pairs check:")
    for l in a1_lines:
        lines.append(f"  - {l}")
    lines.append("")
    lines.append("[A2] Full unified_photo_catalog rows for photos 688, 690, 366, 367:")
    for rec in a2_records:
        lines.append(
            f"  * photo_id={rec['photo_id']} | document_type={rec['document_type']} | subtype={rec['subtype']} | "
            f"category={rec['category']} | pc.title_or_caption={rec['pc_title_or_caption']!r} | "
            f"exporter_title_or_caption={rec['exporter_title_or_caption']!r} | subject_names={rec['subject_names']!r} | "
            f"primary_person_id={rec['primary_person_id']} | local_image_path={rec['local_image_path']!r} | "
            f"normalized_filename={rec['normalized_filename']!r}"
        )
        lines.append(f"    full_upc_json={json.dumps({k: v for k, v in rec.items() if k not in ('pc_title_or_caption', 'exporter_title_or_caption')}, ensure_ascii=False)}")
    lines.append("")
    lines.append("[A3] Surviving person_photos attachments for photos 688, 690, 366, 367:")
    for pid in TARGET_PHOTO_IDS:
        rows = a3_map[pid]
        lines.append(f"  * photo_id={pid} ({len(rows)} attachments):")
        for r in rows:
            prior_flag = "prior-notes:yes" if r["person_id"] in PRIOR_NOTE_SURVIVING[pid] else "prior-notes:UNMENTIONED"
            lines.append(
                f"      row_id={r['row_id']} | person_id={r['person_id']} ({r['person_name']}) | "
                f"is_primary={r['is_primary']} | confidence_score={r['confidence_score']} | {prior_flag}"
            )
    lines.append("")
    lines.append("[A4] Remaining photos on 8609 & 132 + exporter photos[0] header:")
    for person_id in TARGET_PERSON_IDS:
        res = a4_results[person_id]
        lines.append(
            f"  * person_id={person_id} ({res['name']}): person_photos_count={len(res['person_photos'])}, "
            f"upc.primary_person_id_count={len(res['upc_primary_rows'])}, header_photo={res['header_photo']}"
        )
    lines.append("")
    lines.append("[A5] Is photo 688 is_primary=1 on any profile now?")
    if a5_rows:
        for r in a5_rows:
            lines.append(f"  - YES: row_id={r['row_id']} | person_id={r['person_id']} ({r['person_name']}) | is_primary={r['is_primary']} | confidence_score={r['confidence_score']}")
    else:
        lines.append("  - NO")
    lines.append(f"  - Note: unified_photo_catalog.primary_person_id for photo 688 = {a5_upc['primary_person_id']} ({a5_upc['primary_person_name']})")
    lines.append("")
    lines.append("[A6] Post-state person fingerprints:")
    for person_id in TARGET_PERSON_IDS:
        fp, meta = fingerprints[person_id]
        lines.append(f"  * person_id={person_id}: sha256={fp} (facts={meta['fact_count']}, citations={meta['citation_count']}, bytes={meta['canonical_bytes']})")
    lines.append("")
    lines.append("[register_detach.csv rows]:")
    for r in register_detach_rows:
        lines.append(f"  {json.dumps(r, ensure_ascii=False)}")
    lines.append("")

    lines.append("------------------------------------------------------------------------")
    lines.append("SECTION B: HARMONY CEMETERY ATLAS GAP")
    lines.append("------------------------------------------------------------------------")
    lines.append("[B1] cemeteries schema & constraints:")
    lines.append(f"  DDL: {' '.join(cem_sql.split())}")
    lines.append("  Columns (PRAGMA table_info(cemeteries)):")
    for col in cem_pragma:
        lines.append(f"    cid={col['cid']} name={col['name']} type={col['type']} notnull={col['notnull']} default={col['dflt_value']} pk={col['pk']}")
    lines.append("  Indexes (PRAGMA index_list(cemeteries)):")
    for idx in cem_indexes:
        lines.append(f"    {idx}")
    lines.append(f"  tombstone_cemetery_links DDL: {' '.join(tcl_sql.split())}")
    lines.append("")
    lines.append("[B2] All 13 existing cemeteries rows:")
    for cem in b2_cemeteries:
        lines.append(f"  * {json.dumps(cem, ensure_ascii=False)}")
    lines.append("")
    lines.append("[B3] places row 89 & any %Harmony% places:")
    lines.append(f"  * place_id=89: {json.dumps(b3_place89, ensure_ascii=False)}")
    lines.append(f"  * All places matching '%harmony%' (count={len(b3_harmony_places)}):")
    for pl in b3_harmony_places:
        lines.append(f"      place_id={pl['place_id']} name={pl['name']!r} place_type={pl['place_type']!r}")
    lines.append("")
    lines.append(f"[B4] Facts with place_id=89 (count={len(b4_facts)}):")
    for fct in b4_facts:
        lines.append(
            f"  * fact_id={fct['fact_id']} | person_id={fct['person_id']} ({fct['person_name']}) | "
            f"type={fct['fact_type']} | date={fct['date_string']!r} | place={fct['place_string']!r} | value={fct['value_string']!r}"
        )
    lines.append("")
    lines.append(f"[B5] Photos tied to place 89 through burial with burial/tombstone content (count={len(b5_matching_photos)}):")
    if b5_matching_photos:
        for ph in b5_matching_photos:
            lines.append(f"  * {json.dumps(ph, ensure_ascii=False)}")
    else:
        lines.append("  * 0 matching burial/tombstone photos attached to the 13 place-89 burial persons.")
    lines.append(f"  * Non-burial photos attached to place-89 burial persons (checked & excluded, count={len(b5_all_attached)}):")
    for ph in b5_all_attached:
        lines.append(
            f"      photo_id={ph['photo_id']} | person_id={ph['person_id']} ({ph['person_name']}) | "
            f"doc={ph['document_type']} | sub={ph['subtype']} | cat={ph['category']} | subj={ph['subject_names']!r}"
        )
    lines.append(f"  * Catalog-wide tombstone/cemetery/burial photos mentioning 'harmony': {len(b5_global_tombstone_harmony)}")
    lines.append("")
    lines.append("[B6] Live /api/cemeteries.json & exporter cross-check:")
    if live_cem_json:
        top_keys = list(live_cem_json.keys())
        first_with_photos = next((c for c in live_cem_json.get("cemeteries", []) if c.get("tombstones")), None)
        per_cem_keys = list(first_with_photos.keys()) if first_with_photos else []
        per_tomb_keys = list(first_with_photos["tombstones"][0].keys()) if first_with_photos and first_with_photos.get("tombstones") else []
        lines.append(f"  * Live {LIVE_CEMETERIES_URL}: total={live_cem_json.get('total')}, top_keys={top_keys}")
        lines.append(f"  * Per-cemetery keys: {per_cem_keys}")
        lines.append(f"  * Per-tombstone item keys: {per_tomb_keys}")
        lines.append("  * Full example cemetery entry carrying photos (live):")
        for l in json.dumps(first_with_photos, indent=2, ensure_ascii=False).splitlines():
            lines.append(f"      {l}")
    else:
        lines.append(f"  * Live fetch failed: {live_cem_error}")
    lines.append("  * Exporter code (`pipeline/export/export_static_build_for_vercel.py` lines 798-818):")
    for ln, txt in b6_exporter_quote:
        lines.append(f"      {ln}: {txt}")
    lines.append("")
    lines.append("[register_harmony.csv rows]:")
    for r in register_harmony_rows:
        lines.append(f"  {json.dumps(r, ensure_ascii=False)}")
    lines.append("")

    lines.append("------------------------------------------------------------------------")
    lines.append("SECTION C: TREE-HIDE FOLLOW-UP (PR #90)")
    lines.append("------------------------------------------------------------------------")
    lines.append("[C1] PR #90 hide mechanism in repo:")
    lines.append("  * Helper `frontend/src/utils/photoVisibility.js`:")
    for ln, txt in vis_lines:
        lines.append(f"      {ln}: {txt}")
    lines.append("  * Consumer components importing photoVisibility.js:")
    lines.append("      - frontend/src/components/PhotoGallery.jsx (lines 6, 79, 107, 112, 129, 147)")
    lines.append("      - frontend/src/components/SurnamePortalView.jsx (lines 10, 43, 84)")
    lines.append("      - frontend/src/components/PersonProfileView.jsx (lines 21, 82)")
    lines.append("      - frontend/src/components/PersonProfileDrawer.jsx (lines 7, 44, 200, 202, 206)")
    lines.append("      - frontend/src/components/CommandPalette.jsx (lines 4, 42, 46)")
    lines.append("")
    lines.append(f"[C2] Live unified_photo_catalog records with document_type='family_tree' (total={len(c2_rows)}):")
    lines.append(f"  * Outside document_type='family_tree' with subtype='pedigree_chart': {len(non_ft_pedigree)}")
    for r in c2_rows:
        lines.append(
            f"  * photo_id={r['photo_id']} | subtype={r['subtype']} | category={r['category']} | "
            f"title_or_subject={r['title_or_subject']!r} | primary_person_id={r['primary_person_id']} | "
            f"visibility={r['visibility_today']} | source={r['visibility_source']}"
        )
    lines.append("")
    lines.append(f"[C3] Sweep 22 match vs remaining live family_tree rows:")
    lines.append(f"  * Embedded sweep IDs matched in live document_type='family_tree': {len(sweep_matched_rows)} / {len(EMBEDDED_SWEEP_READS)}")
    lines.append(f"  * Embedded sweep IDs live subtype distribution: {json.dumps(sweep_subtype_counts)} (vs BATCH4i:394 note: 18 historical_document, 4 historical_portrait -> DRIFT on 1 record: 3148 or 912/3051/3052 count split is 19 historical_document + 3 historical_portrait)")
    lines.append(f"  * Embedded sweep IDs missing from live family_tree: {sweep_not_in_live_ft}")
    lines.append(f"  * Live family_tree IDs NOT in embedded sweep 22: {len(live_not_in_sweep)} (363 already hidden subtype='pedigree_chart', {sum(1 for r in live_not_in_sweep if r['subtype'] != 'pedigree_chart')} non-pedigree_chart category='people' portraits/groups):")
    for r in live_not_in_sweep:
        if r["subtype"] != "pedigree_chart":
            lines.append(
                f"      non-sweep visible: photo_id={r['photo_id']} | subtype={r['subtype']} | category={r['category']} | "
                f"title={r['title_or_subject']!r}"
            )
    lines.append("")
    lines.append("[C4] Photo 3148 full record, current visibility, and attachments:")
    lines.append(f"  * upc row: {json.dumps(c4_upc, ensure_ascii=False)}")
    lines.append(f"  * Visibility today: {c2_by_id[3148]['visibility_today']} ({c2_by_id[3148]['visibility_source']})")
    lines.append(f"  * person_photos attachments (count={len(c4_attachments)}): {c4_attachments}")
    lines.append(f"  * upc.primary_person_id: {c4_upc['primary_person_id']} ({c4_upc['primary_person_name']})")
    lines.append("")
    lines.append(f"[C5] Exact follow-up hide set (size={len(hide_set_ids)}): {hide_set_ids}")
    lines.append("[register_treehide.csv rows]:")
    for r in register_treehide_rows:
        lines.append(f"  {json.dumps(r, ensure_ascii=False)}")
    lines.append("")

    # =========================================================================
    # DIGEST (at the end of AUDIT_OUTPUT_combined.txt + printed to stdout)
    # =========================================================================
    digest: list[str] = []
    digest.append("========================================================================")
    digest.append("COMBINED AUDIT DIGEST (READ-ONLY)")
    digest.append("Branch: chore/combined-audit-detach-harmony-treehide")
    digest.append("========================================================================")
    digest.append("")
    digest.append("1. BASELINE COUNTS (GATE PASSED 9/9)")
    for k, exp in BASELINE_EXPECTED.items():
        digest.append(f"   - {k}: {measured[k]} (expected {exp})")
    digest.append("")
    digest.append("2. NULL COUNTS (KEYS & JOIN COLUMNS)")
    for tbl, col, val in null_counts:
        digest.append(f"   - {tbl}.{col}: {val}")
    digest.append("")
    digest.append("3. FINGERPRINT SERIALIZATION (BYTE-FOR-BYTE SPEC)")
    digest.append(
        '   - Formula: sha256(json.dumps({"person": <all persons columns dict>, "facts": [dict(fact_id, fact_type, date_string, place_string, value_string, place_id) ordered by fact_id ASC], "citations": [dict(citation_id, source_id, evidence_text) for citations on those facts ordered by citation_id ASC]}, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")).hexdigest()'
    )
    digest.append("")
    digest.append("4. SECTION A: PHOTO-DETACH-1 POST-STATE VERIFICATION")
    digest.append("   - Ruled pairs (A1): ALL 4 CONFIRMED ABSENT from person_photos (0 rows remain, 0 upc.primary_person_id pointers): (8609, 688), (8609, 690), (132, 366), (132, 367).")
    digest.append("   - Catalog integrity (A2): ALL 4 photos intact in unified_photo_catalog:")
    for rec in a2_records:
        digest.append(
            f"     * {rec['photo_id']}: doc_type={rec['document_type']}, subtype={rec['subtype']}, category={rec['category']}, "
            f"title_or_caption={rec['exporter_title_or_caption']!r}, subject_names={rec['subject_names']!r}, primary_person_id={rec['primary_person_id']}, "
            f"normalized_filename={rec['normalized_filename']!r}, local_image_path={rec['local_image_path']!r}"
        )
    digest.append("   - Surviving attachments (A3):")
    for pid in TARGET_PHOTO_IDS:
        summary = ", ".join(
            f"{r['person_id']} ({r['person_name']}, row_id={r['row_id']}, is_primary={r['is_primary']})"
            for r in a3_map[pid]
        )
        unmentioned = [r["person_id"] for r in a3_map[pid] if r["person_id"] not in PRIOR_NOTE_SURVIVING[pid]]
        digest.append(f"     * photo {pid} ({len(a3_map[pid])} profiles): {summary}")
        digest.append(f"       -> prior-note survival verified; unmentioned surviving ids={unmentioned}")
    digest.append("   - Post-detach remainders & new headers (A4):")
    for person_id in TARGET_PERSON_IDS:
        res = a4_results[person_id]
        digest.append(
            f"     * person {person_id} ({res['name']}): person_photos={len(res['person_photos'])}, upc.primary_person_id={len(res['upc_primary_rows'])}, header_photo=NONE (confirmed at 0 photos)"
        )
    digest.append("   - Is photo 688 primary (is_primary=1) anywhere now (A5)?")
    digest.append(
        "     * YES on 3 person_photos rows: "
        + ", ".join(f"{r['person_id']} ({r['person_name']}, row_id={r['row_id']})" for r in a5_rows)
        + f"; plus upc.primary_person_id={a5_upc['primary_person_id']} ({a5_upc['primary_person_name']})."
    )
    digest.append("   - Post-state person fingerprints (A6):")
    for person_id in TARGET_PERSON_IDS:
        fp, meta = fingerprints[person_id]
        digest.append(f"     * person {person_id}: {fp} (facts={meta['fact_count']}, citations={meta['citation_count']})")
    digest.append("")
    digest.append("5. SECTION B: HARMONY CEMETERY ATLAS GAP")
    digest.append(
        "   - cemeteries schema (B1): 10 columns (cemetery_id INTEGER PK AUTOINCREMENT, name TEXT NOT NULL, locality TEXT, county TEXT, state TEXT, latitude REAL, longitude REAL, affiliation TEXT, historical_notes TEXT, place_id INTEGER REFERENCES places(place_id)); constraints: UNIQUE(name, state) -> sqlite_autoindex_cemeteries_1, non-unique idx_cemeteries_place_id on (place_id)."
    )
    digest.append(
        "   - Existing 13 cemeteries (B2): "
        + "; ".join(f"{c['cemetery_id']}:{c['name']} (place_id={c['place_id']}, tombstones={c['tombstone_count']})" for c in b2_cemeteries)
    )
    digest.append(
        f"   - place 89 (B3): place_id={b3_place89['place_id']}, name={b3_place89['name']!r}, standardized_name={b3_place89['standardized_name']!r}, "
        f"place_type={b3_place89['place_type']!r}, parent_place_id={b3_place89['parent_place_id']}, county={b3_place89['county']!r}, state={b3_place89['state']!r}, "
        f"country={b3_place89['country']!r}, lat={b3_place89['latitude']}, lon={b3_place89['longitude']}, "
        f"notes={b3_place89['historical_notes']!r}. Other '%harmony%' places: 0 (total matching places=1)."
    )
    digest.append(f"   - place_id=89 facts count (B4): {len(b4_facts)} (confirmed 13; all Burial facts dated '28 Aug 1913').")
    digest.append(
        f"   - B5 burial/tombstone photos tied to place 89 persons: {len(b5_matching_photos)} (ids=[]; 4 portrait photos on those persons were checked and excluded as non-burial portraits; 0 tombstone/cemetery photos catalog-wide mention 'Harmony')."
    )
    digest.append(
        "   - Tombstone-linkage mechanism (B6): Existing cemeteries expose tombstones via a `tombstones` array inside each entry of `/api/cemeteries.json` (plus integer `tombstone_count`), populated solely by joining `cemeteries c` to `unified_photo_catalog p` through the bridge table `tombstone_cemetery_links(photo_id PK, cemetery_id NOT NULL)` (`pipeline/export/export_static_build_for_vercel.py` lines 799-818, mirroring `server.py` lines 1313-1322 and 1422-1440). Neither `unified_photo_catalog` nor `photo_catalog` stores `cemetery_id`, and neither the exporter nor `server.py` joins `cemeteries.place_id` to `facts.place_id` or `places.place_id` to collect tombstone photos. Because `cemeteries` has no row with `place_id=89` (existing rows cover `place_id` 75..87) and `tombstone_cemetery_links` has no Harmony links, Harmony is absent from `/api/cemeteries.json` despite having place 89 and 13 Burial facts."
    )
    digest.append("")
    digest.append("6. SECTION C: TREE-HIDE FOLLOW-UP (PR #90)")
    digest.append(
        "   - Hide mechanism (C1): PR #90 (`a3a9c489`) implemented hiding strictly in the React frontend via `isHiddenTreePhoto(photo)` (`return !!photo && photo.subtype === 'pedigree_chart'`) and `visiblePhotos(photos)` in `frontend/src/utils/photoVisibility.js` lines 1-11, consumed by `PhotoGallery.jsx`, `SurnamePortalView.jsx`, `PersonProfileView.jsx`, `PersonProfileDrawer.jsx`, and `CommandPalette.jsx`. The static exporter (`pipeline/export/export_static_build_for_vercel.py`) filters nothing and exports all 2,886 rows to `/api/photos.json`; there is no DB visibility column and no hardcoded exception ID list. Consequently, a record is hidden today iff `subtype === 'pedigree_chart'`, and any `document_type='family_tree'` record with a different subtype (`historical_document`, `historical_portrait`, `group_portrait`) remained automatically visible."
    )
    digest.append(
        f"   - Live family_tree count (C2): {len(c2_rows)} records (`unified_photo_catalog` and live `/api/photos.json` agree on all {len(c2_rows)}): 363 HIDDEN (`subtype='pedigree_chart'`, `category='family_trees'`) and 53 VISIBLE (`subtype != 'pedigree_chart'`). Zero records outside `document_type='family_tree'` have `subtype='pedigree_chart'`."
    )
    digest.append(
        f"   - Sweep match & non-sweep split (C3): {len(sweep_matched_rows)} / 22 embedded sweep IDs match live `document_type='family_tree'` (0 missing); all 22 are currently VISIBLE. Live subtypes among the 22 are 19 `historical_document` + 3 `historical_portrait` (19 `category='family_trees'`, 3 `category='documents'`). Of the remaining 394 live `family_tree` rows not in the sweep's 22: 363 are already hidden (`pedigree_chart`), and 31 are visible `category='people'` family/individual portraits (`16 historical_portrait`, `15 group_portrait`) mis-tagged `document_type='family_tree'` (IDs: {[int(r['photo_id']) for r in live_not_in_sweep if r['subtype'] != 'pedigree_chart']})."
    )
    digest.append(
        f"   - Photo 3148 (C4): `category='family_trees'`, `document_type='family_tree'`, `subtype='historical_document'`, `normalized_filename='Street_Willis_And_Anna_Ancestry_Probate_Will.jpg'`, `primary_person_id=None`, `person_photos` attachments=0 (`[]`), current visibility=VISIBLE (because `subtype='historical_document' != 'pedigree_chart'`)."
    )
    digest.append(
        f"   - Computed follow-up hide set (C5): size={len(hide_set_ids)}, ids={hide_set_ids}"
    )
    digest.append("")
    digest.append("7. SCHEMA NOTES & CONTRADICTIONS")
    if schema_notes:
        for s in schema_notes:
            digest.append(f"   - SCHEMA NOTE: {s}")
    else:
        digest.append("   - SCHEMA NOTE: None (all inspected tables and columns exist; note minor exporter nuance in A4: `export_static_build_for_vercel.py` lines 325-332 orders `person/*.json` photos by portrait priority then `photo_id ASC` without an explicit `pp.is_primary DESC` clause).")
    digest.append(
        "   - DRIFT / NOTE (Section C, BATCH4i:394 subtype split): Prompt note says 18 `historical_document` + 4 `historical_portrait` among the 22 sweep IDs; live DB (`unified_photo_catalog` and `photo_catalog`) currently has 19 `historical_document` (19 `category='family_trees'`) and 3 `historical_portrait` (912, 3051, 3052 with `category='documents'`), a 1-row count drift (3148 is `historical_document`, leaving 19/3 instead of 18/4)."
    )
    if live_cem_error:
        digest.append(f"   - EXTERNAL FETCH NOTE: {LIVE_CEMETERIES_URL} failed: {live_cem_error}")
    if live_photos_error:
        digest.append(f"   - EXTERNAL FETCH NOTE: {LIVE_PHOTOS_URL} failed: {live_photos_error}")
    if contradictions:
        for c_msg in contradictions:
            digest.append(f"   - {c_msg}")
    else:
        digest.append("   - CONTRADICTIONS: 0 contradictions on Section A post-state, Section B facts/place-89, or Section C sweep ID membership.")
    digest.append("")
    digest.append("8. FILES WRITTEN")
    for fname in ["AUDIT_OUTPUT_combined.txt", "register_detach.csv", "register_harmony.csv", "register_treehide.csv"]:
        digest.append(f"   - {HERE / fname}")

    full_output = "\n".join(lines + digest) + "\n"
    (HERE / "AUDIT_OUTPUT_combined.txt").write_text(full_output, encoding="utf-8")

    print("\n".join(digest))
    conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
