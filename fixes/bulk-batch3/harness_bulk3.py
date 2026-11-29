#!/usr/bin/env python3
"""Bulk Batch 3 harness.

Builds a mock DB at the live counts (persons 3831, facts 25967,
citations 35578, relationships 3948, sources 2712, person_photos 3215)
with the real schema constraints in force (persons.name UNIQUE,
facts.fact_type NOT NULL, fact_quality_flags.fact_id PRIMARY KEY,
person_photos.is_primary NOT NULL), seeds every profile/fact/citation
the package touches from the shipped spec, runs the shipped apply
against the mock in a temp package dir, and checks the post-state.

Documented mock assumptions:
  - Batch 2 and the Horace package have run live; the counts are the
    post-Horace state from the PC audit of 2026-11-29. The mock seeds
    profile 75 from the shipped spec's fact-set gate (facts 11687/12014
    present).
  - The mock carries THREE stored spouse rows, matching the PC audit
    of 2026-11-29: one for the 510<->752 pair (live row 27495) and two
    for the 75<->11873 pair (live rows 28872, 28873), so R = 3. The
    apply still resolves the rows by endpoints at run time, and the
    spec's relationships after-count is armed literally at 3945
    (3948 - 3).
  - fact_quality_flags starts empty for the seven flag targets.
  - The shipped bulk_batch3_package.json is never written to: the
    apply runs from a temp copy, and the harness asserts the shipped
    file's sha256 is unchanged at the end.

Also runs a stop-on-surprise check: a second mock with one expected
citation removed must make the apply abort with the DB unchanged.
"""

import hashlib
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SPEC_PATH = os.path.join(HERE, "bulk_batch3_package.json")
APPLY_PATH = os.path.join(HERE, "apply_bulk_batch3_package.py")

CIT_SOURCES = {15457: 985, 15458: 985, 15459: 985, 15420: 951,
               14776: None, 15486: 85, 17654: 1270, 16220: 88,
               14770: None, 15588: 1035, 15397: 929, 16472: 1270,
               15724: 929, 15480: 1005, 14777: None, 17623: 1005}

CHECKS = []


def check(name, ok, detail=""):
    CHECKS.append((name, ok, detail))
    print("%s %s %s" % ("PASS" if ok else "FAIL", name, detail))


def create_schema(conn):
    conn.executescript(
        """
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
            certainty TEXT DEFAULT 'confirmed'
        );
        CREATE TABLE sources (
            source_id INTEGER PRIMARY KEY,
            title TEXT,
            url TEXT,
            dataset TEXT
        );
        CREATE TABLE person_photos (
            id INTEGER PRIMARY KEY,
            person_id INTEGER,
            photo_id INTEGER,
            confidence_score REAL,
            is_primary INTEGER NOT NULL DEFAULT 0
        );
        CREATE TABLE unified_photo_catalog (
            id INTEGER PRIMARY KEY,
            normalized_filename TEXT NOT NULL,
            original_filename TEXT NOT NULL,
            local_image_path TEXT NOT NULL,
            sha256_hash TEXT NOT NULL,
            primary_person_id INTEGER
        );
        CREATE TABLE person_obituaries (
            id INTEGER PRIMARY KEY,
            person_id INTEGER,
            obituary_id INTEGER,
            role TEXT,
            confidence_score REAL
        );
        CREATE TABLE fact_quality_flags (
            fact_id INTEGER PRIMARY KEY,
            flag TEXT,
            note TEXT,
            applied_at TEXT
        );
        """)


def build_mock(db_path, spec, break_citation=None):
    if os.path.exists(db_path):
        os.remove(db_path)
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    create_schema(conn)
    before = spec["counts_before"]

    real_persons = {int(k): v for k, v in spec["person_rows"].items()}
    for pid, row in real_persons.items():
        cur.execute(
            "INSERT INTO persons (person_id, name, birth_info, "
            "death_info, notes, evidence_level) VALUES (?, ?, ?, ?, ?, 3)",
            (pid, row["name"], row["birth_info"], row["death_info"],
             "Linked to munce-j1.htm" if pid == 503 else ""))
    pad_persons = before["persons"] - len(real_persons)
    cur.executemany(
        "INSERT INTO persons (person_id, name) VALUES (?, ?)",
        [(900000 + i, "Pad Person %d" % i) for i in range(pad_persons)])

    overrides = {}
    for e in spec["detach_facts"]:
        overrides[e["fact_id"]] = (e["person_id"], e["fact_type"],
                                   e["date_string"], e["place_string"],
                                   e["value_string"])
    for m in spec["fact_moves"]:
        overrides[m["fact_id"]] = (m["from_person_id"], m["fact_type"],
                                   m["date_string"], None,
                                   m["value_string"])
    for e in spec["flag_facts"]:
        overrides.setdefault(e["fact_id"], (e["person_id"], "Birth",
                                            None, None, None))
    # exact flag-fact shapes that matter to the record
    overrides[11695] = (119, "Death", "14 December, 1992", None, None)
    overrides[11762] = (119, "Death", "13 July, 1981", None, None)
    overrides[1119] = (5971, "Birth", "about 1871", None, None)
    overrides[1699] = (2266, "Birth", "1892", None, None)
    overrides[1700] = (2266, "Death", "1972 (aged 79–80)", None, None)
    overrides[6098] = (6787, "Death", "9 May 1900", None, None)
    overrides[15813] = (410, "Racial Classification", "1860",
                        "Kent County, Delaware", None)
    for e in spec["fact_value_corrections"]:
        overrides[e["fact_id"]] = (e["person_id"], "Birth", "abt 1782",
                                   "Kent County, Delaware", e["from"])
    overrides[16836] = (503, "Burial", "22 Mar 1969 (aged 88)",
                        "Delmarva",
                        "Interred in Delmarva cemetery "
                        "(Find a Grave #14214198)")

    seeded_facts = set()
    for pid_s, fact_ids in spec["fact_set_gates"].items():
        for fid in fact_ids:
            if fid in overrides:
                continue
            cur.execute(
                "INSERT INTO facts (fact_id, person_id, fact_type) "
                "VALUES (?, ?, 'Name')", (fid, int(pid_s)))
            seeded_facts.add(fid)
    for fid, (pid, ftype, date_s, place_s, value_s) in overrides.items():
        cur.execute(
            "INSERT INTO facts (fact_id, person_id, fact_type, "
            "date_string, place_string, value_string) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (fid, pid, ftype, date_s, place_s, value_s))
        seeded_facts.add(fid)
    pad_facts = before["facts"] - len(seeded_facts)
    cur.executemany(
        "INSERT INTO facts (fact_id, person_id, fact_type) "
        "VALUES (?, 900000, 'Name')",
        [(800000 + i,) for i in range(pad_facts)])

    real_cits = []
    for e in spec["detach_facts"]:
        for cid in e["citation_ids"]:
            real_cits.append((cid, e["fact_id"]))
    for m in spec["fact_moves"]:
        for cid in m["citation_ids"]:
            real_cits.append((cid, m["fact_id"]))
    for e in spec["detach_citations"]:
        real_cits.append((e["citation_id"], e["fact_id"]))
    for cid, fid in real_cits:
        if cid == break_citation:
            continue
        cur.execute(
            "INSERT INTO citations (citation_id, fact_id, source_id, "
            "evidence_text) VALUES (?, ?, ?, 'audit text')",
            (cid, fid, CIT_SOURCES.get(cid)))
    seeded_cits = len(real_cits) - (1 if break_citation else 0)
    pad_cits = before["citations"] - seeded_cits
    cur.executemany(
        "INSERT INTO citations (citation_id, fact_id, source_id, "
        "evidence_text) VALUES (?, 800000, 1, 'pad')",
        [(700000 + i,) for i in range(pad_cits)])

    cur.execute(
        "INSERT INTO relationships (id, person_a_id, person_b_id, "
        "relationship_type, evidence_text) VALUES "
        "(900001, 510, 752, 'spouse', 'mock row')")
    cur.execute(
        "INSERT INTO relationships (id, person_a_id, person_b_id, "
        "relationship_type, evidence_text) VALUES "
        "(900002, 75, 11873, 'spouse', 'mock row')")
    cur.execute(
        "INSERT INTO relationships (id, person_a_id, person_b_id, "
        "relationship_type, evidence_text) VALUES "
        "(900003, 11873, 75, 'spouse', 'mock row')")
    pad_rels = before["relationships"] - 3
    cur.executemany(
        "INSERT INTO relationships (id, person_a_id, person_b_id, "
        "relationship_type) VALUES (?, 900000, 900001, 'spouse')",
        [(700000 + i,) for i in range(pad_rels)])

    cur.executemany(
        "INSERT INTO sources (source_id, title) VALUES (?, 'pad')",
        [(600000 + i,) for i in range(before["sources"])])
    cur.executemany(
        "INSERT INTO person_photos (id, person_id, photo_id, "
        "is_primary) VALUES (?, 900000, 1, 0)",
        [(i + 1,) for i in range(before["person_photos"])])
    conn.commit()
    conn.close()


def counts_of(db_path):
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    out = {}
    for table in ("persons", "facts", "citations", "relationships",
                  "sources", "person_photos"):
        cur.execute("SELECT COUNT(*) FROM %s" % table)
        out[table] = cur.fetchone()[0]
    conn.close()
    return out


def run_apply(pkg_dir, db_path):
    return subprocess.run(
        [sys.executable, os.path.join(pkg_dir,
                                      "apply_bulk_batch3_package.py"),
         db_path], capture_output=True, text=True)


def main():
    with open(SPEC_PATH, encoding="utf-8") as fh:
        spec = json.load(fh)
    shipped_hash = hashlib.sha256(
        open(SPEC_PATH, "rb").read()).hexdigest()

    tmp = tempfile.mkdtemp(prefix="bulk3-harness-")
    pkg_dir = os.path.join(tmp, "pkg")
    os.makedirs(pkg_dir)
    for name in ("apply_bulk_batch3_package.py",
                 "bulk_batch3_package.json",
                 "unassigned_evidence_register.json"):
        shutil.copy2(os.path.join(HERE, name), os.path.join(pkg_dir, name))

    db_path = os.path.join(tmp, "mock.db")
    build_mock(db_path, spec)
    check("mock counts", counts_of(db_path) == spec["counts_before"],
          str(counts_of(db_path)))

    result = run_apply(pkg_dir, db_path)
    print(result.stdout[-1500:])
    check("apply rc 0", result.returncode == 0,
          "rc=%d" % result.returncode)
    check("apply DONE", "DONE" in result.stdout)

    expected_after = {"persons": 3831, "facts": 25955,
                      "citations": 35563, "relationships": 3945,
                      "sources": 2712, "person_photos": 3215}
    check("post counts", counts_of(db_path) == expected_after,
          str(counts_of(db_path)))

    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    gone = all(
        cur.execute("SELECT COUNT(*) FROM facts WHERE fact_id = ?",
                    (e["fact_id"],)).fetchone()[0] == 0
        for e in spec["detach_facts"])
    check("detach facts gone", gone)
    cur.execute("SELECT person_id FROM facts WHERE fact_id = 15967")
    check("15967 moved to 576", cur.fetchone()[0] == 576)
    cur.execute("SELECT COUNT(*) FROM citations WHERE citation_id "
                "= 17623")
    check("citation 17623 gone", cur.fetchone()[0] == 0)
    cur.execute("SELECT person_id FROM facts WHERE fact_id = 16836")
    check("fact 16836 still on 503", cur.fetchone()[0] == 503)
    flags_ok = True
    for e in spec["flag_facts"]:
        cur.execute("SELECT flag FROM fact_quality_flags "
                    "WHERE fact_id = ?", (e["fact_id"],))
        row = cur.fetchone()
        if row is None or row[0] != e["flag"]:
            flags_ok = False
    check("7 flags present", flags_ok)
    cur.execute("SELECT value_string FROM facts WHERE fact_id = 11723")
    check("11723 value cleared", cur.fetchone()[0] is None)
    cur.execute("SELECT death_info FROM persons WHERE person_id = 510")
    check("510 death reset", cur.fetchone()[0] == "unknown")
    cur.execute("SELECT COUNT(*) FROM relationships WHERE "
                "(person_a_id = 510 AND person_b_id = 752) OR "
                "(person_a_id = 752 AND person_b_id = 510) OR "
                "(person_a_id = 75 AND person_b_id = 11873) OR "
                "(person_a_id = 11873 AND person_b_id = 75)")
    check("both pairs detached", cur.fetchone()[0] == 0)
    markers_ok = True
    for e in spec["notes_appends"]:
        cur.execute("SELECT notes FROM persons WHERE person_id = ?",
                    (e["person_id"],))
        if spec["marker"] not in (cur.fetchone()[0] or ""):
            markers_ok = False
    check("notes markers on 14 profiles", markers_ok)
    cur.execute("SELECT COUNT(*) FROM facts WHERE person_id = 410 "
                "AND fact_id = 15813")
    check("fenced-adjacent 410 fact untouched", cur.fetchone()[0] == 1)
    conn.close()

    reg_path = os.path.join(pkg_dir, "unassigned_evidence_register.json")
    with open(reg_path, encoding="utf-8") as fh:
        register = json.load(fh)
    check("register facts", len(register["detached_facts"]) == 12,
          str(len(register["detached_facts"])))
    check("register relationships",
          len(register["detached_relationships"]) == 3,
          str(len(register["detached_relationships"])))
    check("register citations",
          len(register["detached_citations"]) == 1,
          str(len(register["detached_citations"])))

    result2 = run_apply(pkg_dir, db_path)
    check("re-run ALREADY APPLIED",
          result2.returncode == 0 and "ALREADY APPLIED" in result2.stdout)
    check("counts stable after re-run",
          counts_of(db_path) == expected_after)

    db2 = os.path.join(tmp, "mock2.db")
    build_mock(db2, spec, break_citation=15457)
    before2 = counts_of(db2)
    result3 = run_apply(pkg_dir, db2)
    check("surprise aborts", result3.returncode == 1
          and "ABORTED" in result3.stdout)
    check("surprise leaves DB unchanged", counts_of(db2) == before2)

    final_hash = hashlib.sha256(open(SPEC_PATH, "rb").read()).hexdigest()
    check("shipped JSON byte-stable", final_hash == shipped_hash)

    failed = [c for c in CHECKS if not c[1]]
    print("=" * 60)
    print("HARNESS: %d/%d checks passed" % (len(CHECKS) - len(failed),
                                            len(CHECKS)))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
