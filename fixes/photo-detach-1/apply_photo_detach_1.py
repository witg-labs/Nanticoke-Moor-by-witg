#!/usr/bin/env python3
"""Apply package photo-detach-1: detach 44 ruled person_photos links and clear 2 upc pointers.

Backup-first, single transaction (BEGIN IMMEDIATE), schema-discovering, idempotent,
stop-on-surprise with full rollback. Never touches unified_photo_catalog rows other than
clearing primary_person_id -> NULL on photos 2560 and 1166.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sqlite3
import sys
import time
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent.parent
DEFAULT_DB = REPO_ROOT / "preservation_output" / "genealogy_preservation.db"
DEFAULT_SPEC = HERE / "photo_detach_1_spec.json"

REQUIRED_FILES = ("SPEC.md", "register_detached_links.csv")
COUNT_TABLES = (
    "persons",
    "facts",
    "citations",
    "relationships",
    "sources",
    "person_photos",
    "unified_photo_catalog",
)


def q(cur: sqlite3.Cursor, sql: str, params: tuple[Any, ...] = ()) -> list[tuple[Any, ...]]:
    """Materialize query results with fetchall() before any nested cursor use."""
    return cur.execute(sql, params).fetchall()


def profile_fingerprint(cur: sqlite3.Cursor, pid: int) -> str:
    """Compute SHA-256 biographical fingerprint per SPEC.md (shared-cursor safe)."""
    h = hashlib.sha256()
    prow = q(
        cur,
        "SELECT person_id, name, first_name, middle_name, maiden_name, married_last_name FROM persons WHERE person_id=?",
        (pid,),
    )
    for pr in prow:
        h.update(f"P|{pr[0]}|{pr[1]}|{pr[2]}|{pr[3]}|{pr[4]}|{pr[5]}\n".encode("utf-8", "replace"))
    facts = q(
        cur,
        "SELECT fact_id, fact_type, date_string, place_string, value_string FROM facts WHERE person_id=? ORDER BY fact_id",
        (pid,),
    )
    for f in facts:
        h.update(f"F|{f[0]}|{f[1]}|{f[2]}|{f[3]}|{f[4]}\n".encode("utf-8", "replace"))
        cits = q(
            cur,
            "SELECT citation_id, source_id, evidence_text FROM citations WHERE fact_id=? ORDER BY citation_id",
            (f[0],),
        )
        for c in cits:
            h.update(f"C|{c[0]}|{c[1]}|{c[2]}\n".encode("utf-8", "replace"))
    return h.hexdigest()


def verify_schema(cur: sqlite3.Cursor) -> None:
    """Discover and verify required tables and columns before any mutation."""
    pp_cols = {r[1] for r in q(cur, "PRAGMA table_info(person_photos)")}
    upc_cols = {r[1] for r in q(cur, "PRAGMA table_info(unified_photo_catalog)")}
    for req in ("id", "person_id", "photo_id", "is_primary", "confidence_score"):
        if req not in pp_cols:
            raise SystemExit(f"ABORT: schema check failed — person_photos missing column '{req}'")
    for req in ("photo_id", "primary_person_id", "transcription"):
        if req not in upc_cols:
            raise SystemExit(f"ABORT: schema check failed — unified_photo_catalog missing column '{req}'")


def measure_counts(cur: sqlite3.Cursor) -> dict[str, int]:
    """Read baseline/post table counts cleanly."""
    out = {tbl: q(cur, f"SELECT COUNT(*) FROM {tbl}")[0][0] for tbl in COUNT_TABLES}
    out["upc_transcription_nonempty"] = q(
        cur, "SELECT COUNT(*) FROM unified_photo_catalog WHERE transcription IS NOT NULL AND TRIM(transcription) != ''"
    )[0][0]
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=str(DEFAULT_DB))
    ap.add_argument("--spec", default=str(DEFAULT_SPEC))
    args = ap.parse_args()

    # Verify required package artifacts exist alongside script
    for fname in REQUIRED_FILES:
        req_path = HERE / fname
        if not req_path.is_file():
            print(f"ABORT: required package file missing: {req_path}", file=sys.stderr)
            return 2

    spec_path = Path(args.spec)
    if not spec_path.is_file():
        print(f"ABORT: spec JSON missing: {spec_path}", file=sys.stderr)
        return 2
    spec = json.loads(spec_path.read_text(encoding="utf-8"))

    db_path = Path(args.db)
    if not db_path.is_file():
        print(f"ABORT: DB not found at {db_path}", file=sys.stderr)
        return 2

    backup_path = db_path.with_name(f"{db_path.name}.bak-photo-detach-1-{time.strftime('%Y%m%d%H%M%S')}")
    shutil.copy2(db_path, backup_path)
    print(f"Backup: {backup_path}")

    con = sqlite3.connect(str(db_path))
    cur = con.cursor()
    try:
        cur.execute("BEGIN IMMEDIATE")
        verify_schema(cur)

        base = spec["baseline_counts"]
        expect = spec["expected_post_counts"]
        pre = measure_counts(cur)
        for k, exp_v in base.items():
            allowed = {exp_v, expect[k]} if k == "person_photos" else {exp_v}
            if pre[k] not in allowed:
                raise SystemExit(f"ABORT: baseline count {k} = {pre[k]}, spec arms {exp_v}")

        # Verify all affected profile biographical fingerprints
        for pid_s, ap_info in spec["affected_profiles"].items():
            pid = int(pid_s)
            prow = q(cur, "SELECT 1 FROM persons WHERE person_id=?", (pid,))
            if not prow:
                raise SystemExit(f"ABORT: affected profile person_id={pid} missing")
            actual_fp = profile_fingerprint(cur, pid)
            if actual_fp != ap_info["bio_fingerprint"]:
                raise SystemExit(
                    f"ABORT: fingerprint mismatch on person_id={pid}: got {actual_fp}, expected {ap_info['bio_fingerprint']}"
                )

        # Classify every armed link: pending delete vs already detached vs surprise
        to_delete: list[dict[str, Any]] = []
        already_detached = 0
        for link in spec["links_to_detach"]:
            row_id = link["row_id"]
            pid = link["person_id"]
            ph_id = link["photo_id"]
            is_prim = link["is_primary"]
            by_id = q(
                cur,
                "SELECT id, person_id, photo_id, is_primary FROM person_photos WHERE id=?",
                (row_id,),
            )
            if by_id:
                r_id, r_pid, r_ph, r_prim = by_id[0]
                if (r_pid, r_ph, int(r_prim)) != (pid, ph_id, is_prim):
                    raise SystemExit(
                        f"ABORT: armed person_photos row_id={row_id} mismatch: "
                        f"got (person_id={r_pid}, photo_id={r_ph}, is_primary={r_prim}), "
                        f"expected (person_id={pid}, photo_id={ph_id}, is_primary={is_prim})"
                    )
                to_delete.append(link)
            else:
                by_pair = q(
                    cur,
                    "SELECT id, is_primary FROM person_photos WHERE photo_id=? AND person_id=?",
                    (ph_id, pid),
                )
                if by_pair:
                    raise SystemExit(
                        f"ABORT: link (photo_id={ph_id}, person_id={pid}) found at unexpected row_id={by_pair[0][0]}, "
                        f"armed row_id={row_id} is tampered or moved"
                    )
                already_detached += 1

        # Classify pointer clears: pending clear vs already NULL vs surprise
        to_clear: list[dict[str, Any]] = []
        already_cleared = 0
        for ptr in spec["pointer_clears"]:
            ph_id = ptr["photo_id"]
            pre_pid = ptr["expected_pre_primary_person_id"]
            rows = q(cur, "SELECT primary_person_id FROM unified_photo_catalog WHERE photo_id=?", (ph_id,))
            if not rows:
                raise SystemExit(f"ABORT: pointer target photo_id={ph_id} missing from unified_photo_catalog")
            cur_pid = rows[0][0]
            if cur_pid == pre_pid:
                to_clear.append(ptr)
            elif cur_pid is None:
                already_cleared += 1
            else:
                raise SystemExit(
                    f"ABORT: unified_photo_catalog photo_id={ph_id} primary_person_id={cur_pid}, "
                    f"expected {pre_pid} or NULL"
                )

        # Idempotent fast path if nothing to do
        if not to_delete and not to_clear:
            post = measure_counts(cur)
            for k, v in expect.items():
                if post[k] != v:
                    raise SystemExit(f"ABORT: post count {k}={post[k]}, expected {v}")
            con.rollback()
            print(
                f"ALREADY APPLIED. 0 links detached ({already_detached} already detached), "
                f"0 pointers cleared ({already_cleared} already cleared). "
                f"Post counts: person_photos {post['person_photos']} ({json.dumps(post)})"
            )
            return 0

        # Require clean baseline when performing initial apply
        if pre["person_photos"] != base["person_photos"] and already_detached == 0:
            raise SystemExit(
                f"ABORT: baseline person_photos={pre['person_photos']} differs from armed {base['person_photos']}"
            )

        # Apply deletes and pointer clears inside single transaction
        for link in to_delete:
            cur.execute("DELETE FROM person_photos WHERE id=?", (link["row_id"],))
            if cur.rowcount != 1:
                raise SystemExit(f"ABORT: DELETE affected {cur.rowcount} rows for row_id={link['row_id']}")

        for ptr in to_clear:
            cur.execute("UPDATE unified_photo_catalog SET primary_person_id=NULL WHERE photo_id=?", (ptr["photo_id"],))
            if cur.rowcount != 1:
                raise SystemExit(f"ABORT: pointer clear affected {cur.rowcount} rows for photo_id={ptr['photo_id']}")

        # Verify remaining photos on every affected profile and global post counts
        for pid_s, ap_info in spec["affected_profiles"].items():
            pid = int(pid_s)
            rem = sorted(
                r[0] for r in q(cur, "SELECT photo_id FROM person_photos WHERE person_id=?", (pid,))
            )
            expected_rem = sorted(ap_info["remaining_photo_ids_ordered"])
            if rem != expected_rem:
                raise SystemExit(
                    f"ABORT: post-detach remaining photos mismatch on person_id={pid}: got {rem}, expected {expected_rem}"
                )

        post = measure_counts(cur)
        for k, v in expect.items():
            if post[k] != v:
                raise SystemExit(f"ABORT: post count {k}={post[k]}, expected {v}")

        con.commit()
        print(
            f"APPLIED. {len(to_delete)} links detached ({already_detached} already detached), "
            f"{len(to_clear)} pointers cleared ({already_cleared} already cleared). "
            f"Post counts: person_photos {post['person_photos']} | full={json.dumps(post)}"
        )
        return 0
    except SystemExit:
        con.rollback()
        raise
    except Exception as exc:
        con.rollback()
        print(f"ABORT: unexpected error: {exc}", file=sys.stderr)
        return 2
    finally:
        con.close()


if __name__ == "__main__":
    raise SystemExit(main())
