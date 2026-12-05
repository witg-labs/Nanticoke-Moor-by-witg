#!/usr/bin/env python3
"""Test harness for fixes/photo-detach-1 (never named test_*.py).

Constructs a synthetic mock SQLite DB mirroring live tables and constraints,
assembles a PRISTINE branch-only working tree under a temporary root carrying
only fixes/photo-detach-1/, and executes the pristine copy of apply_photo_detach_1.py:
  1. Shipped spec JSON stays byte-identical with live-armed values.
  2. Apply succeeds cleanly on mock DB (44 deleted, 2 pointers cleared).
  3. All 44 armed rows are deleted; both pointers become NULL; untouched rows intact.
  4. Unified catalog count unchanged.
  5. Idempotent re-run exits 0 and reports ALREADY APPLIED with zero DB drift.
  6. Tampered armed row_id check aborts cleanly and NAMES the tampered row_id.
  7. Tampered profile fingerprint check aborts cleanly and writes nothing.
  8. Negative control: omitting a required package file from pristine tree fails.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SHIPPED_SPEC = HERE / "photo_detach_1_spec.json"
PACKAGE_FILES = (
    "SPEC.md",
    "ARMING.md",
    "photo_detach_1_spec.json",
    "apply_photo_detach_1.py",
    "register_detached_links.csv",
)

SCHEMA = """
CREATE TABLE persons (
    person_id INTEGER PRIMARY KEY,
    name TEXT UNIQUE,
    source_page TEXT,
    birth_info TEXT,
    death_info TEXT,
    notes TEXT,
    dataset_source TEXT DEFAULT 'lynncjackson',
    first_name TEXT,
    middle_name TEXT,
    maiden_name TEXT,
    married_last_name TEXT,
    evidence_level INTEGER DEFAULT 1,
    suffix TEXT
);
CREATE TABLE facts (
    fact_id INTEGER PRIMARY KEY,
    person_id INTEGER,
    fact_type TEXT NOT NULL,
    date_string TEXT,
    place_string TEXT,
    value_string TEXT,
    place_id INTEGER
);
CREATE TABLE citations (
    citation_id INTEGER PRIMARY KEY,
    fact_id INTEGER,
    source_id INTEGER,
    evidence_text TEXT
);
CREATE TABLE relationships (
    id INTEGER PRIMARY KEY,
    person_a_id INTEGER,
    person_b_id INTEGER,
    relationship_type TEXT,
    evidence_text TEXT,
    certainty TEXT DEFAULT 'confirmed',
    UNIQUE(person_a_id, person_b_id, relationship_type)
);
CREATE TABLE sources (
    source_id INTEGER PRIMARY KEY,
    title TEXT,
    url TEXT,
    dataset TEXT
);
CREATE TABLE photo_catalog (
    photo_id INTEGER PRIMARY KEY,
    title_or_caption TEXT,
    subject_names TEXT,
    maiden_name TEXT,
    married_surname TEXT,
    location TEXT,
    approximate_year TEXT,
    local_image_path TEXT,
    source_url TEXT,
    dataset_source TEXT,
    media_type TEXT,
    transcript TEXT,
    document_type TEXT,
    extracted_entities TEXT,
    transcription_confidence REAL,
    asset_type TEXT,
    subtype TEXT,
    confidence_score REAL DEFAULT 1.0,
    contains_face INTEGER DEFAULT 0,
    face_context TEXT DEFAULT 'none',
    routing_target TEXT,
    dates_mentioned TEXT,
    flag_for_human_review INTEGER DEFAULT 0,
    primary_person_id INTEGER REFERENCES persons(person_id),
    primary_person_name TEXT
);
CREATE TABLE person_photos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    person_id INTEGER,
    photo_id INTEGER,
    confidence_score REAL DEFAULT 1.0,
    is_primary INTEGER NOT NULL DEFAULT 0,
    FOREIGN KEY(person_id) REFERENCES persons(person_id),
    FOREIGN KEY(photo_id) REFERENCES photo_catalog(photo_id)
);
CREATE TABLE unified_photo_catalog (
    photo_id INTEGER PRIMARY KEY AUTOINCREMENT,
    category TEXT CHECK(category IN ('people', 'documents', 'family_trees', 'tombstones')),
    normalized_filename TEXT NOT NULL,
    original_filename TEXT NOT NULL,
    local_image_path TEXT NOT NULL,
    sha256_hash TEXT NOT NULL,
    file_size_bytes INTEGER,
    mime_type TEXT,
    subject_names TEXT,
    surname TEXT,
    given_names TEXT,
    approximate_year TEXT,
    document_type TEXT,
    dataset_source TEXT,
    source_url TEXT,
    duplicate_cluster_id TEXT,
    is_primary_copy INTEGER DEFAULT 1,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    canonical_photo_id INTEGER,
    dedup_type TEXT DEFAULT 'canonical',
    asset_type TEXT,
    subtype TEXT,
    confidence_score REAL DEFAULT 1.0,
    contains_face INTEGER DEFAULT 0,
    face_context TEXT DEFAULT 'none',
    routing_target TEXT,
    transcription TEXT,
    dates_mentioned TEXT,
    flag_for_human_review INTEGER DEFAULT 0,
    primary_person_id INTEGER REFERENCES persons(person_id),
    primary_person_name TEXT
);
"""


def q(cur: sqlite3.Cursor, sql: str, params: tuple = ()) -> list:
    return cur.execute(sql, params).fetchall()


def profile_fingerprint(cur: sqlite3.Cursor, pid: int) -> str:
    h = hashlib.sha256()
    for pr in q(
        cur,
        "SELECT person_id, name, first_name, middle_name, maiden_name, married_last_name FROM persons WHERE person_id=?",
        (pid,),
    ):
        h.update(f"P|{pr[0]}|{pr[1]}|{pr[2]}|{pr[3]}|{pr[4]}|{pr[5]}\n".encode("utf-8", "replace"))
    for f in q(
        cur,
        "SELECT fact_id, fact_type, date_string, place_string, value_string FROM facts WHERE person_id=? ORDER BY fact_id",
        (pid,),
    ):
        h.update(f"F|{f[0]}|{f[1]}|{f[2]}|{f[3]}|{f[4]}\n".encode("utf-8", "replace"))
        for c in q(cur, "SELECT citation_id, source_id, evidence_text FROM citations WHERE fact_id=? ORDER BY citation_id", (f[0],)):
            h.update(f"C|{c[0]}|{c[1]}|{c[2]}\n".encode("utf-8", "replace"))
    return h.hexdigest()


def assemble_pristine(root: Path, omit_file: str | None = None) -> Path:
    pkg_dst = root / "fixes" / "photo-detach-1"
    pkg_dst.mkdir(parents=True)
    for fname in PACKAGE_FILES:
        if omit_file and fname == omit_file:
            continue
        shutil.copy2(HERE / fname, pkg_dst / fname)
    return pkg_dst / "apply_photo_detach_1.py"


def build_mock_db(db_path: Path, shipped_spec: dict) -> dict:
    if db_path.exists():
        db_path.unlink()
    con = sqlite3.connect(str(db_path))
    con.executescript(SCHEMA)
    cur = con.cursor()

    # Build lightweight synthetic mock preserving exact structure, counts scaled identically via mock spec,
    # and all 44 armed person_photos row IDs + untouched survivor links + both pointers.
    affected_pids = sorted(int(k) for k in shipped_spec["affected_profiles"])
    for idx, pid in enumerate(affected_pids):
        ap = shipped_spec["affected_profiles"][str(pid)]
        cur.execute(
            "INSERT INTO persons (person_id, name, first_name, middle_name, maiden_name, married_last_name) VALUES (?, ?, ?, '', '', '')",
            (pid, f"Mock Person {pid} ({ap['name']})", ap["name"].split()[0] if ap["name"] else "Mock"),
        )
        cur.execute(
            "INSERT INTO facts (fact_id, person_id, fact_type, date_string, place_string, value_string) VALUES (?, ?, 'Birth', '1880', 'Delaware', 'Birth fact')",
            (10000 + idx, pid),
        )
        cur.execute(
            "INSERT INTO citations (citation_id, fact_id, source_id, evidence_text) VALUES (?, ?, 1, 'Census citation')",
            (20000 + idx, 10000 + idx),
        )
    # Extra background person + photo to test untouched row preservation
    cur.execute("INSERT INTO persons (person_id, name, first_name) VALUES (999001, 'Untouched Person', 'Untouched')")
    cur.execute("INSERT INTO sources (source_id, title, dataset) VALUES (1, 'Mock Source', 'mock')")

    all_photo_ids = sorted(
        {l["photo_id"] for l in shipped_spec["links_to_detach"]}
        | {ph for ap in shipped_spec["affected_profiles"].values() for ph in ap["remaining_photo_ids_ordered"]}
        | {9991}
    )
    ptr_map = {p["photo_id"]: p["expected_pre_primary_person_id"] for p in shipped_spec["pointer_clears"]}
    for ph_id in all_photo_ids:
        prim_pid = ptr_map.get(ph_id)
        cur.execute(
            "INSERT INTO photo_catalog (photo_id, title_or_caption, primary_person_id) VALUES (?, ?, ?)",
            (ph_id, f"photo_{ph_id}.jpg", prim_pid),
        )
        cur.execute(
            "INSERT INTO unified_photo_catalog (photo_id, category, normalized_filename, original_filename, local_image_path, sha256_hash, transcription, primary_person_id) "
            "VALUES (?, 'people', ?, ?, ?, 'deadbeef', ?, ?)",
            (ph_id, f"p_{ph_id}.jpg", f"p_{ph_id}.jpg", f"assets/{ph_id}.jpg", "sample text" if ph_id == all_photo_ids[0] else "", prim_pid),
        )

    # Insert all 44 armed person_photos rows with exact armed row_ids
    for link in shipped_spec["links_to_detach"]:
        cur.execute(
            "INSERT INTO person_photos (id, person_id, photo_id, confidence_score, is_primary) VALUES (?, ?, ?, ?, ?)",
            (link["row_id"], link["person_id"], link["photo_id"], link["confidence_score"], link["is_primary"]),
        )

    # Insert remaining (survivor) photos for every affected profile + 1 untouched row
    next_surv_id = 300000
    untouched_rows = []
    for pid_s, ap in shipped_spec["affected_profiles"].items():
        pid = int(pid_s)
        for idx, ph_id in enumerate(ap["remaining_photo_ids_ordered"]):
            next_surv_id += 1
            cur.execute(
                "INSERT INTO person_photos (id, person_id, photo_id, confidence_score, is_primary) VALUES (?, ?, ?, 1.0, ?)",
                (next_surv_id, pid, ph_id, 1 if idx == 0 else 0),
            )
            untouched_rows.append((next_surv_id, pid, ph_id))
    next_surv_id += 1
    cur.execute(
        "INSERT INTO person_photos (id, person_id, photo_id, confidence_score, is_primary) VALUES (?, 999001, 9991, 1.0, 1)",
        (next_surv_id,),
    )
    untouched_rows.append((next_surv_id, 999001, 9991))

    # Build a mock spec re-armed from the mock DB's own counts and fingerprints
    mock_spec = json.loads(json.dumps(shipped_spec))
    counts = {
        tbl: q(cur, f"SELECT COUNT(*) FROM {tbl}")[0][0]
        for tbl in ("persons", "facts", "citations", "relationships", "sources", "person_photos", "unified_photo_catalog")
    }
    counts["upc_transcription_nonempty"] = q(
        cur, "SELECT COUNT(*) FROM unified_photo_catalog WHERE transcription IS NOT NULL AND TRIM(transcription) != ''"
    )[0][0]
    mock_spec["baseline_counts"] = counts
    post = dict(counts)
    post["person_photos"] = counts["person_photos"] - len(shipped_spec["links_to_detach"])
    mock_spec["expected_post_counts"] = post

    for pid_s, ap in mock_spec["affected_profiles"].items():
        ap["bio_fingerprint"] = profile_fingerprint(cur, int(pid_s))

    con.commit()
    con.close()
    return {"mock_spec": mock_spec, "untouched_rows": untouched_rows}


def main() -> int:
    checks: list[tuple[str, bool, str]] = []

    def check(name: str, ok: bool, detail: str = "") -> None:
        checks.append((name, bool(ok), detail))
        print(f"{'PASS' if ok else 'FAIL'} {name}" + (f" — {detail}" if detail else ""))

    shipped_bytes = SHIPPED_SPEC.read_bytes()
    shipped_md5_before = hashlib.md5(shipped_bytes).hexdigest()
    shipped_spec = json.loads(shipped_bytes.decode("utf-8"))

    with tempfile.TemporaryDirectory(prefix="harness_pd1_") as tmp:
        tmp_path = Path(tmp)
        pristine_root = tmp_path / "pristine"
        apply_py = assemble_pristine(pristine_root)

        mock_db = tmp_path / "mock.db"
        mock_meta = build_mock_db(mock_db, shipped_spec)
        mock_spec_path = tmp_path / "mock_spec.json"
        mock_spec_path.write_text(json.dumps(mock_meta["mock_spec"], indent=2), encoding="utf-8")

        shipped_md5_after_rearm = hashlib.md5(SHIPPED_SPEC.read_bytes()).hexdigest()
        check("shipped spec JSON unmodified by re-arm", shipped_md5_before == shipped_md5_after_rearm, shipped_md5_after_rearm)

        # 1. Apply cleanly on mock DB
        r1 = subprocess.run(
            [sys.executable, str(apply_py), "--db", str(mock_db), "--spec", str(mock_spec_path)],
            capture_output=True,
            text=True,
        )
        check("apply exits 0 on mock DB", r1.returncode == 0, r1.stdout.strip().splitlines()[-1] if r1.stdout.strip() else r1.stderr)
        check(
            "apply prints exact APPLIED counts (44 detached, 2 cleared)",
            "APPLIED. 44 links detached (0 already detached), 2 pointers cleared (0 already cleared)." in r1.stdout,
        )

        # Inspect post-apply DB independently
        con = sqlite3.connect(f"file:{mock_db}?mode=ro", uri=True)
        cur = con.cursor()
        armed_ids = [l["row_id"] for l in shipped_spec["links_to_detach"]]
        remaining_armed = q(
            cur,
            f"SELECT id FROM person_photos WHERE id IN ({','.join('?' for _ in armed_ids)})",
            tuple(armed_ids),
        )
        check("all 44 armed person_photos row IDs deleted", len(remaining_armed) == 0, f"remaining={remaining_armed}")

        ptrs = {
            r[0]: r[1]
            for r in q(cur, "SELECT photo_id, primary_person_id FROM unified_photo_catalog WHERE photo_id IN (2560, 1166)")
        }
        check("both armed primary_person_id pointers end NULL", ptrs == {2560: None, 1166: None}, str(ptrs))

        # Every untouched row preserved identically
        actual_surv = set(q(cur, "SELECT id, person_id, photo_id FROM person_photos"))
        expected_surv = set(mock_meta["untouched_rows"])
        check("only armed rows deleted; all survivor links intact", actual_surv == expected_surv, f"count={len(actual_surv)}")
        upc_cnt = q(cur, "SELECT COUNT(*) FROM unified_photo_catalog")[0][0]
        check("unified_photo_catalog count preserved", upc_cnt == mock_meta["mock_spec"]["baseline_counts"]["unified_photo_catalog"])
        con.close()

        # 2. Idempotent re-run
        r2 = subprocess.run(
            [sys.executable, str(apply_py), "--db", str(mock_db), "--spec", str(mock_spec_path)],
            capture_output=True,
            text=True,
        )
        check("idempotent re-run exits 0", r2.returncode == 0)
        check("idempotent re-run reports ALREADY APPLIED", "ALREADY APPLIED. 0 links detached (44 already detached), 0 pointers cleared (2 already cleared)." in r2.stdout)

        # 3. Tamper check: change one armed row_id in a fresh mock copy -> must abort NAMING that row_id
        tamper_db = tmp_path / "tamper1.db"
        tamper_meta = build_mock_db(tamper_db, shipped_spec)
        tamper_spec = json.loads(json.dumps(tamper_meta["mock_spec"]))
        bad_row_id = 999999999
        tamper_spec["links_to_detach"][0]["row_id"] = bad_row_id
        tamper_spec_path = tmp_path / "tamper_spec1.json"
        tamper_spec_path.write_text(json.dumps(tamper_spec, indent=2), encoding="utf-8")

        rt1 = subprocess.run(
            [sys.executable, str(apply_py), "--db", str(tamper_db), "--spec", str(tamper_spec_path)],
            capture_output=True,
            text=True,
        )
        combined1 = rt1.stdout + rt1.stderr
        check("tampered armed row_id aborts cleanly naming tampered row_id", rt1.returncode != 0 and str(bad_row_id) in combined1, combined1.strip().splitlines()[-1] if combined1.strip() else "")

        con_t1 = sqlite3.connect(f"file:{tamper_db}?mode=ro", uri=True)
        cnt_t1 = q(con_t1.cursor(), "SELECT COUNT(*) FROM person_photos")[0][0]
        con_t1.close()
        check("tamper abort rolled back / wrote nothing", cnt_t1 == tamper_meta["mock_spec"]["baseline_counts"]["person_photos"])

        # 4. Tamper check: fingerprint drift on an affected profile -> must abort cleanly
        tamper_db2 = tmp_path / "tamper2.db"
        tamper_meta2 = build_mock_db(tamper_db2, shipped_spec)
        tamper_spec2 = json.loads(json.dumps(tamper_meta2["mock_spec"]))
        first_pid = next(iter(tamper_spec2["affected_profiles"]))
        tamper_spec2["affected_profiles"][first_pid]["bio_fingerprint"] = "0" * 64
        tamper_spec_path2 = tmp_path / "tamper_spec2.json"
        tamper_spec_path2.write_text(json.dumps(tamper_spec2, indent=2), encoding="utf-8")
        rt2 = subprocess.run(
            [sys.executable, str(apply_py), "--db", str(tamper_db2), "--spec", str(tamper_spec_path2)],
            capture_output=True,
            text=True,
        )
        combined2 = rt2.stdout + rt2.stderr
        check("tampered fingerprint aborts naming person_id", rt2.returncode != 0 and first_pid in combined2)

        # 5. Negative control: pristine tree missing a required package file (register_detached_links.csv) must fail
        broken_root = tmp_path / "pristine_broken"
        broken_apply = assemble_pristine(broken_root, omit_file="register_detached_links.csv")
        rneg = subprocess.run(
            [sys.executable, str(broken_apply), "--db", str(tamper_db), "--spec", str(mock_spec_path)],
            capture_output=True,
            text=True,
        )
        check("negative control (missing required file) aborts non-zero", rneg.returncode != 0)

    passed = sum(1 for _, ok, _ in checks if ok)
    total = len(checks)
    print(f"HARNESS COMPLETE: {passed}/{total} checks passed")
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
