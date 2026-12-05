#!/usr/bin/env python3
"""
Apply package photo-detach-2:
  - Detach 34 ruled person_photos links (Ruling Packet 2, 2026-12-04)
  - Clear 4 primary_person_id pointers to NULL in BOTH unified_photo_catalog
    AND photo_catalog (photos 2164, 629, 2084, 2342).

Safety invariants:
  - Backup-first beside target DB.
  - Verifies required package files and per-entry SHA-256 entry_digest before write.
  - Single BEGIN IMMEDIATE transaction with schema discovery & constraint pre-flight
    (parses sqlite_master CHECK(...) clauses on written/deleted tables).
  - Verifies biographical fingerprints on all 29 affected profiles.
  - Idempotent re-run reports ALREADY APPLIED with zero DB mutations.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import sqlite3
import sys
import time
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent.parent
DEFAULT_DB = REPO_ROOT / "preservation_output" / "genealogy_preservation.db"
DEFAULT_SPEC = HERE / "photo_detach_2_spec.json"

REQUIRED_FILES = (
    "SPEC.md",
    "photo_detach_2_spec.json",
    "register_detached_links.csv",
    "apply_photo_detach_2.py",
)

COUNT_TABLES = (
    "persons",
    "facts",
    "citations",
    "relationships",
    "sources",
    "person_photos",
    "person_obituaries",
    "personas",
    "person_persona_links",
    "fact_quality_flags",
    "cemeteries",
    "unified_photo_catalog",
    "photo_catalog",
)

WRITTEN_COLUMNS = {
    "unified_photo_catalog": ("primary_person_id",),
    "photo_catalog": ("primary_person_id",),
}
ALL_TOUCHED_TABLES = ("person_photos", "unified_photo_catalog", "photo_catalog")


def q(cur: sqlite3.Cursor, sql: str, params: tuple[Any, ...] = ()) -> list[Any]:
    return cur.execute(sql, params).fetchall()


def entry_digest(item: dict[str, Any]) -> str:
    slim = {k: v for k, v in item.items() if k != "entry_digest"}
    payload = json.dumps(slim, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def verify_spec_digests(spec: dict[str, Any]) -> None:
    for item in spec["links_to_detach"]:
        if entry_digest(item) != item["entry_digest"]:
            raise SystemExit(
                f"ABORT: tampered spec entry in links_to_detach: row_id={item.get('row_id')} "
                f"(person_id={item.get('person_id')}, photo_id={item.get('photo_id')}) fails entry_digest"
            )
    for item in spec["pointer_clears"]:
        if entry_digest(item) != item["entry_digest"]:
            raise SystemExit(
                f"ABORT: tampered spec entry in pointer_clears: photo_id={item.get('photo_id')} fails entry_digest"
            )
    for pid_s, item in spec["affected_profiles"].items():
        if entry_digest(item) != item["entry_digest"]:
            raise SystemExit(
                f"ABORT: tampered spec entry in affected_profiles: person_id={pid_s} fails entry_digest"
            )


def profile_fingerprint(cur: sqlite3.Cursor, pid: int) -> str:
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


# ---- Constraint pre-flight (carried from taxonomy-migration-1/2) -----------

def _check_bodies(sql: str) -> list[str]:
    bodies, low, i, n = [], sql.lower(), 0, len(sql)
    while True:
        j = low.find("check", i)
        if j < 0:
            return bodies
        if j > 0 and (low[j - 1].isalnum() or low[j - 1] == "_"):
            i = j + 5
            continue
        k = j + 5
        while k < n and sql[k] in " \t\r\n":
            k += 1
        if k >= n or sql[k] != "(":
            i = j + 5
            continue
        depth, in_str, m = 0, False, k
        while m < n:
            ch = sql[m]
            if in_str:
                if ch == "'":
                    if m + 1 < n and sql[m + 1] == "'":
                        m += 2
                        continue
                    in_str = False
            elif ch == "'":
                in_str = True
            elif ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
                if depth == 0:
                    break
            m += 1
        bodies.append(sql[k + 1:m])
        i = m + 1


def _parse_in_list(text: str) -> list[Any] | None:
    tokens, cur, in_str, i, n = [], "", False, 0, len(text)
    while i < n:
        ch = text[i]
        if in_str:
            cur += ch
            if ch == "'":
                if i + 1 < n and text[i + 1] == "'":
                    cur += "'"
                    i += 2
                    continue
                in_str = False
            i += 1
            continue
        if ch == "'":
            in_str = True
            cur += ch
        elif ch == ",":
            tokens.append(cur)
            cur = ""
        else:
            cur += ch
        i += 1
    if in_str:
        return None
    tokens.append(cur)
    vals: list[Any] = []
    for tok in tokens:
        tok = tok.strip()
        if len(tok) >= 2 and tok[0] == "'" and tok[-1] == "'":
            vals.append(tok[1:-1].replace("''", "'"))
        elif re.fullmatch(r"-?\d+", tok):
            vals.append(int(tok))
        else:
            return None
    return vals


def verify_schema_and_constraints(cur: sqlite3.Cursor, spec: dict[str, Any]) -> None:
    pp_info = q(cur, "PRAGMA table_info(person_photos)")
    upc_info = q(cur, "PRAGMA table_info(unified_photo_catalog)")
    pc_info = q(cur, "PRAGMA table_info(photo_catalog)")
    if not pp_info or not upc_info or not pc_info:
        raise SystemExit("ABORT: required table missing (person_photos / unified_photo_catalog / photo_catalog)")

    pp_cols = {r[1]: r for r in pp_info}
    upc_cols = {r[1]: r for r in upc_info}
    pc_cols = {r[1]: r for r in pc_info}

    for req in ("id", "person_id", "photo_id", "is_primary", "confidence_score"):
        if req not in pp_cols:
            raise SystemExit(f"ABORT: person_photos missing column {req}")
    for tbl_name, cols_map in (("unified_photo_catalog", upc_cols), ("photo_catalog", pc_cols)):
        for req in ("photo_id", "primary_person_id"):
            if req not in cols_map:
                raise SystemExit(f"ABORT: {tbl_name} missing column {req}")
        if int(cols_map["primary_person_id"][3]) != 0:
            raise SystemExit(f"ABORT: {tbl_name}.primary_person_id is NOT NULL; cannot set to NULL")

    written_values: dict[tuple[str, str], list[tuple[Any, str]]] = {}
    for ptr in spec["pointer_clears"]:
        written_values.setdefault(("unified_photo_catalog", "primary_person_id"), []).append(
            (ptr["post_primary_person_id"], f"photo {ptr['photo_id']} clear")
        )
        written_values.setdefault(("photo_catalog", "primary_person_id"), []).append(
            (ptr["post_primary_person_id"], f"photo {ptr['photo_id']} clear")
        )

    for table in ALL_TOUCHED_TABLES:
        row = cur.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone()
        if row is None or not row[0]:
            raise SystemExit(f"ABORT: pre-flight: no CREATE TABLE sql in sqlite_master for {table}")
        fields = WRITTEN_COLUMNS.get(table, ())
        allowed: dict[str, set[Any]] = {}
        for body in _check_bodies(row[0]):
            norm = re.sub(r'["`\[]([A-Za-z_][A-Za-z0-9_]*)["`\]]', r"\1", body)
            idents = set(re.findall(r"[A-Za-z_][A-Za-z0-9_]*", norm))
            touched = [c for c in fields if c in idents]
            mm = re.fullmatch(r"\s*([A-Za-z_][A-Za-z0-9_]*)\s+IN\s*\((.*)\)\s*", norm, re.S | re.I)
            if mm and mm.group(1) in fields:
                vals = _parse_in_list(mm.group(2))
                if vals is None:
                    raise SystemExit(
                        f"ABORT: pre-flight: unrecognized CHECK constraint on {table}.{mm.group(1)}: CHECK({body.strip()})"
                    )
                col = mm.group(1)
                allowed[col] = set(vals) if col not in allowed else (allowed[col] & set(vals))
            elif touched:
                raise SystemExit(
                    f"ABORT: pre-flight: unrecognized CHECK constraint on {table} "
                    f"(touches written column {', '.join(touched)}): CHECK({body.strip()})"
                )
        for col in fields:
            if col not in allowed:
                continue
            vals = allowed[col]
            for v, ctx in written_values.get((table, col), []):
                if v is not None and v not in vals:
                    raise SystemExit(
                        f"ABORT: pre-flight CHECK violation on {table}.{col}: value {v!r} ({ctx}) not in {sorted(vals, key=str)}"
                    )
        print(f"Pre-flight: {table} CREATE TABLE CHECK inspection passed ({len(_check_bodies(row[0]))} check bodies checked).")


def measure_counts(cur: sqlite3.Cursor) -> dict[str, int]:
    out = {t: int(q(cur, f"SELECT COUNT(*) FROM {t}")[0][0]) for t in COUNT_TABLES}
    out["upc_transcription_nonempty"] = int(
        q(cur, "SELECT COUNT(*) FROM unified_photo_catalog WHERE transcription IS NOT NULL AND TRIM(transcription) != ''")[0][0]
    )
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=str(DEFAULT_DB))
    ap.add_argument("--spec", default=str(DEFAULT_SPEC))
    args = ap.parse_args()

    for fname in REQUIRED_FILES:
        p = HERE / fname
        if not p.is_file():
            print(f"ABORT: required package file missing: {p}")
            return 2

    spec_path = Path(args.spec)
    if not spec_path.is_file():
        print(f"ABORT: spec file not found: {spec_path}")
        return 2
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    try:
        verify_spec_digests(spec)
    except SystemExit as exc:
        print(str(exc))
        return 2

    db_path = Path(args.db)
    if not db_path.is_file():
        print(f"ABORT: DB not found: {db_path}")
        return 2

    backup_path = db_path.with_name(f"{db_path.name}.bak-photo-detach-2-{time.strftime('%Y%m%d%H%M%S')}")
    shutil.copy2(db_path, backup_path)
    print(f"Backup: {backup_path}")

    con = sqlite3.connect(str(db_path))
    cur = con.cursor()
    try:
        cur.execute("BEGIN IMMEDIATE")
        verify_schema_and_constraints(cur, spec)

        base = spec["baseline_counts"]
        expect = spec["expected_post_counts"]
        pre = measure_counts(cur)
        for k, exp_v in base.items():
            allowed = {exp_v, expect[k]} if k == "person_photos" else {exp_v}
            if pre[k] not in allowed:
                raise SystemExit(f"ABORT: baseline/order gate mismatch on {k}: measured={pre[k]}, expected={exp_v}")

        # Verify affected profile biographical fingerprints
        for pid_s, ap_info in spec["affected_profiles"].items():
            pid = int(pid_s)
            if not q(cur, "SELECT 1 FROM persons WHERE person_id=?", (pid,)):
                raise SystemExit(f"ABORT: affected profile person_id={pid} missing")
            actual_fp = profile_fingerprint(cur, pid)
            if actual_fp != ap_info["bio_fingerprint"]:
                raise SystemExit(
                    f"ABORT: biographical fingerprint mismatch on person_id={pid}: "
                    f"got {actual_fp}, expected {ap_info['bio_fingerprint']}"
                )

        # Classify the 34 links
        to_delete: list[dict[str, Any]] = []
        already_detached = 0
        for link in spec["links_to_detach"]:
            row_id = int(link["row_id"])
            pid = int(link["person_id"])
            phid = int(link["photo_id"])
            is_prim = int(link["is_primary"])
            by_id = q(
                cur,
                "SELECT id, person_id, photo_id, is_primary, confidence_score FROM person_photos WHERE id=?",
                (row_id,),
            )
            if by_id:
                r_id, r_pid, r_ph, r_prim, r_conf = by_id[0]
                if (int(r_pid), int(r_ph), int(r_prim)) != (pid, phid, is_prim):
                    raise SystemExit(
                        f"ABORT: armed person_photos row_id={row_id} drift: "
                        f"got (person_id={r_pid}, photo_id={r_ph}, is_primary={r_prim}), "
                        f"expected (person_id={pid}, photo_id={phid}, is_primary={is_prim})"
                    )
                to_delete.append(link)
            else:
                by_pair = q(
                    cur,
                    "SELECT id, is_primary FROM person_photos WHERE person_id=? AND photo_id=?",
                    (pid, phid),
                )
                if by_pair:
                    raise SystemExit(
                        f"ABORT: link (person_id={pid}, photo_id={phid}) found at unexpected row_id={by_pair[0][0]} "
                        f"(armed row_id={row_id})"
                    )
                already_detached += 1

        # Classify the 4 pointer clears across BOTH catalogs
        to_clear: list[dict[str, Any]] = []
        already_cleared = 0
        for ptr in spec["pointer_clears"]:
            phid = int(ptr["photo_id"])
            exp_pre = int(ptr["expected_pre_primary_person_id"])
            upc_r = q(cur, "SELECT primary_person_id FROM unified_photo_catalog WHERE photo_id=?", (phid,))
            pc_r = q(cur, "SELECT primary_person_id FROM photo_catalog WHERE photo_id=?", (phid,))
            if not upc_r:
                raise SystemExit(f"ABORT: photo_id={phid} missing from unified_photo_catalog")
            if not pc_r:
                raise SystemExit(f"ABORT: photo_id={phid} missing from photo_catalog")
            upc_pid, pc_pid = upc_r[0][0], pc_r[0][0]
            if upc_pid == exp_pre and pc_pid == exp_pre:
                to_clear.append(ptr)
            elif upc_pid is None and pc_pid is None:
                already_cleared += 1
            else:
                raise SystemExit(
                    f"ABORT: pointer drift on photo_id={phid}: "
                    f"upc.primary_person_id={upc_pid!r}, pc.primary_person_id={pc_pid!r}, expected {exp_pre} or NULL in both"
                )

        if not to_delete and not to_clear:
            post = measure_counts(cur)
            for k, v in expect.items():
                if post[k] != v:
                    raise SystemExit(f"ABORT: post count {k}={post[k]}, expected {v}")
            con.rollback()
            print(
                f"ALREADY APPLIED. 0 links detached ({already_detached} already detached), "
                f"0 pointers cleared ({already_cleared} already cleared). "
                f"Post counts: person_photos {post['person_photos']}"
            )
            return 0

        if pre["person_photos"] != base["person_photos"] or already_detached != 0 or already_cleared != 0:
            raise SystemExit(
                f"ABORT: partial state detected: pre.person_photos={pre['person_photos']}, "
                f"already_detached={already_detached}, already_cleared={already_cleared}"
            )

        # Delete 34 person_photos rows
        for link in to_delete:
            cur.execute("DELETE FROM person_photos WHERE id=?", (int(link["row_id"]),))
            if cur.rowcount != 1:
                raise SystemExit(f"ABORT: DELETE affected {cur.rowcount} rows for row_id={link['row_id']}")

        # Clear 4 pointers in BOTH unified_photo_catalog and photo_catalog
        for ptr in to_clear:
            phid = int(ptr["photo_id"])
            cur.execute("UPDATE unified_photo_catalog SET primary_person_id=NULL WHERE photo_id=?", (phid,))
            if cur.rowcount != 1:
                raise SystemExit(f"ABORT: upc clear affected {cur.rowcount} rows for photo_id={phid}")
            cur.execute("UPDATE photo_catalog SET primary_person_id=NULL WHERE photo_id=?", (phid,))
            if cur.rowcount != 1:
                raise SystemExit(f"ABORT: pc clear affected {cur.rowcount} rows for photo_id={phid}")

        # Verify post-detach state inside transaction
        for pid_s, ap_info in spec["affected_profiles"].items():
            pid = int(pid_s)
            rem = sorted(r[0] for r in q(cur, "SELECT photo_id FROM person_photos WHERE person_id=?", (pid,)))
            exp_rem = sorted(ap_info["remaining_photo_ids_ordered"])
            if rem != exp_rem:
                raise SystemExit(f"ABORT: post-detach remaining mismatch on person_id={pid}: got {rem}, expected {exp_rem}")

        for ptr in spec["pointer_clears"]:
            phid = int(ptr["photo_id"])
            u_val = q(cur, "SELECT primary_person_id FROM unified_photo_catalog WHERE photo_id=?", (phid,))[0][0]
            p_val = q(cur, "SELECT primary_person_id FROM photo_catalog WHERE photo_id=?", (phid,))[0][0]
            if u_val is not None or p_val is not None:
                raise SystemExit(f"ABORT: pointer still non-NULL on photo_id={phid}: upc={u_val!r}, pc={p_val!r}")

        post = measure_counts(cur)
        for k, v in expect.items():
            if post[k] != v:
                raise SystemExit(f"ABORT: post count mismatch on {k}: got {post[k]}, expected {v}")

        con.commit()
        print(
            f"APPLIED. {len(to_delete)} links detached, {len(to_clear)} pointers cleared. "
            f"Post counts: person_photos {post['person_photos']} (full={json.dumps(post)})"
        )
        return 0
    except SystemExit as exc:
        con.rollback()
        print(str(exc))
        return 2
    except Exception as exc:
        con.rollback()
        print(f"ABORT: unexpected error: {exc}")
        return 2
    finally:
        con.close()


if __name__ == "__main__":
    raise SystemExit(main())
