#!/usr/bin/env python3
"""
Test harness for fixes/harmony-cemetery-atlas (never named test_*.py).

Constructs a synthetic mock SQLite DB mirroring live schema including
`cemeteries` UNIQUE(name, state), assembles a PRISTINE branch-only working tree
containing only fixes/harmony-cemetery-atlas/, and invokes apply_harmony_cemetery.py
as a bare runner:
  1. Shipped spec file passes integrity check and matches armed values.
  2. Fresh apply inserts the Harmony row with every armed field matching spec.
  3. Idempotent re-run inserts 0 rows and keeps cemeteries = 14.
  4. Tamper check: altering `new_row.name` in a spec copy aborts non-zero and
     NAMES the tampered field & value (`name`), leaving DB untouched.
  5. UNIQUE(name, state) collision check aborts cleanly without inserting.
  6. Negative control: removing one required package file (`SPEC.md`) from a
     pristine copy causes the runner to fail non-zero.
"""

from __future__ import annotations

import json
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SPEC_PATH = HERE / "harmony_cemetery_spec.json"
PACKAGE_FILES = (
    "SPEC.md",
    "ARMING.md",
    "harmony_cemetery_spec.json",
    "apply_harmony_cemetery.py",
)

MOCK_SCHEMA = """
CREATE TABLE persons (
    person_id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT UNIQUE NOT NULL
);
CREATE TABLE facts (
    fact_id INTEGER PRIMARY KEY AUTOINCREMENT,
    person_id INTEGER,
    fact_type TEXT NOT NULL,
    place_id INTEGER
);
CREATE TABLE citations (
    citation_id INTEGER PRIMARY KEY AUTOINCREMENT,
    fact_id INTEGER,
    source_id INTEGER
);
CREATE TABLE relationships (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    person_a_id INTEGER,
    person_b_id INTEGER,
    relationship_type TEXT
);
CREATE TABLE sources (
    source_id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT
);
CREATE TABLE person_photos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    person_id INTEGER,
    photo_id INTEGER,
    is_primary INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE unified_photo_catalog (
    photo_id INTEGER PRIMARY KEY AUTOINCREMENT,
    normalized_filename TEXT NOT NULL,
    original_filename TEXT NOT NULL,
    local_image_path TEXT NOT NULL,
    sha256_hash TEXT NOT NULL,
    transcription TEXT
);
CREATE TABLE fact_quality_flags (
    flag_id INTEGER PRIMARY KEY AUTOINCREMENT,
    fact_id INTEGER
);
CREATE TABLE places (
    place_id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    standardized_name TEXT NOT NULL,
    place_type TEXT,
    parent_place_id INTEGER,
    county TEXT,
    state TEXT,
    country TEXT DEFAULT 'USA',
    latitude REAL,
    longitude REAL,
    historical_notes TEXT
);
CREATE TABLE cemeteries (
    cemetery_id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    locality TEXT,
    county TEXT,
    state TEXT,
    latitude REAL,
    longitude REAL,
    affiliation TEXT,
    historical_notes TEXT,
    place_id INTEGER REFERENCES places(place_id),
    UNIQUE(name, state)
);
CREATE TABLE tombstone_cemetery_links (
    photo_id INTEGER PRIMARY KEY,
    cemetery_id INTEGER NOT NULL REFERENCES cemeteries(cemetery_id)
);
"""


def build_mock_db(db_path: Path, spec: dict) -> None:
    con = sqlite3.connect(str(db_path))
    cur = con.cursor()
    cur.executescript(MOCK_SCHEMA)
    base = spec["baseline_counts"]

    cur.executemany("INSERT INTO persons (person_id, name) VALUES (?, ?)", [(i, f"P{i}") for i in range(1, base["persons"] + 1)])
    cur.executemany("INSERT INTO facts (fact_id, person_id, fact_type, place_id) VALUES (?, 1, 'Birth', ?)", [(i, 89 if i <= 13 else None) for i in range(1, base["facts"] + 1)])
    cur.executemany("INSERT INTO citations (citation_id, fact_id, source_id) VALUES (?, 1, 1)", [(i,) for i in range(1, base["citations"] + 1)])
    cur.executemany("INSERT INTO relationships (id, person_a_id, person_b_id, relationship_type) VALUES (?, 1, 2, 'sibling')", [(i,) for i in range(1, base["relationships"] + 1)])
    cur.executemany("INSERT INTO sources (source_id, title) VALUES (?, ?)", [(i, f"S{i}") for i in range(1, base["sources"] + 1)])
    cur.executemany("INSERT INTO person_photos (id, person_id, photo_id, is_primary) VALUES (?, 1, 1, 0)", [(i,) for i in range(1, base["person_photos"] + 1)])
    nonempty_n = base["upc_transcription_nonempty"]
    cur.executemany(
        "INSERT INTO unified_photo_catalog (photo_id, normalized_filename, original_filename, local_image_path, sha256_hash, transcription) VALUES (?, ?, ?, ?, ?, ?)",
        [(i, f"f{i}.jpg", f"o{i}.jpg", f"assets/{i}.jpg", f"h{i}", "tx" if i <= nonempty_n else None) for i in range(1, base["unified_photo_catalog"] + 1)],
    )
    cur.executemany("INSERT INTO fact_quality_flags (flag_id, fact_id) VALUES (?, 1)", [(i,) for i in range(1, base["fact_quality_flags"] + 1)])

    p89 = spec["source_place_89"]
    cur.execute(
        """
        INSERT INTO places (place_id, name, standardized_name, place_type, parent_place_id, county, state, country, latitude, longitude, historical_notes)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            p89["place_id"], p89["name"], p89["standardized_name"], p89["place_type"],
            p89["parent_place_id"], p89["county"], p89["state"], p89["country"],
            p89["latitude"], p89["longitude"], p89["historical_notes"],
        ),
    )

    for idx in range(1, base["cemeteries"] + 1):
        pid = 74 + idx
        cur.execute(
            "INSERT INTO cemeteries (cemetery_id, name, locality, county, state, latitude, longitude, affiliation, historical_notes, place_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (idx, f"Existing Cemetery {idx}", f"Loc {idx}", "Kent", "DE", 39.0 + idx * 0.01, -75.5, "Community", "Notes", pid),
        )
    cur.executemany("INSERT INTO tombstone_cemetery_links (photo_id, cemetery_id) VALUES (?, 1)", [(i,) for i in range(1, base["tombstone_cemetery_links"] + 1)])
    con.commit()
    con.close()


def make_pristine_tree(tmp_root: Path) -> Path:
    pkg_dir = tmp_root / "fixes" / "harmony-cemetery-atlas"
    pkg_dir.mkdir(parents=True, exist_ok=True)
    for fname in PACKAGE_FILES:
        shutil.copy2(HERE / fname, pkg_dir / fname)
    return pkg_dir


def run_cmd(cmd: list[str], cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True, check=False)


def main() -> int:
    spec = json.loads(SPEC_PATH.read_text(encoding="utf-8"))
    passed = 0
    total = 6

    with tempfile.TemporaryDirectory(prefix="harness_harmony_") as td:
        tmp = Path(td)
        db_path = tmp / "mock.db"
        build_mock_db(db_path, spec)
        pkg = make_pristine_tree(tmp)
        apply_py = pkg / "apply_harmony_cemetery.py"

        # Check 1: Spec integrity in pristine tree
        assert (pkg / "harmony_cemetery_spec.json").read_bytes() == SPEC_PATH.read_bytes(), "Spec copy mismatch"
        assert spec["new_row"]["place_id"] == 89 and spec["new_row"]["name"] == "Harmony United Methodist Cemetery"
        passed += 1
        print("[1/6 PASS] Pristine package & spec match armed values")

        # Check 2: Fresh apply inserts exactly 1 row matching every armed field
        res1 = run_cmd([sys.executable, str(apply_py), "--db", str(db_path)], cwd=tmp)
        assert res1.returncode == 0, f"Fresh apply failed: {res1.stdout}\n{res1.stderr}"
        assert "APPLIED. 1 cemetery row inserted (0 already present). Post counts: cemeteries 14" in res1.stdout, res1.stdout
        con = sqlite3.connect(str(db_path))
        con.row_factory = sqlite3.Row
        row = dict(con.execute("SELECT * FROM cemeteries WHERE place_id = 89").fetchone())
        cnt = con.execute("SELECT COUNT(*) FROM cemeteries").fetchone()[0]
        con.close()
        assert cnt == 14, f"Expected 14 cemeteries, got {cnt}"
        for k, v in spec["new_row"].items():
            assert row[k] == v, f"Field {k} mismatch: {row[k]!r} != {v!r}"
        passed += 1
        print("[2/6 PASS] Fresh apply inserted Harmony row with all armed fields verbatim (cemeteries=14)")

        # Check 3: Second run (idempotency) inserts 0 rows
        res2 = run_cmd([sys.executable, str(apply_py), "--db", str(db_path)], cwd=tmp)
        assert res2.returncode == 0, f"Idempotent re-run failed: {res2.stdout}\n{res2.stderr}"
        assert "0 cemetery rows inserted (1 already present" in res2.stdout, res2.stdout
        con = sqlite3.connect(str(db_path))
        cnt2 = con.execute("SELECT COUNT(*) FROM cemeteries").fetchone()[0]
        con.close()
        assert cnt2 == 14, f"Expected 14 after idempotent run, got {cnt2}"
        passed += 1
        print("[3/6 PASS] Idempotent re-run exited 0 and inserted nothing (cemeteries=14)")

        # Check 4: Tamper check naming the tampered field/value on a fresh DB + tampered spec copy
        db_tamper = tmp / "mock_tamper.db"
        build_mock_db(db_tamper, spec)
        tampered_spec = json.loads(json.dumps(spec))
        tampered_val = "Tampered Harmony Bogus Name"
        tampered_spec["new_row"]["name"] = tampered_val
        tamper_spec_path = tmp / "tampered_spec.json"
        tamper_spec_path.write_text(json.dumps(tampered_spec, indent=2), encoding="utf-8")
        res_t = run_cmd([sys.executable, str(apply_py), "--db", str(db_tamper), "--spec", str(tamper_spec_path)], cwd=tmp)
        assert res_t.returncode != 0, "Tamper run unexpectedly succeeded"
        assert "TAMPER DETECTED" in res_t.stdout and "new_row.name" in res_t.stdout and tampered_val in res_t.stdout, res_t.stdout
        con = sqlite3.connect(str(db_tamper))
        cnt_t = con.execute("SELECT COUNT(*) FROM cemeteries").fetchone()[0]
        con.close()
        assert cnt_t == 13, "Tamper run modified DB!"
        passed += 1
        print("[4/6 PASS] Tamper check aborted non-zero and named tampered field & value")

        # Check 5: UNIQUE(name, state) collision check
        db_coll = tmp / "mock_coll.db"
        build_mock_db(db_coll, spec)
        con = sqlite3.connect(str(db_coll))
        con.execute("UPDATE cemeteries SET name = 'Harmony United Methodist Cemetery', state = 'DE' WHERE cemetery_id = 1")
        con.commit()
        con.close()
        res_c = run_cmd([sys.executable, str(apply_py), "--db", str(db_coll)], cwd=tmp)
        assert res_c.returncode != 0, "Collision run unexpectedly succeeded"
        assert "UNIQUE(name, state) collision" in res_c.stdout, res_c.stdout
        passed += 1
        print("[5/6 PASS] UNIQUE(name, state) collision guard aborted cleanly")

        # Check 6: Negative control — remove required package file SPEC.md from pristine copy
        neg_root = tmp / "neg_tree"
        neg_pkg = make_pristine_tree(neg_root)
        (neg_pkg / "SPEC.md").unlink()
        res_n = run_cmd([sys.executable, str(neg_pkg / "apply_harmony_cemetery.py"), "--db", str(db_tamper)], cwd=neg_root)
        assert res_n.returncode != 0, "Negative control unexpectedly succeeded after deleting SPEC.md"
        assert "required package file missing" in res_n.stdout and "SPEC.md" in res_n.stdout, res_n.stdout
        passed += 1
        print("[6/6 PASS] Negative control failed cleanly when SPEC.md was omitted")

    print(f"HARNESS COMPLETE: {passed}/{total} checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
