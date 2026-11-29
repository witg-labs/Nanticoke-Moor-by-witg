#!/usr/bin/env python3
"""Standalone harness for the Carney-Miller package.

Builds a mock DB at the live pre-state counts with the touched
profiles and armed rows at their live ids, runs the apply script
against it, and asserts the end state. NOT a pytest file.
Run: .venv/bin/python fixes/carney-miller-family/harness_carney.py
"""
import json
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
CHECKS = [0, 0]


def check(cond, label):
    CHECKS[0] += 1
    if cond:
        CHECKS[1] += 1
        print("  ok:", label)
    else:
        print("  FAIL:", label)


def build_mock(db):
    con = sqlite3.connect(db)
    cur = con.cursor()
    cur.executescript("""
    CREATE TABLE persons (person_id INTEGER PRIMARY KEY, name TEXT NOT NULL,
      source_page TEXT, birth_info TEXT, death_info TEXT, notes TEXT,
      dataset_source TEXT DEFAULT 'lynncjackson', first_name TEXT,
      middle_name TEXT, maiden_name TEXT, married_last_name TEXT,
      evidence_level INTEGER DEFAULT 1, suffix TEXT);
    CREATE TABLE facts (fact_id INTEGER PRIMARY KEY, person_id INTEGER,
      fact_type TEXT NOT NULL, date_string TEXT, place_string TEXT,
      value_string TEXT, place_id INTEGER);
    CREATE TABLE citations (citation_id INTEGER PRIMARY KEY,
      fact_id INTEGER, source_id INTEGER, evidence_text TEXT);
    CREATE TABLE relationships (id INTEGER PRIMARY KEY, person_a_id INTEGER,
      person_b_id INTEGER, relationship_type TEXT, evidence_text TEXT,
      certainty TEXT DEFAULT 'confirmed');
    CREATE TABLE sources (source_id INTEGER PRIMARY KEY, title TEXT,
      url TEXT, dataset TEXT);
    CREATE TABLE person_photos (id INTEGER PRIMARY KEY, person_id INTEGER,
      photo_id INTEGER, confidence_score REAL DEFAULT 1.0,
      is_primary INTEGER NOT NULL DEFAULT 0);
    CREATE TABLE unified_photo_catalog (photo_id INTEGER PRIMARY KEY,
      primary_person_id INTEGER, primary_person_name TEXT);
    CREATE TABLE photo_catalog (photo_id INTEGER PRIMARY KEY,
      primary_person_id INTEGER, primary_person_name TEXT);
    """)
    targets = {1693: "Phoebe Carney", 2208: "Enoch Miller",
               6459: "Elizabeth Miller Parrish", 2204: "Gustavus Carney",
               2205: "Sarah Carney", 2207: "Levi Carney",
               2210: "Cornelia Ann Carney", 2211: "Sally Carney",
               2212: "Eliza Carney", 175: "Debrix Miller",
               174: "Sarah Concilor"}
    cur.executemany("INSERT INTO persons (person_id, name) VALUES (?,?)",
                    [(pid, name) for pid, name in targets.items()])
    fillers = []
    fid = 1
    while len(fillers) < 3807 - len(targets):
        if fid not in targets:
            fillers.append((fid, f"Filler Person {fid}"))
        fid += 1
    cur.executemany("INSERT INTO persons (person_id, name) VALUES (?,?)",
                    fillers)
    # sources: fillers to 2701, with real datasets at 658 and 1448
    cur.executemany("INSERT INTO sources (source_id, title, dataset)"
                    " VALUES (?,?,?)",
                    [(i, f"Filler source {i}", "filler")
                     for i in range(1, 2702)])
    cur.execute("UPDATE sources SET dataset='lynncjackson' WHERE "
                "source_id=658")
    cur.execute("UPDATE sources SET dataset='findagrave' WHERE "
                "source_id=1448")
    # facts: 6459 six (armed ids), 175 twelve (incl. 14463/14560),
    # then fillers up to 25935
    facts = [(5747, 6459, "Name", None), (5748, 6459, "Name", None),
             (22646, 6459, "Birth", "1880"), (22647, 6459, "Census", "1880"),
             (22648, 6459, "Social Security Application", "1880"),
             (22649, 6459, "Marriage", None),
             (310, 175, "Name", None), (311, 175, "Birth", "15 Apr 1879"),
             (312, 175, "Death", "27 Feb 1902 (aged 22)"),
             (14463, 175, "Document Mention", None),
             (14560, 175, "Document Mention", None),
             (14631, 175, "Document Mention", None),
             (15138, 175, "Document Mention", None),
             (15354, 175, "Document Mention", None),
             (15475, 175, "Document Mention", None),
             (16409, 175, "Burial", "27 Feb 1902 (aged 22)"),
             (16410, 175, "Census", "1880"),
             (16411, 175, "Marriage", None)]
    cur.executemany("INSERT INTO facts (fact_id, person_id, fact_type,"
                    " date_string) VALUES (?,?,?,?)", facts)
    used = {f[0] for f in facts}
    filler = []
    fid = 1
    while len(facts) + len(filler) < 25935:
        if fid not in used:
            filler.append((fid, 1, "Name", None))
        fid += 1
    cur.executemany("INSERT INTO facts (fact_id, person_id, fact_type,"
                    " date_string) VALUES (?,?,?,?)", filler)
    cur.executemany(
        "INSERT INTO citations (fact_id, source_id, evidence_text)"
        " VALUES (?,?,?)",
        [(22646, 1270, "boilerplate"), (22647, 856, "boilerplate"),
         (22647, 862, "boilerplate"), (22648, 1281, "boilerplate"),
         (22649, 1270, "boilerplate"), (14463, 651, "widow mention"),
         (14560, 658, "widow mention")])
    # relationships: fillers to 3903, row 45 = (174, 175, spouse)
    cur.executemany("INSERT INTO relationships (id, person_a_id,"
                    " person_b_id, relationship_type) VALUES (?,?,?,?)",
                    [(i, 1, 2, "spouse") for i in range(1, 3904) if i != 45])
    cur.execute("INSERT INTO relationships (id, person_a_id, person_b_id,"
                " relationship_type, evidence_text) VALUES (45, 174, 175,"
                " 'spouse', 'Sarah Concilor who married Debrix Miller"
                "(died before 1845)')")
    # person_photos: fillers to 3220 incl. the two armed rows
    cur.executemany("INSERT INTO person_photos (id, person_id, photo_id)"
                    " VALUES (?,?,?)",
                    [(i, 1, 1) for i in range(1, 3221)
                     if i not in (206533, 207360)][:3218])
    cur.execute("INSERT INTO person_photos (id, person_id, photo_id,"
                " is_primary) VALUES (206533, 1693, 1527, 1)")
    cur.execute("INSERT INTO person_photos (id, person_id, photo_id,"
                " is_primary) VALUES (207360, 2208, 1527, 1)")
    for tbl in ("unified_photo_catalog", "photo_catalog"):
        cur.execute(f"INSERT INTO {tbl} (photo_id, primary_person_id,"
                    " primary_person_name) VALUES (1527, 1693,"
                    " 'Phoebe Carney')")
    con.commit()
    con.close()


def main():
    tmp = Path(tempfile.mkdtemp(prefix="carney-harness-"))
    pkg = tmp / "fixes" / "carney-miller-family"
    pkg.mkdir(parents=True)
    for f in HERE.iterdir():
        if f.is_file() and f.name != Path(__file__).name:
            shutil.copy2(f, pkg / f.name)
    (tmp / "preservation_output").mkdir()
    db = tmp / "preservation_output" / "genealogy_preservation.db"
    build_mock(db)

    def run():
        return subprocess.run(
            [sys.executable, str(pkg / "apply_carney_miller_package.py")],
            cwd=tmp, capture_output=True, text=True)

    r = run()
    print(r.stdout[-2500:])
    check(r.returncode == 0, "apply exits 0")
    check("COMMITTED" in r.stdout, "apply commits")

    con = sqlite3.connect(db)
    cur = con.cursor()
    q = lambda s, a=(): cur.execute(s, a).fetchone()[0]
    check(q("SELECT COUNT(*) FROM persons") == 3814, "persons 3814")
    check(q("SELECT COUNT(*) FROM sources") == 2708, "sources 2708")
    check(q("SELECT COUNT(*) FROM relationships") == 3927,
          "relationships 3927")
    check(q("SELECT COUNT(*) FROM person_photos") == 3220,
          "person_photos 3220")
    check(q("SELECT COUNT(*) FROM facts") == 25961, "facts 25961")
    ids = {r[1]: r[0] for r in cur.execute(
        "SELECT person_id, name FROM persons WHERE name IN"
        " ('Thomas Carney','Debrix Miller (died before 1845)','Enoch D. Miller',"
        " 'Phoebe A. Carney Miller','Delorix Miller','Thomas Miller',"
        " 'Ella Frances Miller') AND person_id > 3807")}
    check(len(ids) == 7, f"seven new persons: {sorted(ids)}")
    # the pre-existing filler 'Thomas Miller' name would have collided;
    # the mock names fillers uniquely, so the new one is the >12024 row.
    debrix = ids["Debrix Miller (died before 1845)"]
    check(q("SELECT person_b_id FROM relationships WHERE id=45") == debrix,
          "spouse row 45 re-pointed to elder Debrix")
    check(q("SELECT person_id FROM facts WHERE fact_id=14463") == debrix
          and q("SELECT person_id FROM facts WHERE fact_id=14560") == debrix,
          "widow mentions moved to elder Debrix")
    check(q("SELECT COUNT(*) FROM facts WHERE person_id=175") == 10,
          "175 keeps 10 facts")
    check(q("SELECT COUNT(*) FROM facts WHERE person_id=6459") == 4,
          "6459 has 4 facts after rebuild")
    check(q("SELECT COUNT(*) FROM facts WHERE fact_id IN"
            " (22646,22647,22648,22649)") == 0, "boilerplate facts detached")
    check(q("SELECT COUNT(*) FROM relationships WHERE person_a_id=6459"
            " AND relationship_type='child_of'") == 2,
          "6459 linked to both parents")
    check(q("SELECT COUNT(*) FROM relationships WHERE person_a_id="
            " (SELECT person_id FROM persons WHERE name='Phoebe A. Carney"
            " Miller') AND relationship_type='child_of'") == 2,
          "Phoebe linked to Thomas and Sarah")
    rows = cur.execute("SELECT person_id FROM person_photos WHERE"
                       " photo_id=1527").fetchall()
    check(sorted(r[0] for r in rows) == sorted(
        [ids["Enoch D. Miller"], ids["Phoebe A. Carney Miller"]]),
        "photo 1527 on the new Enoch and Phoebe only")
    check(q("SELECT primary_person_id FROM unified_photo_catalog WHERE"
            " photo_id=1527") == ids["Phoebe A. Carney Miller"],
          "catalog primary re-pointed to Phoebe")
    reg = json.loads((pkg / "unassigned_evidence_register.json").read_text())
    check(len(reg) == 4, "register holds the 4 detached facts")
    con.close()

    r2 = run()
    check("ALREADY APPLIED" in r2.stdout, "second run is a no-op")
    print(f"\n{CHECKS[1]}/{CHECKS[0]} checks passed")
    return 0 if CHECKS[0] == CHECKS[1] else 1


if __name__ == "__main__":
    sys.exit(main())
