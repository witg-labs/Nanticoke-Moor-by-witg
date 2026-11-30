#!/usr/bin/env python3
"""Tinnie/Biggie correction harness.

Builds a mock DB at the live counts (persons 3831, facts 25955,
citations 35563, relationships 3945, sources 2712, person_photos 3215)
with the real schema constraints in force (persons.name UNIQUE,
facts.fact_type NOT NULL, fact_quality_flags.fact_id PRIMARY KEY,
person_photos.is_primary NOT NULL), seeds profiles 10097/10098 and
every fact/citation the package touches from the shipped spec, runs
the shipped apply against the mock in a temp package dir, and checks
the post-state.

Re-arm rule (3591 lesson): the shipped spec's relationship gates
carry the LIVE row ids (3068-3071). The mock seeds its four child_of
rows at mock ids (900101-900104), and this harness RE-ARMS the temp
package copy's relationship_gates from the mock it built before
running the apply. The shipped tinnie_biggie_package.json is never
written to; the harness asserts its sha256 is unchanged at the end.

Also runs a stop-on-surprise check: a second mock with one expected
citation (33390) removed must make the apply abort with the DB
unchanged. Never named test_*.py.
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
SPEC_PATH = os.path.join(HERE, "tinnie_biggie_package.json")
APPLY_NAME = "apply_tinnie_biggie_package.py"
SPEC_NAME = "tinnie_biggie_package.json"

CIT_SOURCES = {33388: 2498, 33389: 860, 33390: 862, 33391: 1281,
               33392: 1270, 33395: 2499, 33396: 1276, 33397: 854,
               33398: 1270, 33393: 1270,
               9476: 622, 37777: 2695, 37776: 2697,
               9479: 622, 37779: 2695, 9480: 622, 37778: 2697}
KEPT_CITS = {9482: [9476, 37777], 28317: [37776],
             9485: [9479, 37779], 9486: [9480, 33393],
             28318: [37778]}
KEPT_FACT_SHAPES = {
    9482: (10097, "Name", None, None, "Tinnie Thompson"),
    28317: (10097, "Nickname", None, None, "Tinnie"),
    9485: (10098, "Name", None, None, "Biggie Thompson"),
    9486: (10098, "Birth", "unknown", None, None),
    28318: (10098, "Nickname", None, None, "Biggie"),
}
MOCK_REL_IDS = [900101, 900102, 900103, 900104]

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
            "death_info, notes, first_name, evidence_level) "
            "VALUES (?, ?, ?, ?, ?, ?, 3)",
            (pid, row["name"], row["birth_info"], row["death_info"],
             row["notes"], row["first_name"]))
    pad_persons = before["persons"] - len(real_persons)
    cur.executemany(
        "INSERT INTO persons (person_id, name) VALUES (?, ?)",
        [(900000 + i, "Pad Person %d" % i) for i in range(pad_persons)])

    overrides = {}
    for e in spec["detach_facts"]:
        overrides[e["fact_id"]] = (e["person_id"], e["fact_type"],
                                   e["date_string"], e["place_string"],
                                   e["value_string"])
    for fid, shape in KEPT_FACT_SHAPES.items():
        overrides[fid] = shape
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
    for e in spec["detach_citations"]:
        real_cits.append((e["citation_id"], e["fact_id"]))
    for fid, cids in KEPT_CITS.items():
        for cid in cids:
            if (cid, fid) not in real_cits:
                real_cits.append((cid, fid))
    seeded_cits = 0
    for cid, fid in real_cits:
        if cid == break_citation:
            continue
        cur.execute(
            "INSERT INTO citations (citation_id, fact_id, source_id, "
            "evidence_text) VALUES (?, ?, ?, 'audit text')",
            (cid, fid, CIT_SOURCES.get(cid)))
        seeded_cits += 1
    pad_cits = before["citations"] - seeded_cits
    cur.executemany(
        "INSERT INTO citations (citation_id, fact_id, source_id, "
        "evidence_text) VALUES (?, 800000, 1, 'pad')",
        [(700000 + i,) for i in range(pad_cits)])

    for mock_id, gate in zip(MOCK_REL_IDS, spec["relationship_gates"]):
        cur.execute(
            "INSERT INTO relationships (id, person_a_id, person_b_id, "
            "relationship_type, evidence_text, certainty) VALUES "
            "(?, ?, ?, ?, 'GEDCOM Family tree linkage', 'confirmed')",
            (mock_id, gate["person_a_id"], gate["person_b_id"],
             gate["relationship_type"]))
    pad_rels = before["relationships"] - len(MOCK_REL_IDS)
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


def rearm_pkg_copy(pkg_dir, db_path):
    """Rewrite the temp spec copy's relationship gate ids from the
    mock DB (the shipped JSON keeps its live-armed ids)."""
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    cur.execute(
        "SELECT id, person_a_id, person_b_id, relationship_type "
        "FROM relationships WHERE person_a_id IN (10097, 10098) "
        "AND relationship_type = 'child_of'")
    by_key = {(a, b, t): rid for rid, a, b, t in cur.fetchall()}
    conn.close()
    copy_path = os.path.join(pkg_dir, SPEC_NAME)
    with open(copy_path, encoding="utf-8") as fh:
        copy_spec = json.load(fh)
    for gate in copy_spec["relationship_gates"]:
        key = (gate["person_a_id"], gate["person_b_id"],
               gate["relationship_type"])
        if key not in by_key:
            raise AssertionError("re-arm: mock row missing for %s"
                                 % (key,))
        gate["id"] = by_key[key]
    with open(copy_path, "w", encoding="utf-8") as fh:
        json.dump(copy_spec, fh, indent=2, ensure_ascii=False,
                  sort_keys=True)
        fh.write("\n")
    return sorted(by_key.values())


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


def rel_rows_of(db_path):
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    cur.execute("SELECT * FROM relationships WHERE id IN (%s) "
                "ORDER BY id" % ",".join(str(i) for i in MOCK_REL_IDS))
    rows = cur.fetchall()
    conn.close()
    return rows


def run_apply(pkg_dir, db_path):
    return subprocess.run(
        [sys.executable, os.path.join(pkg_dir, APPLY_NAME), db_path],
        capture_output=True, text=True)


def main():
    with open(SPEC_PATH, encoding="utf-8") as fh:
        spec = json.load(fh)
    shipped_hash = hashlib.sha256(
        open(SPEC_PATH, "rb").read()).hexdigest()

    tmp = tempfile.mkdtemp(prefix="tinnie-harness-")
    pkg_dir = os.path.join(tmp, "pkg")
    os.makedirs(pkg_dir)
    for name in (APPLY_NAME, SPEC_NAME,
                 "unassigned_evidence_register.json"):
        shutil.copy2(os.path.join(HERE, name), os.path.join(pkg_dir, name))

    db_path = os.path.join(tmp, "mock.db")
    build_mock(db_path, spec)
    check("mock counts", counts_of(db_path) == spec["counts_before"],
          str(counts_of(db_path)))

    rearmed = rearm_pkg_copy(pkg_dir, db_path)
    check("re-arm read 4 mock rel rows", rearmed == MOCK_REL_IDS,
          str(rearmed))
    rels_before = rel_rows_of(db_path)

    result = run_apply(pkg_dir, db_path)
    print(result.stdout[-1500:])
    check("apply rc 0", result.returncode == 0,
          "rc=%d" % result.returncode)
    check("apply DONE", "DONE" in result.stdout)
    check("post counts", counts_of(db_path) == spec["counts_after"],
          str(counts_of(db_path)))

    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    gone = all(
        cur.execute("SELECT COUNT(*) FROM facts WHERE fact_id = ?",
                    (e["fact_id"],)).fetchone()[0] == 0
        for e in spec["detach_facts"])
    check("7 detach facts gone", gone)
    riding = [cid for e in spec["detach_facts"]
              for cid in e["citation_ids"]]
    cits_gone = all(
        cur.execute("SELECT COUNT(*) FROM citations "
                    "WHERE citation_id = ?", (cid,)).fetchone()[0] == 0
        for cid in riding + [33393])
    check("10 citations gone (9 riding + 33393)", cits_gone,
          "%d ids" % (len(riding) + 1))
    cur.execute("SELECT person_id FROM facts WHERE fact_id = 9486")
    row9486 = cur.fetchone()
    cur.execute("SELECT citation_id FROM citations WHERE fact_id = 9486")
    cits9486 = sorted(r[0] for r in cur.fetchall())
    check("fact 9486 stays on 10098, citation 9480 only",
          row9486 is not None and row9486[0] == 10098
          and cits9486 == [9480], str(cits9486))
    sets_ok = True
    for pid, expected in ((10097, [9482, 28317]),
                          (10098, [9485, 9486, 28318])):
        cur.execute("SELECT fact_id FROM facts WHERE person_id = ?",
                    (pid,))
        if sorted(r[0] for r in cur.fetchall()) != expected:
            sets_ok = False
    check("post fact sets exact (kept facts only)", sets_ok)
    notes_ok = True
    for e in spec["notes_rewrites"]:
        cur.execute("SELECT notes FROM persons WHERE person_id = ?",
                    (e["person_id"],))
        if cur.fetchone()[0] != e["to"]:
            notes_ok = False
    check("notes rewritten exactly, Find a Grave segment gone",
          notes_ok)
    names_ok = True
    for e in spec["person_field_updates"]:
        cur.execute("SELECT %s FROM persons WHERE person_id = ?"
                    % e["field"], (e["person_id"],))
        if cur.fetchone()[0] != e["to"]:
            names_ok = False
    check("first_name Douglas / Donnell", names_ok)
    conn.close()
    check("4 child_of rows unchanged", rel_rows_of(db_path) == rels_before)

    reg_path = os.path.join(pkg_dir, "unassigned_evidence_register.json")
    with open(reg_path, encoding="utf-8") as fh:
        register = json.load(fh)
    check("register facts", len(register["detached_facts"]) == 7,
          str(len(register["detached_facts"])))
    total_cits = sum(len(e["citations"])
                     for e in register["detached_facts"]) \
        + len(register["detached_citations"])
    check("register citations (9 riding + 1 detached)",
          len(register["detached_citations"]) == 1 and total_cits == 10,
          "total=%d" % total_cits)
    check("register relationships",
          len(register["detached_relationships"]) == 0)

    result2 = run_apply(pkg_dir, db_path)
    check("re-run ALREADY APPLIED",
          result2.returncode == 0 and "ALREADY APPLIED" in result2.stdout)
    check("counts stable after re-run",
          counts_of(db_path) == spec["counts_after"])

    db2 = os.path.join(tmp, "mock2.db")
    build_mock(db2, spec, break_citation=33390)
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
