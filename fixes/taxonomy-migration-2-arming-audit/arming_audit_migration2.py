#!/usr/bin/env python3
"""
Read-only arming audit for taxonomy migration-2 (structural package):
  - Section 1: 9 ruled screen-capture removals
  - Section 2: 10 duplicate merge pairs (6 same-scan + 2 stub-vs-image + 2 unproven);
               (2903, 2905) explicitly excluded per KEEP BOTH ruling 2026-12-04
  - Section 3: Disjointness, total distinct count (29), and per-photo person_photos counts

Strictly read-only: opens SQLite DB with URI mode=ro, writes only to this folder,
and makes zero survivor recommendations.
"""

from __future__ import annotations

import csv
import hashlib
import json
import sqlite3
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent.parent
DB_PATH = REPO_ROOT / "preservation_output" / "genealogy_preservation.db"
ASSET_ROOT = REPO_ROOT / "frontend" / "public"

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
    "cemeteries": 14,
}

SECTION1_IDS = [295, 296, 1000, 1001, 1002, 2014, 2609, 2610, 3069]

ARMED_PAIRS = [
    ("P01", "same_scan", 2638, 3396),
    ("P02", "same_scan", 2995, 2997),
    ("P03", "same_scan", 3536, 3542),
    ("P04", "same_scan", 3434, 3704),
    ("P05", "same_scan", 2822, 2823),
    ("P06", "same_scan", 3078, 3064),
    ("P07", "stub_vs_image", 3574, 3442),
    ("P08", "stub_vs_image", 3642, 3640),
    ("P09", "unproven", 2615, 2864),
    ("P10", "unproven", 2617, 2865),
]
EXCLUDED_PAIR = (2903, 2905)

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".tif", ".tiff", ".bmp"}


def open_ro(db_path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    return conn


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
        "cemeteries": "SELECT COUNT(*) FROM cemeteries",
    }
    return {k: int(cur.execute(q).fetchone()[0]) for k, q in queries.items()}


def disk_file_info(local_path: str | None) -> dict[str, Any]:
    if not local_path:
        return {
            "exists": False,
            "is_image": False,
            "bytes": None,
            "sha256": None,
            "ext": "",
            "full_path": "",
        }
    fpath = ASSET_ROOT / local_path
    if not fpath.is_file():
        return {
            "exists": False,
            "is_image": False,
            "bytes": None,
            "sha256": None,
            "ext": fpath.suffix.lower(),
            "full_path": str(fpath),
        }
    data = fpath.read_bytes()
    ext = fpath.suffix.lower()
    return {
        "exists": True,
        "is_image": ext in IMAGE_EXTS,
        "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "ext": ext,
        "full_path": str(fpath),
    }


def tx_state(text: str | None) -> tuple[str, int]:
    if text is None:
        return ("NULL", 0)
    if text == "":
        return ("EMPTY", 0)
    return (f"LEN={len(text)}", len(text))


def get_aux_refs(cur: sqlite3.Cursor, photo_id: int) -> dict[str, list[dict[str, Any]]]:
    refs: dict[str, list[dict[str, Any]]] = {}
    cur.execute(
        "SELECT doc_id, photo_id, doc_typology, title, record_date FROM document_records WHERE photo_id = ?",
        (photo_id,),
    )
    refs["document_records"] = [dict(r) for r in cur.fetchall()]
    cur.execute(
        "SELECT photo_id, surname, is_primary FROM photo_surnames WHERE photo_id = ? ORDER BY surname",
        (photo_id,),
    )
    refs["photo_surnames"] = [dict(r) for r in cur.fetchall()]
    cur.execute(
        "SELECT id, photo_id, person_id, person_name, face_index, engine FROM face_embeddings WHERE photo_id = ? ORDER BY id",
        (photo_id,),
    )
    refs["face_embeddings"] = [dict(r) for r in cur.fetchall()]
    cur.execute(
        "SELECT photo_id, cemetery_id FROM tombstone_cemetery_links WHERE photo_id = ?",
        (photo_id,),
    )
    refs["tombstone_cemetery_links"] = [dict(r) for r in cur.fetchall()]
    return refs


def fetch_record_bundle(cur: sqlite3.Cursor, photo_id: int) -> dict[str, Any]:
    cur.execute("SELECT * FROM unified_photo_catalog WHERE photo_id = ?", (photo_id,))
    upc_row = cur.fetchone()
    if upc_row is None:
        raise RuntimeError(f"photo_id {photo_id} missing from unified_photo_catalog")
    upc = dict(upc_row)

    cur.execute("SELECT * FROM photo_catalog WHERE photo_id = ?", (photo_id,))
    pc_row = cur.fetchone()
    pc = dict(pc_row) if pc_row is not None else None

    cur.execute(
        """
        SELECT pp.id AS row_id, pp.person_id, p.name AS person_name, pp.is_primary, pp.confidence_score
        FROM person_photos pp
        LEFT JOIN persons p ON p.person_id = pp.person_id
        WHERE pp.photo_id = ?
        ORDER BY pp.id ASC
        """,
        (photo_id,),
    )
    pp_rows = [dict(r) for r in cur.fetchall()]

    # Check whether any OTHER catalog row references this photo_id
    cur.execute(
        "SELECT photo_id, canonical_photo_id, duplicate_cluster_id FROM unified_photo_catalog WHERE canonical_photo_id = ? AND photo_id != ?",
        (photo_id, photo_id),
    )
    other_canon = [dict(r) for r in cur.fetchall()]

    other_cluster: list[dict[str, Any]] = []
    if upc.get("duplicate_cluster_id"):
        cur.execute(
            "SELECT photo_id, canonical_photo_id, duplicate_cluster_id FROM unified_photo_catalog WHERE duplicate_cluster_id = ? AND photo_id != ?",
            (upc["duplicate_cluster_id"], photo_id),
        )
        other_cluster = [dict(r) for r in cur.fetchall()]

    cur.execute(
        """
        SELECT photo_id, sha256_hash, local_image_path, normalized_filename
        FROM unified_photo_catalog
        WHERE photo_id != ?
          AND (sha256_hash = ? OR local_image_path = ? OR normalized_filename = ?)
        ORDER BY photo_id ASC
        """,
        (photo_id, upc.get("sha256_hash"), upc.get("local_image_path"), upc.get("normalized_filename")),
    )
    other_sha_path = [dict(r) for r in cur.fetchall()]

    finfo = disk_file_info(upc.get("local_image_path"))
    aux = get_aux_refs(cur, photo_id)
    upc_tx_state, upc_tx_len = tx_state(upc.get("transcription"))
    pc_tx_state, pc_tx_len = tx_state(pc.get("transcript") if pc else None)

    return {
        "photo_id": photo_id,
        "upc": upc,
        "pc": pc,
        "person_photos": pp_rows,
        "other_canonical_refs": other_canon,
        "other_cluster_refs": other_cluster,
        "other_sha_path_refs": other_sha_path,
        "disk": finfo,
        "aux": aux,
        "upc_tx_state": upc_tx_state,
        "upc_tx_len": upc_tx_len,
        "pc_tx_state": pc_tx_state,
        "pc_tx_len": pc_tx_len,
    }


def main() -> int:
    conn = open_ro(DB_PATH)
    cur = conn.cursor()

    # Baseline gate
    measured = measure_baseline(cur)
    print("=== BASELINE GATE ===")
    mismatches = []
    for k, exp in BASELINE_EXPECTED.items():
        got = measured[k]
        ok = "OK" if got == exp else "MISMATCH"
        print(f"  {k}: {got} (expected {exp}) [{ok}]")
        if got != exp:
            mismatches.append(f"{k}: {got} != {exp}")
    if mismatches:
        print("ABORT: baseline gate mismatch:", mismatches)
        conn.close()
        return 1

    # NULL counts
    null_targets = [
        ("unified_photo_catalog", "primary_person_id"),
        ("person_photos", "person_id"),
        ("person_photos", "photo_id"),
        ("citations", "source_id"),
    ]
    null_counts = [
        (tbl, col, int(cur.execute(f"SELECT COUNT(*) FROM {tbl} WHERE {col} IS NULL").fetchone()[0]))
        for tbl, col in null_targets
    ]

    # =========================================================================
    # SECTION 1: 9 RULED SCREEN CAPTURES
    # =========================================================================
    sec1_bundles: list[dict[str, Any]] = []
    register_removals_rows: list[dict[str, Any]] = []
    rem_cols = [
        "photo_id", "row_kind", "person_photos_row_id", "person_id", "person_name",
        "is_primary", "confidence_score", "upc_primary_person_id", "upc_primary_person_name",
        "pc_primary_person_id", "other_catalog_refs", "aux_table_refs",
        "file_exists_on_disk", "file_size_bytes", "disk_sha256",
        "transcription_state", "transcription_char_len", "normalized_filename",
        "local_image_path", "title_or_caption", "category", "document_type", "subtype", "notes",
    ]

    for pid in SECTION1_IDS:
        b = fetch_record_bundle(cur, pid)
        sec1_bundles.append(b)
        upc = b["upc"]
        pc = b["pc"] or {}
        aux_summary = ", ".join(f"{k}:{len(v)}" for k, v in b["aux"].items() if v) or "none"
        other_refs_list = (
            [f"canon:{r['photo_id']}" for r in b["other_canonical_refs"]]
            + [f"cluster:{r['photo_id']}" for r in b["other_cluster_refs"]]
            + [f"sha_or_path:{r['photo_id']}" for r in b["other_sha_path_refs"]]
        )
        other_refs_str = ";".join(other_refs_list) if other_refs_list else "none"

        base_row = {
            "photo_id": pid,
            "upc_primary_person_id": "" if upc["primary_person_id"] is None else upc["primary_person_id"],
            "upc_primary_person_name": upc["primary_person_name"] or "",
            "pc_primary_person_id": "" if pc.get("primary_person_id") is None else pc.get("primary_person_id"),
            "other_catalog_refs": other_refs_str,
            "aux_table_refs": aux_summary,
            "file_exists_on_disk": "yes" if b["disk"]["exists"] else "no",
            "file_size_bytes": b["disk"]["bytes"] if b["disk"]["exists"] else "",
            "disk_sha256": b["disk"]["sha256"] or "",
            "transcription_state": b["upc_tx_state"],
            "transcription_char_len": b["upc_tx_len"],
            "normalized_filename": upc["normalized_filename"],
            "local_image_path": upc["local_image_path"],
            "title_or_caption": pc.get("title_or_caption") or "",
            "category": upc["category"] or "",
            "document_type": upc["document_type"] or "",
            "subtype": upc["subtype"] or "",
        }

        # Summary row for each photo
        s_row = {k: "" for k in rem_cols}
        s_row.update(base_row)
        s_row["row_kind"] = "SUMMARY"
        s_row["notes"] = (
            f"person_photos_count={len(b['person_photos'])}; upc_primary_person_id={upc['primary_person_id']}; "
            f"pc_primary_person_id={pc.get('primary_person_id')}; aux={aux_summary}"
        )
        register_removals_rows.append(s_row)

        # Attachment rows
        for pp in b["person_photos"]:
            p_row = {k: "" for k in rem_cols}
            p_row.update(base_row)
            p_row["row_kind"] = "PERSON_PHOTO"
            p_row["person_photos_row_id"] = pp["row_id"]
            p_row["person_id"] = pp["person_id"]
            p_row["person_name"] = pp["person_name"] or ""
            p_row["is_primary"] = pp["is_primary"]
            p_row["confidence_score"] = pp["confidence_score"]
            p_row["notes"] = f"person_photos attachment to delete with photo {pid}"
            register_removals_rows.append(p_row)

        # Primary pointer fact row if upc or pc carries non-null primary_person_id
        if upc["primary_person_id"] is not None or pc.get("primary_person_id") is not None:
            pt_row = {k: "" for k in rem_cols}
            pt_row.update(base_row)
            pt_row["row_kind"] = "PRIMARY_POINTER"
            pt_row["person_id"] = upc["primary_person_id"] if upc["primary_person_id"] is not None else pc.get("primary_person_id")
            pt_row["person_name"] = upc["primary_person_name"] or pc.get("primary_person_name") or ""
            pt_row["notes"] = f"primary_person_id pointer on catalog row ({upc['primary_person_id']} / pc={pc.get('primary_person_id')})"
            register_removals_rows.append(pt_row)

        # Aux table FK rows if present
        for tbl_name, aux_rows in b["aux"].items():
            for a in aux_rows:
                ar_row = {k: "" for k in rem_cols}
                ar_row.update(base_row)
                ar_row["row_kind"] = "AUX_REF"
                ar_row["notes"] = f"FK row in {tbl_name}: {json.dumps(a, ensure_ascii=False)}"
                register_removals_rows.append(ar_row)

    # =========================================================================
    # SECTION 2: DUPLICATE PAIRS (MERGE ARMING)
    # =========================================================================
    pair_results: list[dict[str, Any]] = []
    register_dup_rows: list[dict[str, Any]] = []
    dup_cols = [
        "pair_id", "pair_class", "pair_verdict", "photo_id", "partner_photo_id",
        "category", "document_type", "subtype", "normalized_filename", "local_image_path",
        "title_or_caption", "upc_sha256_hash", "disk_exists", "disk_is_image",
        "disk_bytes", "disk_sha256", "person_photos_count", "person_photos_summary",
        "upc_primary_person_id", "upc_primary_person_name", "pc_primary_person_id",
        "upc_transcription_state", "upc_transcription_len", "pc_transcript_state",
        "pc_transcript_len", "pair_text_comparison", "aux_table_refs",
    ]

    for pair_id, pair_class, id_a, id_b in ARMED_PAIRS:
        ba = fetch_record_bundle(cur, id_a)
        bb = fetch_record_bundle(cur, id_b)

        da, db = ba["disk"], bb["disk"]
        if (not da["exists"] or not da["is_image"]) or (not db["exists"] or not db["is_image"]):
            verdict = "ONE SIDE NO IMAGE"
            bytes_exact = False
        elif da["sha256"] == db["sha256"] and da["bytes"] == db["bytes"]:
            verdict = "BYTE-IDENTICAL"
            bytes_exact = True
        else:
            verdict = "DIFFERENT FILES"
            bytes_exact = False

        tx_a = ba["upc"].get("transcription")
        tx_b = bb["upc"].get("transcription")
        if tx_a and tx_b:
            if tx_a == tx_b:
                text_cmp = f"IDENTICAL_TEXT (len={len(tx_a)})"
            else:
                a_prefix_b = tx_b.startswith(tx_a)
                b_prefix_a = tx_a.startswith(tx_b)
                text_cmp = (
                    f"TEXTS_DIFFER (len_{id_a}={len(tx_a)}, len_{id_b}={len(tx_b)}; "
                    f"{id_a}_prefix_of_{id_b}={a_prefix_b}; {id_b}_prefix_of_{id_a}={b_prefix_a})"
                )
        elif tx_a and not tx_b:
            text_cmp = f"ONLY_{id_a}_HAS_TEXT (len={len(tx_a)})"
        elif tx_b and not tx_a:
            text_cmp = f"ONLY_{id_b}_HAS_TEXT (len={len(tx_b)})"
        else:
            text_cmp = "NEITHER_HAS_TEXT"

        pair_results.append({
            "pair_id": pair_id,
            "pair_class": pair_class,
            "id_a": id_a,
            "id_b": id_b,
            "ba": ba,
            "bb": bb,
            "verdict": verdict,
            "bytes_exact": bytes_exact,
            "text_cmp": text_cmp,
        })

        for rec, partner_id in ((ba, id_b), (bb, id_a)):
            upc = rec["upc"]
            pc = rec["pc"] or {}
            pp_sum = "; ".join(
                f"row_id={r['row_id']}:person_id={r['person_id']}({r['person_name']}):primary={r['is_primary']}"
                for r in rec["person_photos"]
            ) or "none"
            aux_sum = ", ".join(f"{k}:{len(v)}" for k, v in rec["aux"].items() if v) or "none"
            register_dup_rows.append({
                "pair_id": pair_id,
                "pair_class": pair_class,
                "pair_verdict": verdict,
                "photo_id": rec["photo_id"],
                "partner_photo_id": partner_id,
                "category": upc["category"] or "",
                "document_type": upc["document_type"] or "",
                "subtype": upc["subtype"] or "",
                "normalized_filename": upc["normalized_filename"],
                "local_image_path": upc["local_image_path"],
                "title_or_caption": pc.get("title_or_caption") or "",
                "upc_sha256_hash": upc["sha256_hash"],
                "disk_exists": "yes" if rec["disk"]["exists"] else "no",
                "disk_is_image": "yes" if rec["disk"]["is_image"] else "no",
                "disk_bytes": rec["disk"]["bytes"] if rec["disk"]["exists"] else "",
                "disk_sha256": rec["disk"]["sha256"] or "",
                "person_photos_count": len(rec["person_photos"]),
                "person_photos_summary": pp_sum,
                "upc_primary_person_id": "" if upc["primary_person_id"] is None else upc["primary_person_id"],
                "upc_primary_person_name": upc["primary_person_name"] or "",
                "pc_primary_person_id": "" if pc.get("primary_person_id") is None else pc.get("primary_person_id"),
                "upc_transcription_state": rec["upc_tx_state"],
                "upc_transcription_len": rec["upc_tx_len"],
                "pc_transcript_state": rec["pc_tx_state"],
                "pc_transcript_len": rec["pc_tx_len"],
                "pair_text_comparison": text_cmp,
                "aux_table_refs": aux_sum,
            })

    # =========================================================================
    # SECTION 3: CROSS-CHECKS
    # =========================================================================
    sec1_set = set(SECTION1_IDS)
    sec2_same_and_unproven = [p for _, cls, a, b in ARMED_PAIRS if cls in ("same_scan", "unproven") for p in (a, b)]
    sec2_stub_vs_img = [p for _, cls, a, b in ARMED_PAIRS if cls == "stub_vs_image" for p in (a, b)]
    sec2_set = set(sec2_same_and_unproven + sec2_stub_vs_img)
    overlap = sorted(sec1_set & sec2_set)
    excl_overlap = sorted((sec1_set | sec2_set) & set(EXCLUDED_PAIR))
    all29 = SECTION1_IDS + sec2_same_and_unproven + sec2_stub_vs_img
    distinct_all = sorted(sec1_set | sec2_set)

    # =========================================================================
    # WRITE CSV REGISTERS
    # =========================================================================
    with open(HERE / "register_removals.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=rem_cols)
        w.writeheader()
        w.writerows(register_removals_rows)

    with open(HERE / "register_duplicates.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=dup_cols)
        w.writeheader()
        w.writerows(register_dup_rows)

    # =========================================================================
    # BUILD OUTPUT REPORT & DIGEST
    # =========================================================================
    out: list[str] = []
    out.append("========================================================================")
    out.append("TAXONOMY MIGRATION-2 ARMING AUDIT (READ-ONLY)")
    out.append(f"Database: {DB_PATH}")
    out.append("Branch: chore/taxonomy-migration-2-arming-audit")
    out.append("========================================================================")
    out.append("")
    out.append("BASELINE GATE (PASSED 10/10)")
    for k, exp in BASELINE_EXPECTED.items():
        out.append(f"  - {k}: {measured[k]} (expected {exp})")
    out.append("")
    out.append("NULL COUNTS")
    for tbl, col, cnt in null_counts:
        out.append(f"  - {tbl}.{col}: {cnt}")
    out.append("")

    out.append("------------------------------------------------------------------------")
    out.append("SECTION 1: 9 RULED SCREEN CAPTURES (REMOVAL ARMING)")
    out.append("------------------------------------------------------------------------")
    for b in sec1_bundles:
        pid = b["photo_id"]
        out.append(f"### Photo {pid} ({b['upc']['normalized_filename']})")
        out.append(f"  * disk: exists={b['disk']['exists']}, is_image={b['disk']['is_image']}, bytes={b['disk']['bytes']}, sha256={b['disk']['sha256']}, path={b['disk']['full_path']}")
        out.append(f"  * transcription: upc={b['upc_tx_state']}, pc_transcript={b['pc_tx_state']}")
        out.append(f"  * primary_person_id: upc={b['upc']['primary_person_id']} ({b['upc']['primary_person_name']}), pc={b['pc']['primary_person_id'] if b['pc'] else None} ({b['pc']['primary_person_name'] if b['pc'] else None})")
        out.append(f"  * other_catalog_refs: canonical={b['other_canonical_refs']}, cluster={b['other_cluster_refs']}, sha_or_path={b['other_sha_path_refs']}")
        out.append(f"  * aux_table_refs: {json.dumps(b['aux'], ensure_ascii=False)}")
        out.append(f"  * person_photos ({len(b['person_photos'])} rows): {json.dumps(b['person_photos'], ensure_ascii=False)}")
        out.append(f"  * unified_photo_catalog full: {json.dumps(b['upc'], ensure_ascii=False)}")
        out.append(f"  * photo_catalog full: {json.dumps(b['pc'], ensure_ascii=False)}")
        out.append("")

    out.append("------------------------------------------------------------------------")
    out.append("SECTION 2: DUPLICATE PAIRS (MERGE ARMING)")
    out.append("------------------------------------------------------------------------")
    out.append("EXCLUDED (do not arm): pair (2903, 2905) — ruled KEEP BOTH 2026-12-04 (two different physical copies, one annotated).")
    out.append("")
    for pr in pair_results:
        out.append(f"### {pr['pair_id']} [{pr['pair_class']}] ({pr['id_a']}, {pr['id_b']}) — VERDICT: {pr['verdict']} (bytes: {pr['ba']['disk']['bytes']} vs {pr['bb']['disk']['bytes']}; byte_identical={pr['bytes_exact']})")
        out.append(f"  * transcription_comparison: {pr['text_cmp']}")
        for rec in (pr["ba"], pr["bb"]):
            pid = rec["photo_id"]
            pc_title = rec["pc"]["title_or_caption"] if rec["pc"] else None
            out.append(f"  --- Record {pid} ---")
            out.append(f"    - pc.title_or_caption: {pc_title!r}")
            out.append(f"    - upc.sha256_hash: {rec['upc']['sha256_hash']!r}")
            out.append(f"    - disk_file: exists={rec['disk']['exists']}, is_image={rec['disk']['is_image']}, bytes={rec['disk']['bytes']}, disk_sha256={rec['disk']['sha256']}")
            out.append(f"    - primary_person_id: upc={rec['upc']['primary_person_id']} ({rec['upc']['primary_person_name']}), pc={rec['pc']['primary_person_id'] if rec['pc'] else None}")
            out.append(f"    - transcription: upc={rec['upc_tx_state']}, pc_transcript={rec['pc_tx_state']}")
            out.append(f"    - person_photos ({len(rec['person_photos'])} rows): {json.dumps(rec['person_photos'], ensure_ascii=False)}")
            out.append(f"    - aux_table_refs: {json.dumps(rec['aux'], ensure_ascii=False)}")
            out.append(f"    - unified_photo_catalog full: {json.dumps(rec['upc'], ensure_ascii=False)}")
            out.append(f"    - photo_catalog full: {json.dumps(rec['pc'], ensure_ascii=False)}")
        out.append("")

    out.append("------------------------------------------------------------------------")
    out.append("SECTION 3: CROSS-CHECKS & BLAST RADIUS")
    out.append("------------------------------------------------------------------------")
    out.append(f"  * Disjointness check (Section 1 vs Section 2 overlap): {overlap} (count={len(overlap)})")
    out.append(f"  * Excluded pair (2903, 2905) overlap with armed sets: {excl_overlap} (count={len(excl_overlap)})")
    out.append(f"  * Distinct counts: Section 1={len(sec1_set)}, Section 2 same_scan+unproven={len(set(sec2_same_and_unproven))}, Section 2 stub_vs_image={len(set(sec2_stub_vs_img))}; Total distinct={len(distinct_all)} (expected 9 + 16 + 4 = 29)")
    out.append("  * person_photos row counts per involved photo_id:")
    sec1_pp_total = 0
    for b in sec1_bundles:
        c_pp = len(b["person_photos"])
        sec1_pp_total += c_pp
        out.append(f"      [SEC1_REMOVE] photo_id={b['photo_id']}: person_photos={c_pp}, upc_primary_person_id={b['upc']['primary_person_id']}")
    sec2_pp_total = 0
    for pr in pair_results:
        for rec in (pr["ba"], pr["bb"]):
            c_pp = len(rec["person_photos"])
            sec2_pp_total += c_pp
            out.append(f"      [SEC2_{pr['pair_id']}] photo_id={rec['photo_id']}: person_photos={c_pp}, upc_primary_person_id={rec['upc']['primary_person_id']}")
    out.append(f"  * Section 1 total person_photos rows on ruled removals: {sec1_pp_total}")
    out.append(f"  * Section 2 total person_photos rows across 20 pair records: {sec2_pp_total}")
    out.append(f"  * Combined person_photos rows across all 29 photo_ids: {sec1_pp_total + sec2_pp_total}")
    out.append("")

    # Per-pair Verdict Digest
    digest: list[str] = []
    digest.append("========================================================================")
    digest.append("DIGEST: PER-PAIR VERDICTS (NO SURVIVOR RECOMMENDATIONS)")
    digest.append("========================================================================")
    for pr in pair_results:
        da, db = pr["ba"]["disk"], pr["bb"]["disk"]
        sa = f"{da['bytes']} bytes" + (" [non-image json]" if da["exists"] and not da["is_image"] else (" [MISSING]" if not da["exists"] else ""))
        sb = f"{db['bytes']} bytes" + (" [non-image json]" if db["exists"] and not db["is_image"] else (" [MISSING]" if not db["exists"] else ""))
        digest.append(
            f"  - {pr['pair_id']} [{pr['pair_class']}] ({pr['id_a']}, {pr['id_b']}): {pr['verdict']} | "
            f"{pr['id_a']}={sa}, {pr['id_b']}={sb} | "
            f"links: {len(pr['ba']['person_photos'])} vs {len(pr['bb']['person_photos'])} | {pr['text_cmp']}"
        )
    digest.append("  - EXCLUDED (do not arm): pair (2903, 2905) — ruled KEEP BOTH 2026-12-04 (two different physical copies, one annotated).")
    digest.append("")
    digest.append(f"Section 1 blast radius: {len(sec1_bundles)} photos, {sec1_pp_total} person_photos rows.")
    digest.append(f"Section 2 blast radius: {len(sec2_set)} photos across 10 pairs, {sec2_pp_total} person_photos rows.")
    digest.append(f"Total distinct covered: {len(distinct_all)} (9 + 16 + 4 = 29); overlap=0.")
    digest.append("Files written:")
    for fname in ("AUDIT_OUTPUT_migration2_arming.txt", "register_removals.csv", "register_duplicates.csv"):
        digest.append(f"  - {HERE / fname}")

    (HERE / "AUDIT_OUTPUT_migration2_arming.txt").write_text("\n".join(out + digest) + "\n", encoding="utf-8")
    print("\n".join(digest))
    conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
