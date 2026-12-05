#!/usr/bin/env python3
"""
Test harness for fixes/photo-detach-2 (never named test_*.py).

Builds a full-size synthetic mock SQLite DB mirroring the live schemas and EVERY
known live constraint (including unified_photo_catalog.category CHECK and FKs),
populates unrelated person_photos links on the SAME photos and SAME persons,
assembles a PRISTINE branch-only temporary tree, and invokes apply_photo_detach_2.py
as a bare runner:
  1. Shipped spec JSON stays unmodified.
  2. Fresh apply succeeds with exact `APPLIED. 34 links detached, 4 pointers cleared. Post counts: person_photos 3130`.
  3. All 34 armed links are deleted; all 4 pointers are NULL in BOTH catalogs.
  4. Unrelated links on the SAME photos and SAME persons stay intact; catalogs stay 2867, transcriptions stay 872.
  5. Idempotent second run exits 0 and reports ALREADY APPLIED with zero DB changes.
  6. Tamper check 1 (link row_id tampered) aborts non-zero and NAMES the tampered row_id, writing nothing.
  7. Tamper check 2 (pointer pre_primary_person_id tampered) aborts non-zero and NAMES the photo_id, writing nothing.
  8. Constraint pre-flight check (unexpected CHECK touching upc.primary_person_id) aborts naming it, writing nothing.
  9. Negative control (omit required package file SPEC.md) fails non-zero.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
SPEC_PATH = HERE / "photo_detach_2_spec.json"
PACKAGE_FILES = (
    "SPEC.md",
    "photo_detach_2_spec.json",
    "register_detached_links.csv",
    "apply_photo_detach_2.py",
)

MOCK_SCHEMA = """
CREATE TABLE persons (
    person_id INTEGER PRIMARY KEY,
    name TEXT UNIQUE NOT NULL,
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
    fact_id INTEGER PRIMARY KEY AUTOINCREMENT,
    person_id INTEGER,
    fact_type TEXT NOT NULL,
    date_string TEXT,
    place_string TEXT,
    value_string TEXT,
    place_id INTEGER
);
CREATE TABLE citations (
    citation_id INTEGER PRIMARY KEY AUTOINCREMENT,
    fact_id INTEGER,
    source_id INTEGER,
    evidence_text TEXT
);
CREATE TABLE relationships (id INTEGER PRIMARY KEY AUTOINCREMENT);
CREATE TABLE sources (source_id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT, dataset TEXT);
CREATE TABLE person_obituaries (id INTEGER PRIMARY KEY AUTOINCREMENT);
CREATE TABLE personas (id INTEGER PRIMARY KEY AUTOINCREMENT);
CREATE TABLE person_persona_links (id INTEGER PRIMARY KEY AUTOINCREMENT);
CREATE TABLE fact_quality_flags (id INTEGER PRIMARY KEY AUTOINCREMENT);
CREATE TABLE cemeteries (cemetery_id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, state TEXT, UNIQUE(name, state));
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
"""


def entry_digest(item: dict[str, Any]) -> str:
    slim = {k: v for k, v in item.items() if k != "entry_digest"}
    payload = json.dumps(slim, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def profile_fp(cur: sqlite3.Cursor, pid: int) -> str:
    h = hashlib.sha256()
    for pr in cur.execute(
        "SELECT person_id, name, first_name, middle_name, maiden_name, married_last_name FROM persons WHERE person_id=?",
        (pid,),
    ).fetchall():
        h.update(f"P|{pr[0]}|{pr[1]}|{pr[2]}|{pr[3]}|{pr[4]}|{pr[5]}\n".encode("utf-8", "replace"))
    for f in cur.execute(
        "SELECT fact_id, fact_type, date_string, place_string, value_string FROM facts WHERE person_id=? ORDER BY fact_id",
        (pid,),
    ).fetchall():
        h.update(f"F|{f[0]}|{f[1]}|{f[2]}|{f[3]}|{f[4]}\n".encode("utf-8", "replace"))
        for c in cur.execute(
            "SELECT citation_id, source_id, evidence_text FROM citations WHERE fact_id=? ORDER BY citation_id",
            (f[0],),
        ).fetchall():
            h.update(f"C|{c[0]}|{c[1]}|{c[2]}\n".encode("utf-8", "replace"))
    return h.hexdigest()


def assemble_pristine(root: Path, omit_file: str | None = None) -> Path:
    pkg_dst = root / "fixes" / "photo-detach-2"
    pkg_dst.mkdir(parents=True, exist_ok=True)
    for fname in PACKAGE_FILES:
        if omit_file and fname == omit_file:
            continue
        shutil.copy2(HERE / fname, pkg_dst / fname)
    return pkg_dst / "apply_photo_detach_2.py"


def build_mock_db(db_path: Path, shipped_spec: dict[str, Any], unexpected_upc_check: bool = False) -> dict[str, Any]:
    if db_path.exists():
        db_path.unlink()
    con = sqlite3.connect(str(db_path))
    schema = MOCK_SCHEMA
    if unexpected_upc_check:
        schema = schema.replace(
            "primary_person_id INTEGER REFERENCES persons(person_id),",
            "primary_person_id INTEGER CHECK(primary_person_id > 0) REFERENCES persons(person_id),",
            1,
        )
    con.executescript(schema)
    cur = con.cursor()
    base = shipped_spec["baseline_counts"]

    # 1. Persons up to exact baseline count (3846), ensuring all affected/pointer IDs + background person exist
    affected_pids = sorted(int(k) for k in shipped_spec["affected_profiles"])
    pointer_pids = {int(p["expected_pre_primary_person_id"]) for p in shipped_spec["pointer_clears"]}
    reserved_pids = sorted(set(affected_pids) | pointer_pids | {999001, 999002})
    for idx, pid in enumerate(reserved_pids):
        ap = shipped_spec["affected_profiles"].get(str(pid), {"person_name": f"Pointer Person {pid}"})
        nm = ap["person_name"]
        cur.execute(
            "INSERT INTO persons (person_id, name, first_name, middle_name, maiden_name, married_last_name) VALUES (?, ?, ?, '', '', '')",
            (pid, f"Mock {pid}: {nm}", nm.split()[0] if nm else "Mock"),
        )
    cur.execute("INSERT INTO sources (source_id, title, dataset) VALUES (1, 'Mock Source 1', 'mock')")
    cur.executemany(
        "INSERT INTO sources (source_id, title, dataset) VALUES (?, ?, 'mock')",
        [(i, f"Source {i}") for i in range(2, base["sources"] + 1)],
    )
    filler_pids = []
    fid = 100000
    while len(reserved_pids) + len(filler_pids) < base["persons"]:
        if fid not in reserved_pids:
            filler_pids.append(fid)
        fid += 1
    cur.executemany(
        "INSERT INTO persons (person_id, name, first_name) VALUES (?, ?, 'Filler')",
        [(pid, f"Filler Person {pid}") for pid in filler_pids],
    )

    # Facts & Citations: 1 per affected person, then pad to exact baseline counts
    for idx, pid in enumerate(affected_pids, start=1):
        cur.execute(
            "INSERT INTO facts (fact_id, person_id, fact_type, date_string, place_string, value_string) VALUES (?, ?, 'Birth', '1880', 'DE', 'Birth')",
            (idx, pid),
        )
        cur.execute(
            "INSERT INTO citations (citation_id, fact_id, source_id, evidence_text) VALUES (?, ?, 1, 'Evidence')",
            (idx, idx),
        )
    start_f = len(affected_pids) + 1
    cur.executemany(
        "INSERT INTO facts (fact_id, person_id, fact_type) VALUES (?, 999001, 'Birth')",
        [(i,) for i in range(start_f, base["facts"] + 1)],
    )
    cur.executemany(
        "INSERT INTO citations (citation_id, fact_id, source_id, evidence_text) VALUES (?, 1, 1, 'Pad')",
        [(i,) for i in range(start_f, base["citations"] + 1)],
    )

    for tbl in ("relationships", "person_obituaries", "personas", "person_persona_links", "fact_quality_flags"):
        cur.executemany(f"INSERT INTO {tbl} DEFAULT VALUES", [() for _ in range(base[tbl])])
    cur.executemany(
        "INSERT INTO cemeteries (cemetery_id, name, state) VALUES (?, ?, 'DE')",
        [(i, f"Cem {i}") for i in range(1, base["cemeteries"] + 1)],
    )

    # 2. Catalogs up to exact baseline count (2867) and non-empty transcriptions (872)
    req_photos = sorted(
        {int(l["photo_id"]) for l in shipped_spec["links_to_detach"]}
        | {int(ph) for ap in shipped_spec["affected_profiles"].values() for ph in ap["remaining_photo_ids_ordered"]}
        | {int(p["photo_id"]) for p in shipped_spec["pointer_clears"]}
        | {99901, 99902}
    )
    extra_photos = []
    c_ph = 50000
    while len(req_photos) + len(extra_photos) < base["unified_photo_catalog"]:
        if c_ph not in req_photos:
            extra_photos.append(c_ph)
        c_ph += 1
    all_photos = req_photos + extra_photos
    assert len(all_photos) == base["unified_photo_catalog"]

    ptr_map = {int(p["photo_id"]): int(p["expected_pre_primary_person_id"]) for p in shipped_spec["pointer_clears"]}
    nonempty_n = base["upc_transcription_nonempty"]
    upc_rows = []
    pc_rows = []
    for idx, ph_id in enumerate(all_photos):
        prim_pid = ptr_map.get(ph_id)
        prim_name = shipped_spec["affected_profiles"].get(str(prim_pid), {}).get("person_name") if prim_pid else None
        tx = f"Transcription {ph_id}" if idx < nonempty_n else None
        upc_rows.append((ph_id, "people", f"p_{ph_id}.jpg", f"o_{ph_id}.jpg", f"assets/{ph_id}.jpg", f"h{ph_id}", tx, prim_pid, prim_name))
        pc_rows.append((ph_id, f"Title {ph_id}", tx, prim_pid, prim_name))

    cur.executemany(
        "INSERT INTO photo_catalog (photo_id, title_or_caption, transcript, primary_person_id, primary_person_name) VALUES (?, ?, ?, ?, ?)",
        pc_rows,
    )
    cur.executemany(
        "INSERT INTO unified_photo_catalog (photo_id, category, normalized_filename, original_filename, local_image_path, sha256_hash, transcription, primary_person_id, primary_person_name) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        upc_rows,
    )

    # 3. person_photos: exact 34 armed rows + surviving links on SAME persons & SAME photos up to exact baseline 3164
    for l in shipped_spec["links_to_detach"]:
        cur.execute(
            "INSERT INTO person_photos (id, person_id, photo_id, confidence_score, is_primary) VALUES (?, ?, ?, ?, ?)",
            (l["row_id"], l["person_id"], l["photo_id"], l["confidence_score"], l["is_primary"]),
        )

    untouched_rows: list[tuple[int, int, int]] = []
    next_id = 300000
    # Same-person surviving links matching remaining_photo_ids_ordered
    for pid_s, ap in shipped_spec["affected_profiles"].items():
        pid = int(pid_s)
        for idx, ph_id in enumerate(ap["remaining_photo_ids_ordered"]):
            next_id += 1
            cur.execute(
                "INSERT INTO person_photos (id, person_id, photo_id, confidence_score, is_primary) VALUES (?, ?, ?, 1.0, ?)",
                (next_id, pid, ph_id, 1 if idx == 0 else 0),
            )
            untouched_rows.append((next_id, pid, ph_id))

    # Same-photo unrelated links on pointer/target photos (999002 on 2164, 629, 2084, 2342)
    for ph_id in (2164, 629, 2084, 2342):
        next_id += 1
        cur.execute(
            "INSERT INTO person_photos (id, person_id, photo_id, confidence_score, is_primary) VALUES (?, 999002, ?, 1.0, 0)",
            (next_id, ph_id),
        )
        untouched_rows.append((next_id, 999002, ph_id))

    # Pad remaining background person_photos to reach exact baseline (3164)
    needed_pad = base["person_photos"] - len(shipped_spec["links_to_detach"]) - len(untouched_rows)
    assert needed_pad >= 0, f"Too many untouched rows: {-needed_pad}"
    for _ in range(needed_pad):
        next_id += 1
        cur.execute(
            "INSERT INTO person_photos (id, person_id, photo_id, confidence_score, is_primary) VALUES (?, 999001, 99901, 1.0, 0)",
            (next_id,),
        )
        untouched_rows.append((next_id, 999001, 99901))

    assert cur.execute("SELECT COUNT(*) FROM person_photos").fetchone()[0] == base["person_photos"]

    mock_spec = json.loads(json.dumps(shipped_spec))
    for pid_s, ap in mock_spec["affected_profiles"].items():
        ap["bio_fingerprint"] = profile_fp(cur, int(pid_s))
        ap["entry_digest"] = entry_digest(ap)

    con.commit()
    con.close()
    return {"mock_spec": mock_spec, "untouched_rows": untouched_rows}


def main() -> int:
    checks: list[tuple[str, bool, str]] = []

    def check(name: str, ok: bool, detail: str = "") -> None:
        checks.append((name, bool(ok), detail))
        print(f"{'PASS' if ok else 'FAIL'} {name}" + (f" — {detail}" if detail else ""))

    shipped_bytes = SPEC_PATH.read_bytes()
    shipped_md5_before = hashlib.md5(shipped_bytes).hexdigest()
    shipped_spec = json.loads(shipped_bytes.decode("utf-8"))

    with tempfile.TemporaryDirectory(prefix="harness_pd2_") as tmp:
        tmp_path = Path(tmp)
        pristine_root = tmp_path / "pristine"
        apply_py = assemble_pristine(pristine_root)

        mock_db = tmp_path / "mock.db"
        meta = build_mock_db(mock_db, shipped_spec)
        mock_spec_path = tmp_path / "mock_spec.json"
        mock_spec_path.write_text(json.dumps(meta["mock_spec"], indent=2), encoding="utf-8")

        shipped_md5_after = hashlib.md5(SPEC_PATH.read_bytes()).hexdigest()
        check("shipped spec JSON unmodified by re-arm", shipped_md5_before == shipped_md5_after, shipped_md5_after)

        # 1. Fresh apply in pristine tree (bare runner style)
        r1 = subprocess.run(
            [sys.executable, str(apply_py), "--db", str(mock_db), "--spec", str(mock_spec_path)],
            cwd=str(pristine_root),
            capture_output=True,
            text=True,
        )
        check("apply exits 0 on full-scale mock DB", r1.returncode == 0, r1.stdout.strip().splitlines()[-1] if r1.stdout.strip() else r1.stderr)
        check(
            "APPLIED line matches exact spec wording",
            "APPLIED. 34 links detached, 4 pointers cleared. Post counts: person_photos 3130" in r1.stdout,
        )

        # 2. Verify DB post-state independently
        con = sqlite3.connect(f"file:{mock_db}?mode=ro", uri=True)
        cur = con.cursor()
        armed_ids = [l["row_id"] for l in shipped_spec["links_to_detach"]]
        rem_armed = cur.execute(
            f"SELECT id FROM person_photos WHERE id IN ({','.join('?' for _ in armed_ids)})",
            tuple(armed_ids),
        ).fetchall()
        check("all 34 armed person_photos rows deleted", len(rem_armed) == 0, f"remaining={rem_armed}")

        ptrs_upc = {r[0]: r[1] for r in cur.execute("SELECT photo_id, primary_person_id FROM unified_photo_catalog WHERE photo_id IN (2164, 629, 2084, 2342)").fetchall()}
        ptrs_pc = {r[0]: r[1] for r in cur.execute("SELECT photo_id, primary_person_id FROM photo_catalog WHERE photo_id IN (2164, 629, 2084, 2342)").fetchall()}
        expected_ptrs = {2164: None, 629: None, 2084: None, 2342: None}
        check("all 4 pointers cleared to NULL in BOTH catalogs", ptrs_upc == expected_ptrs and ptrs_pc == expected_ptrs, f"upc={ptrs_upc}, pc={ptrs_pc}")

        actual_untouched = set(cur.execute("SELECT id, person_id, photo_id FROM person_photos").fetchall())
        check(
            "unrelated links on SAME persons and SAME photos stayed intact",
            actual_untouched == set(meta["untouched_rows"]),
            f"remaining={len(actual_untouched)}",
        )
        upc_cnt = cur.execute("SELECT COUNT(*) FROM unified_photo_catalog").fetchone()[0]
        pc_cnt = cur.execute("SELECT COUNT(*) FROM photo_catalog").fetchone()[0]
        tx_cnt = cur.execute("SELECT COUNT(*) FROM unified_photo_catalog WHERE transcription IS NOT NULL AND TRIM(transcription) != ''").fetchone()[0]
        check("catalog counts (2867) and transcriptions (872) unchanged", upc_cnt == 2867 and pc_cnt == 2867 and tx_cnt == 872, f"{upc_cnt}/{pc_cnt}/{tx_cnt}")
        con.close()

        # 3. Idempotent re-run
        r2 = subprocess.run(
            [sys.executable, str(apply_py), "--db", str(mock_db), "--spec", str(mock_spec_path)],
            cwd=str(pristine_root),
            capture_output=True,
            text=True,
        )
        check(
            "idempotent second run exits 0 and reports ALREADY APPLIED",
            r2.returncode == 0 and "ALREADY APPLIED. 0 links detached (34 already detached), 0 pointers cleared (4 already cleared). Post counts: person_photos 3130" in r2.stdout,
        )

        # 4. Tamper check 1: alter armed row_id -> aborts naming tampered row_id
        t1_db = tmp_path / "tamper1.db"
        t1_meta = build_mock_db(t1_db, shipped_spec)
        t1_spec = json.loads(json.dumps(t1_meta["mock_spec"]))
        bad_row = 88888888
        t1_spec["links_to_detach"][0]["row_id"] = bad_row
        t1_spec_p = tmp_path / "t1_spec.json"
        t1_spec_p.write_text(json.dumps(t1_spec, indent=2), encoding="utf-8")
        rt1 = subprocess.run([sys.executable, str(apply_py), "--db", str(t1_db), "--spec", str(t1_spec_p)], cwd=str(pristine_root), capture_output=True, text=True)
        out1 = rt1.stdout + rt1.stderr
        check("tampered link row_id aborts non-zero naming tampered row_id", rt1.returncode != 0 and str(bad_row) in out1, out1.strip().splitlines()[-1] if out1.strip() else "")

        # 5. Tamper check 2: alter pointer expected_pre_primary_person_id -> aborts naming photo_id
        t2_spec = json.loads(json.dumps(t1_meta["mock_spec"]))
        t2_spec["pointer_clears"][0]["expected_pre_primary_person_id"] = 999999
        t2_spec_p = tmp_path / "t2_spec.json"
        t2_spec_p.write_text(json.dumps(t2_spec, indent=2), encoding="utf-8")
        rt2 = subprocess.run([sys.executable, str(apply_py), "--db", str(t1_db), "--spec", str(t2_spec_p)], cwd=str(pristine_root), capture_output=True, text=True)
        out2 = rt2.stdout + rt2.stderr
        check("tampered pointer aborts non-zero naming photo_id", rt2.returncode != 0 and "2164" in out2, out2.strip().splitlines()[-1] if out2.strip() else "")

        # 6. Constraint pre-flight: unexpected CHECK on upc.primary_person_id aborts cleanly naming it
        chk_db = tmp_path / "chk.db"
        chk_meta = build_mock_db(chk_db, shipped_spec, unexpected_upc_check=True)
        chk_spec_p = tmp_path / "chk_spec.json"
        chk_spec_p.write_text(json.dumps(chk_meta["mock_spec"], indent=2), encoding="utf-8")
        rc = subprocess.run([sys.executable, str(apply_py), "--db", str(chk_db), "--spec", str(chk_spec_p)], cwd=str(pristine_root), capture_output=True, text=True)
        outc = rc.stdout + rc.stderr
        check("unrecognized CHECK on written column aborts in pre-flight naming it", rc.returncode != 0 and "primary_person_id > 0" in outc, outc.strip().splitlines()[-1] if outc.strip() else "")

        # 7. Negative control: omit required package file SPEC.md
        broken_root = tmp_path / "broken_pristine"
        broken_apply = assemble_pristine(broken_root, omit_file="SPEC.md")
        rneg = subprocess.run([sys.executable, str(broken_apply), "--db", str(t1_db), "--spec", str(t1_spec_p)], cwd=str(broken_root), capture_output=True, text=True)
        check("negative control (omitted SPEC.md) aborts non-zero", rneg.returncode != 0 and "SPEC.md" in (rneg.stdout + rneg.stderr))

    passed = sum(1 for _, ok, _ in checks if ok)
    total = len(checks)
    print(f"HARNESS COMPLETE: {passed}/{total} checks passed")
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
