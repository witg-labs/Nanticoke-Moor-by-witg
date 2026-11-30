#!/usr/bin/env python3
"""Hersel Davis merge package harness.

Builds mock DBs at the live counts (persons 3831, facts 25950,
citations 35559, relationships 3945, sources 2714, person_photos
3215) with the real schema constraints in force (persons.name
UNIQUE, facts.fact_type NOT NULL, fact_quality_flags.fact_id
PRIMARY KEY, person_photos.is_primary NOT NULL,
unified_photo_catalog NOT NULL columns), seeds profiles 8158 and
2646 and every row the package touches, runs the shipped apply
against each mock in a temp package dir, and checks the post-state.

Re-arm rule (3591 lesson): the shipped spec's relationship gates
and retire rows carry the LIVE row ids (440, 2070, 32173, 208156,
...). The mocks seed those rows at mock ids, and this harness
RE-ARMS the temp package copy's ids from the mock it built before
running the apply, matching on (person_a, person_b, type) for
relationships and (person_id, photo_id) for the photo link. The
shipped hersel_davis_package.json is never written to; the harness
asserts its md5 is unchanged at the end. Fact and citation ids are
content keys the apply never allocates, so the mocks seed them at
their live ids, exactly as audited.

Checks: the full merge on a clean mock (counts, 2646 gone, fact
16041 moved with only citation 14851, infant facts gone, keep-gate
relationships byte-identical, notes appended, the photo catalog
primary nulled, the register's detached record), an idempotent
re-run (ALREADY APPLIED, no writes), and a stop-on-surprise mock
whose 8158 notes are tampered (apply must abort, DB unchanged).
Never named test_*.py.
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
SPEC_PATH = os.path.join(HERE, "hersel_davis_package.json")
APPLY_NAME = "apply_hersel_davis_package.py"
SPEC_NAME = "hersel_davis_package.json"

PID = 8158
RETIRE = 2646

# Kept facts on 8158 seeded minimally (only person_id + fact_type
# are gated): fact_id -> (fact_type, value_string)
KEPT_SHAPES = {
    3796: ("Name", "Hersel Davis"),
    7591: ("Name", "Hersel R. Davis"),
    13668: ("Document Mention",
            "Documented in primary record: Harmony Methodist Church"),
    24328: ("Burial", "Interred at Harmony Cemetery, Millsboro."),
    24329: ("Census", "Enumerated in 1920 US Federal Census"),
    24330: ("Social Security Application",
            "Social Security Account Application (Form SS-5) on "
            "file for Hersel R. Davis"),
    24331: ("Marriage",
            "Married Myrtle Mosley on 16 Sep 1947 in Milton, Sussex "
            "County, Delaware (Delaware Certificate of Marriage, "
            "File No. 4339)."),
    28322: ("Birth",
            "Born June 3, 1913 in Delaware. Ruled by Jequan Davis "
            "2026-11-27 from his 1947 Delaware marriage certificate "
            "(File No. 4339); the funeral program's June 3, 1915 is "
            "superseded and kept visible as superseded."),
    28331: ("Death",
            "Died Tuesday, 9 Aug 2005, at Green Valley Terrace, "
            "Millsboro."),
}
PHOTOS_8158 = [625, 627, 626, 3413, 3434, 3435, 3451, 3456, 3474,
               3703]
MOCK_PHOTO_ROW_2646 = 900411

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
            photo_id INTEGER,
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


def seed_spec_fact(cur, entry, person_id):
    cur.execute(
        "INSERT INTO facts (fact_id, person_id, fact_type, "
        "date_string, place_string, value_string, place_id) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        (entry["fact_id"], person_id, entry["fact_type"],
         entry["date_string"], entry["place_string"],
         entry["value_string"], entry["place_id"]))
    for centry in entry["citations"]:
        cur.execute(
            "INSERT INTO citations (citation_id, fact_id, source_id, "
            "evidence_text) VALUES (?, ?, ?, ?)",
            (centry["citation_id"], entry["fact_id"],
             centry["source_id"], centry["evidence_text"]))
    return len(entry["citations"])


def build_mock(db_path, spec, tamper_notes=False):
    if os.path.exists(db_path):
        os.remove(db_path)
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    create_schema(conn)
    before = spec["counts_before"]

    armed = spec["person_rows"][str(PID)]
    notes = armed["notes"]
    if tamper_notes:
        notes = notes[:-1] + "X"
    cur.execute(
        "INSERT INTO persons (person_id, name, source_page, "
        "birth_info, death_info, notes, dataset_source, first_name, "
        "middle_name, maiden_name, married_last_name, "
        "evidence_level, suffix) VALUES (?, ?, "
        "'Davis Family Tree.ged', ?, ?, ?, 'davis_family_gedcom', "
        "'Hersel', 'R.', '', 'Davis', ?, NULL)",
        (PID, armed["name"], armed["birth_info"],
         armed["death_info"], notes, armed["evidence_level"]))
    r_armed = spec["person_rows"][str(RETIRE)]
    cur.execute(
        "INSERT INTO persons (person_id, name, source_page, "
        "birth_info, death_info, notes, dataset_source, first_name, "
        "middle_name, maiden_name, married_last_name, "
        "evidence_level, suffix) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, "
        "?, ?, ?, ?)",
        (RETIRE, r_armed["name"], r_armed["source_page"],
         r_armed["birth_info"], r_armed["death_info"],
         r_armed["notes"], r_armed["dataset_source"],
         r_armed["first_name"], r_armed["middle_name"],
         r_armed["maiden_name"], r_armed["married_last_name"],
         r_armed["evidence_level"], r_armed["suffix"]))
    for pid, name in ((11247, "Hester A. Morris Davis"),
                      (12006, "Morris Davis"),
                      (8223, "Myrtle Mosley"),
                      (9396, "Pad Child 9396"),
                      (8589, "Maurice Allen Mosley")):
        cur.execute("INSERT INTO persons (person_id, name) "
                    "VALUES (?, ?)", (pid, name))
    pad_persons = before["persons"] - 7
    cur.executemany(
        "INSERT INTO persons (person_id, name) VALUES (?, ?)",
        [(900000 + i, "Pad Person %d" % i) for i in range(pad_persons)])

    seeded_cits = 0
    for fid, (ftype, value) in KEPT_SHAPES.items():
        cur.execute(
            "INSERT INTO facts (fact_id, person_id, fact_type, "
            "value_string) VALUES (?, ?, ?, ?)",
            (fid, PID, ftype, value))
        cur.execute(
            "INSERT INTO citations (citation_id, fact_id, source_id, "
            "evidence_text) VALUES (?, ?, 148, 'audit text')",
            (500000 + fid, fid))
        seeded_cits += 1
    seeded_cits += seed_spec_fact(cur, spec["move_fact"], RETIRE)
    for entry in spec["detach_facts"]:
        seeded_cits += seed_spec_fact(cur, entry, entry["person_id"])
    for entry in spec["retire_person"]["facts"]:
        seeded_cits += seed_spec_fact(cur, entry, RETIRE)
    n_facts = len(KEPT_SHAPES) + 1 + len(spec["detach_facts"]) \
        + len(spec["retire_person"]["facts"])
    pad_facts = before["facts"] - n_facts
    cur.executemany(
        "INSERT INTO facts (fact_id, person_id, fact_type) "
        "VALUES (?, 900000, 'Name')",
        [(800000 + i,) for i in range(pad_facts)])
    pad_cits = before["citations"] - seeded_cits
    cur.executemany(
        "INSERT INTO citations (citation_id, fact_id, source_id, "
        "evidence_text) VALUES (?, 800000, 1, 'pad')",
        [(700000 + i,) for i in range(pad_cits)])

    rel_entries = list(spec["relationship_gates"]) \
        + list(spec["retire_person"]["relationships"])
    mock_rel_ids = {}
    for i, entry in enumerate(rel_entries):
        mid = 900301 + i
        mock_rel_ids[(entry["person_a_id"], entry["person_b_id"],
                      entry["relationship_type"])] = mid
        cur.execute(
            "INSERT INTO relationships (id, person_a_id, "
            "person_b_id, relationship_type, evidence_text, "
            "certainty) VALUES (?, ?, ?, ?, ?, ?)",
            (mid, entry["person_a_id"], entry["person_b_id"],
             entry["relationship_type"], entry["evidence_text"],
             entry["certainty"]))
    pad_rels = before["relationships"] - len(rel_entries)
    cur.executemany(
        "INSERT INTO relationships (id, person_a_id, person_b_id, "
        "relationship_type) VALUES (?, 900000, 900001, 'spouse')",
        [(700000 + i,) for i in range(pad_rels)])

    cur.executemany(
        "INSERT INTO sources (source_id, title) VALUES (?, 'pad')",
        [(600000 + i,) for i in range(before["sources"])])

    for i, photo_id in enumerate(PHOTOS_8158):
        cur.execute(
            "INSERT INTO person_photos (id, person_id, photo_id, "
            "confidence_score, is_primary) VALUES (?, ?, ?, 1.0, ?)",
            (900401 + i, PID, photo_id, 1 if i == 0 else 0))
    cur.execute(
        "INSERT INTO person_photos (id, person_id, photo_id, "
        "confidence_score, is_primary) VALUES (?, ?, 3415, 1.0, 0)",
        (MOCK_PHOTO_ROW_2646, RETIRE))
    pad_photos = before["person_photos"] - len(PHOTOS_8158) - 1
    cur.executemany(
        "INSERT INTO person_photos (id, person_id, photo_id, "
        "is_primary) VALUES (?, 900000, 1, 0)",
        [(i + 1,) for i in range(pad_photos)])
    cur.execute(
        "INSERT INTO unified_photo_catalog (id, photo_id, "
        "normalized_filename, original_filename, local_image_path, "
        "sha256_hash, primary_person_id) VALUES (3415, 3415, "
        "'1940_hershel_david.json', '1940_Hershel_David.json', "
        "'assets/archive_media/documents/1940_Hershel_David.json', "
        "'deadbeef', ?)", (RETIRE,))
    conn.commit()
    conn.close()
    return mock_rel_ids


def rearm_pkg_copy(pkg_dir, mock_rel_ids):
    """Rewrite the temp spec copy's relationship and photo-link ids
    from the mock (the shipped JSON keeps its live-armed ids)."""
    path = os.path.join(pkg_dir, SPEC_NAME)
    with open(path, encoding="utf-8") as fh:
        spec = json.load(fh)
    for entry in spec["relationship_gates"]:
        entry["id"] = mock_rel_ids[(entry["person_a_id"],
                                    entry["person_b_id"],
                                    entry["relationship_type"])]
    for entry in spec["retire_person"]["relationships"]:
        entry["id"] = mock_rel_ids[(entry["person_a_id"],
                                    entry["person_b_id"],
                                    entry["relationship_type"])]
    spec["retire_person"]["person_photos"][0]["id"] = \
        MOCK_PHOTO_ROW_2646
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(spec, fh, indent=2, ensure_ascii=False)
    return spec


def stage_pkg(tmp, spec):
    pkg_dir = os.path.join(tmp, "pkg")
    os.makedirs(pkg_dir)
    shutil.copy(os.path.join(HERE, APPLY_NAME), pkg_dir)
    with open(os.path.join(pkg_dir, SPEC_NAME), "w",
              encoding="utf-8") as fh:
        json.dump(spec, fh, indent=2, ensure_ascii=False)
    return pkg_dir


def run_apply(pkg_dir, db_path):
    return subprocess.run(
        [sys.executable, os.path.join(pkg_dir, APPLY_NAME), db_path],
        capture_output=True, text=True)


def counts(db_path):
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    out = {}
    for table in ("persons", "facts", "citations", "relationships",
                  "sources", "person_photos"):
        cur.execute("SELECT COUNT(*) FROM %s" % table)
        out[table] = cur.fetchone()[0]
    conn.close()
    return out


def main():
    with open(SPEC_PATH, encoding="utf-8") as fh:
        spec = json.load(fh)
    shipped_md5 = hashlib.md5(open(SPEC_PATH, "rb").read()).hexdigest()

    tmp = tempfile.mkdtemp(prefix="hersel-harness-")
    try:
        # --- Mock A: clean run -----------------------------------
        db_a = os.path.join(tmp, "mock_a.db")
        rel_ids = build_mock(db_a, spec)
        conn = sqlite3.connect(db_a)
        cur = conn.cursor()
        keep_before = {}
        for entry in spec["relationship_gates"]:
            mid = rel_ids[(entry["person_a_id"], entry["person_b_id"],
                           entry["relationship_type"])]
            cur.execute("SELECT * FROM relationships WHERE id = ?",
                        (mid,))
            keep_before[mid] = cur.fetchone()
        conn.close()

        pkg_a = stage_pkg(os.path.join(tmp, "a"), spec)
        mock_spec = rearm_pkg_copy(pkg_a, rel_ids)
        result = run_apply(pkg_a, db_a)
        check("A: apply exits 0", result.returncode == 0,
              result.stdout.strip().splitlines()[-1]
              if result.stdout.strip() else result.stderr[-200:])
        check("A: DONE line printed",
              "DONE: hersel-davis-infant-pair package applied."
              in result.stdout)
        got = counts(db_a)
        check("A: post counts match spec", got == spec["counts_after"],
              str(got))

        conn = sqlite3.connect(db_a)
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*) FROM persons "
                    "WHERE person_id = ?", (RETIRE,))
        check("A: profile 2646 deleted", cur.fetchone()[0] == 0)
        cur.execute("SELECT person_id FROM facts WHERE fact_id = ?",
                    (spec["move_fact"]["fact_id"],))
        row = cur.fetchone()
        check("A: fact 16041 moved to 8158",
              row is not None and row[0] == PID)
        cur.execute("SELECT citation_id FROM citations "
                    "WHERE fact_id = ?", (spec["move_fact"]["fact_id"],))
        check("A: fact 16041 keeps only citation 14851",
              [r[0] for r in cur.fetchall()]
              == spec["move_fact"]["kept_citation_ids"])
        cur.execute("SELECT fact_id FROM facts WHERE person_id = ?",
                    (PID,))
        check("A: 8158 fact set is the after set",
              sorted(r[0] for r in cur.fetchall())
              == sorted(spec["fact_set_after"][str(PID)]))
        for entry in spec["detach_facts"]:
            cur.execute("SELECT COUNT(*) FROM facts "
                        "WHERE fact_id = ?", (entry["fact_id"],))
            check("A: infant fact %s gone" % entry["fact_id"],
                  cur.fetchone()[0] == 0)
        for entry in spec["retire_person"]["facts"]:
            cur.execute("SELECT COUNT(*) FROM facts "
                        "WHERE fact_id = ?", (entry["fact_id"],))
            check("A: retired fact %s gone" % entry["fact_id"],
                  cur.fetchone()[0] == 0)
        for entry in spec["retire_person"]["relationships"]:
            mid = rel_ids[(entry["person_a_id"], entry["person_b_id"],
                           entry["relationship_type"])]
            cur.execute("SELECT COUNT(*) FROM relationships "
                        "WHERE id = ?", (mid,))
            check("A: duplicate rel (%s->%s) gone"
                  % (entry["person_a_id"], entry["person_b_id"]),
                  cur.fetchone()[0] == 0)
        intact = True
        for mid, before_row in keep_before.items():
            cur.execute("SELECT * FROM relationships WHERE id = ?",
                        (mid,))
            if cur.fetchone() != before_row:
                intact = False
        check("A: six keep-gate relationships byte-identical", intact)
        cur.execute("SELECT notes FROM persons WHERE person_id = ?",
                    (PID,))
        notes = cur.fetchone()[0]
        check("A: notes equal armed + append",
              notes == spec["person_rows"][str(PID)]["notes"]
              + spec["notes_append"]["append"])
        cur.execute("SELECT COUNT(*) FROM person_photos "
                    "WHERE person_id = ?", (RETIRE,))
        check("A: no photo links remain on 2646",
              cur.fetchone()[0] == 0)
        cur.execute("SELECT primary_person_id FROM "
                    "unified_photo_catalog WHERE photo_id = 3415")
        check("A: photo catalog primary nulled for photo 3415",
              cur.fetchone()[0] is None)
        cur.execute("SELECT COUNT(*) FROM facts WHERE person_id = ?",
                    (RETIRE,))
        check("A: no facts reference 2646", cur.fetchone()[0] == 0)
        conn.close()

        reg_path = os.path.join(pkg_a, "unassigned_evidence_register.json")
        with open(reg_path, encoding="utf-8") as fh:
            reg = json.load(fh)
        check("A: register records the retired person",
              reg["retired_person"] is not None
              and reg["retired_person"]["name"] == "Hershel Davis")
        check("A: register holds 8 detached facts",
              len(reg["detached_facts"]) == 8,
              str(len(reg["detached_facts"])))
        check("A: register holds 1 detached citation",
              len(reg["detached_citations"]) == 1
              and reg["detached_citations"][0]["citation_id"] == 20773)
        check("A: register holds 2 detached relationships",
              len(reg["detached_relationships"]) == 2)
        check("A: register holds 1 detached photo link",
              len(reg["detached_person_photos"]) == 1
              and reg["detached_person_photos"][0]["photo_id"] == 3415)
        check("A: register holds the catalog update",
              len(reg["upc_updates"]) == 1
              and reg["upc_updates"][0]["photo_id"] == 3415)

        # --- Mock A re-run: idempotent ---------------------------
        result2 = run_apply(pkg_a, db_a)
        check("A2: re-run exits 0 with ALREADY APPLIED",
              result2.returncode == 0
              and "ALREADY APPLIED" in result2.stdout)
        check("A2: counts unchanged after re-run",
              counts(db_a) == spec["counts_after"])

        # --- Mock B: tampered notes abort ------------------------
        db_b = os.path.join(tmp, "mock_b.db")
        rel_ids_b = build_mock(db_b, spec, tamper_notes=True)
        pkg_b = stage_pkg(os.path.join(tmp, "b"), spec)
        rearm_pkg_copy(pkg_b, rel_ids_b)
        result_b = run_apply(pkg_b, db_b)
        check("B: tampered notes abort the apply",
              result_b.returncode != 0
              and "ABORTED" in result_b.stdout,
              result_b.stdout.strip().splitlines()[-1]
              if result_b.stdout.strip() else "")
        check("B: counts unchanged after abort",
              counts(db_b) == spec["counts_before"])
        conn = sqlite3.connect(db_b)
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*) FROM persons "
                    "WHERE person_id = ?", (RETIRE,))
        check("B: profile 2646 untouched after abort",
              cur.fetchone()[0] == 1)
        conn.close()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    after_md5 = hashlib.md5(open(SPEC_PATH, "rb").read()).hexdigest()
    check("shipped spec JSON unchanged (md5)", after_md5 == shipped_md5,
          after_md5)

    failed = [c for c in CHECKS if not c[1]]
    print("=" * 60)
    print("HARNESS: %d/%d checks passed"
          % (len(CHECKS) - len(failed), len(CHECKS)))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
