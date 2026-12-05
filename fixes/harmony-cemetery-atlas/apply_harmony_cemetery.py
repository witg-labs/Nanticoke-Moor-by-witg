#!/usr/bin/env python3
"""
Apply package harmony-cemetery-atlas:
Inserts the single missing Harmony United Methodist Cemetery row (place_id=89)
into `cemeteries` so /api/cemeteries.json includes all 14 verified cemeteries.

Safety properties:
  - Verifies required package files exist alongside this script.
  - Verifies spec `arming_digest_sha256` and field-level consistency, naming any tampered field.
  - Creates a timestamped `.bak` copy beside the target DB before any write.
  - Discovers `cemeteries` columns dynamically via `PRAGMA table_info(cemeteries)`.
  - Executes inside one `BEGIN IMMEDIATE` transaction; rolls back and aborts on any surprise.
  - Idempotent on re-run when the `place_id=89` row already matches all armed fields verbatim.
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
REQUIRED_FILES = (
    "SPEC.md",
    "ARMING.md",
    "harmony_cemetery_spec.json",
    "apply_harmony_cemetery.py",
)

COUNT_QUERIES = {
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
    "tombstone_cemetery_links": "SELECT COUNT(*) FROM tombstone_cemetery_links",
}

INSERT_FIELDS = (
    "name",
    "locality",
    "county",
    "state",
    "latitude",
    "longitude",
    "affiliation",
    "historical_notes",
    "place_id",
)

PLACE89_LOCKED_FIELDS = ("name", "county", "state", "latitude", "longitude", "historical_notes", "place_id")


def compute_spec_digest(spec: dict[str, Any]) -> str:
    core = {k: v for k, v in spec.items() if k != "arming_digest_sha256"}
    canonical = json.dumps(core, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def check_spec_integrity(spec: dict[str, Any]) -> None:
    src89 = spec.get("source_place_89", {})
    new_row = spec.get("new_row", {})
    diffs: list[str] = []

    for field in PLACE89_LOCKED_FIELDS:
        if new_row.get(field) != src89.get(field):
            diffs.append(f"new_row.{field}={new_row.get(field)!r} (expected source_place_89.{field}={src89.get(field)!r})")

    expected_digest = compute_spec_digest(spec)
    actual_digest = spec.get("arming_digest_sha256")
    if actual_digest != expected_digest:
        if diffs:
            raise SystemExit(
                "ABORT: TAMPER DETECTED in spec file: "
                + "; ".join(diffs)
                + f" [arming_digest_sha256 mismatch: {actual_digest} != {expected_digest}]"
            )
        raise SystemExit(
            f"ABORT: TAMPER DETECTED in spec file: arming_digest_sha256 mismatch ({actual_digest} != {expected_digest})"
        )
    if diffs:
        raise SystemExit("ABORT: TAMPER DETECTED in spec new_row vs source_place_89: " + "; ".join(diffs))


def measure_counts(cur: sqlite3.Cursor) -> dict[str, int]:
    return {k: int(cur.execute(q).fetchone()[0]) for k, q in COUNT_QUERIES.items()}


class AbortApply(Exception):
    pass


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default="preservation_output/genealogy_preservation.db")
    ap.add_argument("--spec", default=str(HERE / "harmony_cemetery_spec.json"))
    args = ap.parse_args()

    # 1. Verify required package files exist alongside script
    for fname in REQUIRED_FILES:
        fpath = HERE / fname
        if not fpath.is_file():
            print(f"ABORT: required package file missing: {fpath}")
            return 2

    spec_path = Path(args.spec)
    if not spec_path.is_file():
        print(f"ABORT: spec file not found: {spec_path}")
        return 2

    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    try:
        check_spec_integrity(spec)
    except SystemExit as exc:
        print(str(exc))
        return 2

    db_path = Path(args.db)
    if not db_path.is_file():
        print(f"ABORT: DB not found: {db_path}")
        return 2

    # 2. Backup first beside DB
    ts = time.strftime("%Y%m%d%H%M%S")
    backup_path = Path(f"{db_path}.bak-harmony-cemetery-atlas-{ts}")
    shutil.copy2(db_path, backup_path)
    print(f"Backup: {backup_path}")

    con = sqlite3.connect(str(db_path))
    con.row_factory = sqlite3.Row
    cur = con.cursor()
    try:
        cur.execute("BEGIN IMMEDIATE")

        # 3. Schema discovery on cemeteries
        cur.execute("PRAGMA table_info(cemeteries)")
        cem_cols = [r["name"] for r in cur.fetchall()]
        if not cem_cols:
            raise AbortApply("ABORT: cemeteries table missing or has no columns")
        missing_cols = [c for c in INSERT_FIELDS if c not in cem_cols]
        if missing_cols:
            raise AbortApply(f"ABORT: cemeteries schema missing expected columns: {missing_cols}")

        # 4. Baseline gate
        base = spec["baseline_counts"]
        expect = spec["expected_post_counts"]
        pre = measure_counts(cur)
        for k, exp_pre in base.items():
            allowed = {exp_pre, expect[k]} if k == "cemeteries" else {exp_pre}
            if pre[k] not in allowed:
                raise AbortApply(f"ABORT: baseline count drift on {k}: measured={pre[k]}, expected={exp_pre}")

        # 5. Live places[89] gate + tamper cross-check
        new_row = spec["new_row"]
        place_id = int(new_row["place_id"])
        cur.execute("SELECT * FROM places WHERE place_id = ?", (place_id,))
        p89 = cur.fetchone()
        if p89 is None:
            raise AbortApply(f"ABORT: places.place_id = {place_id} not found in live DB")
        p89_dict = dict(p89)
        for field in PLACE89_LOCKED_FIELDS:
            if new_row[field] != p89_dict[field]:
                raise AbortApply(
                    f"ABORT: TAMPER/DRIFT on new_row.{field}={new_row[field]!r} vs live places[{place_id}].{field}={p89_dict[field]!r}"
                )

        # 6. Check existing place_id=89 and UNIQUE(name, state)
        cur.execute("SELECT * FROM cemeteries WHERE place_id = ?", (place_id,))
        existing_by_pid = [dict(r) for r in cur.fetchall()]

        cur.execute(
            "SELECT * FROM cemeteries WHERE name = ? AND state = ?",
            (new_row["name"], new_row["state"]),
        )
        existing_by_unique = [dict(r) for r in cur.fetchall()]

        if existing_by_pid:
            if pre["cemeteries"] != expect["cemeteries"]:
                raise AbortApply(
                    f"ABORT: surprise — place_id={place_id} row present while cemeteries={pre['cemeteries']} != {expect['cemeteries']}"
                )
            if len(existing_by_pid) != 1:
                raise AbortApply(f"ABORT: multiple cemeteries rows found for place_id={place_id}")
            cur_row = existing_by_pid[0]
            drifted = [
                f"{f}: db={cur_row.get(f)!r} != armed={new_row[f]!r}"
                for f in INSERT_FIELDS
                if cur_row.get(f) != new_row[f]
            ]
            if drifted:
                raise AbortApply("ABORT: existing place_id=89 row differs from armed spec: " + "; ".join(drifted))
            con.rollback()
            unchanged = ", ".join(f"{k}={pre[k]}" for k in COUNT_QUERIES if k != "cemeteries")
            print(
                f"APPLIED. 0 cemetery rows inserted (1 already present — already at post-state). "
                f"Post counts: cemeteries {pre['cemeteries']} (unchanged: {unchanged})"
            )
            return 0

        # Fresh apply path
        if pre["cemeteries"] != base["cemeteries"]:
            raise AbortApply(
                f"ABORT: surprise — no place_id={place_id} row found but cemeteries={pre['cemeteries']} != {base['cemeteries']}"
            )
        if existing_by_unique:
            raise AbortApply(
                f"ABORT: UNIQUE(name, state) collision for ({new_row['name']!r}, {new_row['state']!r}): existing={existing_by_unique}"
            )

        # Schema-discovered insert column order
        insert_cols = [c for c in cem_cols if c in INSERT_FIELDS]
        col_list = ", ".join(insert_cols)
        qmarks = ", ".join("?" for _ in insert_cols)
        vals = [new_row[c] for c in insert_cols]
        cur.execute(f"INSERT INTO cemeteries ({col_list}) VALUES ({qmarks})", vals)

        # Post-apply verification inside transaction
        post = measure_counts(cur)
        for k, exp_post in expect.items():
            if post[k] != exp_post:
                raise AbortApply(f"ABORT: post-count mismatch on {k}: got={post[k]}, expected={exp_post}")

        cur.execute("SELECT * FROM cemeteries WHERE place_id = ?", (place_id,))
        inserted = [dict(r) for r in cur.fetchall()]
        if len(inserted) != 1:
            raise AbortApply(f"ABORT: expected 1 inserted row for place_id={place_id}, found {len(inserted)}")
        for f in INSERT_FIELDS:
            if inserted[0][f] != new_row[f]:
                raise AbortApply(f"ABORT: post-insert verification failed on {f}: {inserted[0][f]!r} != {new_row[f]!r}")

        con.commit()
        unchanged = ", ".join(f"{k}={post[k]}" for k in COUNT_QUERIES if k != "cemeteries")
        print(
            f"APPLIED. 1 cemetery row inserted (0 already present). "
            f"Post counts: cemeteries {post['cemeteries']} (unchanged: {unchanged})"
        )
        return 0
    except AbortApply as exc:
        con.rollback()
        print(str(exc))
        return 2
    except BaseException:
        con.rollback()
        raise
    finally:
        con.close()


if __name__ == "__main__":
    raise SystemExit(main())
