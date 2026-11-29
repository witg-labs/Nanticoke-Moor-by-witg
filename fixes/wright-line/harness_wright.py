#!/usr/bin/env python3
"""Standalone harness for the Wright line package.

Builds a mock DB at the live pre-state counts with the touched
profiles seeded at their live person ids. The armed fact ids and
relationship row ids in the shipped package JSON are the LIVE ids,
so the harness RE-ARMS a copy of the spec from the mock it built
(every gated fact id and relationship row id is read back from the
mock, never inherited from the shipped JSON and never hard-coded),
runs the apply script against the re-armed copy, and asserts the
end state. The shipped JSON on disk is never modified. NOT a
pytest file.
Run: .venv/bin/python fixes/wright-line/harness_wright.py
"""
import copy
import json
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SHIPPED = json.loads((HERE / "wright_line_package.json").read_text())
CHECKS = [0, 0]
ARMED = {"fact_ids": {}, "rel_rows": {}}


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
    """)
    # Touched and fenced profiles at their live person ids. 8911's
    # real name is unknown (that is the Horace follow-up question);
    # the package never gates on it, so a seed label stands in.
    targets = {493: "David Wright Emily Johnson",
               497: "David W. Wright",
               766: "Isaac Clinton Harmon",
               790: "Ephraim Lincoln Harmon",
               7941: "Emily C. Johnson Wright",
               7989: "Talbert Wright",
               8712: "George Harvey Morris",
               8911: "Seed Person 8911",
               9963: "Arabella B. Wright",
               9964: "Agnes Beatrice Wright",
               10538: "Agnes V Wright",
               12036: "Elizabeth Patience Harmon"}
    cur.executemany("INSERT INTO persons (person_id, name) VALUES (?,?)",
                    [(pid, name) for pid, name in targets.items()])
    fillers = []
    fid = 1
    while len(fillers) < 3824 - len(targets):
        if fid not in targets:
            fillers.append((fid, f"Filler Person {fid}"))
        fid += 1
    cur.executemany("INSERT INTO persons (person_id, name) VALUES (?,?)",
                    fillers)
    # Sources: fillers to 2712, with the three cited sources armed
    # at their live ids, titles, urls, and datasets.
    armed_sources = {s["source_id"]: s for s in SHIPPED["gates"]["sources"]}
    src_rows = [(i, f"Filler source {i}", None, "filler")
                for i in range(1, 2713) if i not in armed_sources]
    src_rows += [(s["source_id"], s["title"], s["url"], s["dataset"])
                 for s in armed_sources.values()]
    cur.executemany("INSERT INTO sources (source_id, title, url, dataset)"
                    " VALUES (?,?,?,?)", src_rows)
    # Armed facts: auto-assigned mock ids, captured in insert order.
    # Counts per profile match the live audit (7941: 7, 7989: 7,
    # 10538: 5, 12036: 4); types are stand-ins, only the sets gate.
    def add_fact(pid, ftype):
        cur.execute("INSERT INTO facts (person_id, fact_type)"
                    " VALUES (?,?)", (pid, ftype))
        fid_ = cur.lastrowid
        cur.execute("INSERT INTO citations (fact_id, source_id,"
                    " evidence_text) VALUES (?,?,?)",
                    (fid_, 611, "seed citation"))
        return fid_

    ARMED["fact_ids"][7941] = [add_fact(7941, t) for t in
                               ("Name", "Birth", "Death", "Marriage",
                                "Racial Classification", "Burial",
                                "Census")]
    ARMED["fact_ids"][7989] = [add_fact(7989, t) for t in
                               ("Name", "Birth", "Death", "Death",
                                "Burial", "Census", "Marriage")]
    ARMED["fact_ids"][10538] = [add_fact(10538, t) for t in
                                ("Name", "Birth", "Death", "Census",
                                 "Marriage")]
    ARMED["fact_ids"][12036] = [add_fact(12036, t) for t in
                                ("Name", "Birth", "Death", "Burial")]
    used = set()
    for v in ARMED["fact_ids"].values():
        used |= set(v)
    filler = []
    fid = 1
    while len(used) + len(filler) < 25966:
        if fid not in used:
            filler.append((fid, 1, "Name"))
        fid += 1
    cur.executemany("INSERT INTO facts (fact_id, person_id, fact_type)"
                    " VALUES (?,?,?)", filler)
    # Citations: 23 seeded above; fillers bring the total to 35577.
    n_cit = cur.execute("SELECT COUNT(*) FROM citations").fetchone()[0]
    cur.executemany("INSERT INTO citations (fact_id, source_id,"
                    " evidence_text) VALUES (?,?,?)",
                    [(filler[0][0], 1270, "filler citation")]
                    * (35577 - n_cit))
    # Relationships: the armed rows touching 10538 and 12036,
    # auto-assigned mock ids captured for re-arming.
    def add_rel(a, b, rtype, ev=None):
        cur.execute("INSERT INTO relationships (person_a_id, person_b_id,"
                    " relationship_type, evidence_text) VALUES (?,?,?,?)",
                    (a, b, rtype, ev))
        return cur.lastrowid

    ARMED["rel_rows"][10538] = [
        {"id": add_rel(8712, 10538, "spouse"), "a": 8712, "b": 10538,
         "type": "spouse"},
        {"id": add_rel(8911, 10538, "child_of"), "a": 8911, "b": 10538,
         "type": "child_of"},
        {"id": add_rel(10538, 8911, "parent_of"), "a": 10538, "b": 8911,
         "type": "parent_of"}]
    ARMED["rel_rows"][12036] = [
        {"id": add_rel(790, 12036, "spouse"), "a": 790, "b": 12036,
         "type": "spouse"},
        {"id": add_rel(766, 12036, "child_of"), "a": 766, "b": 12036,
         "type": "child_of"}]
    used = {r[0] for r in cur.execute("SELECT id FROM relationships")}
    filler = []
    rid = 1
    while len(used) + len(filler) < 3939:
        if rid not in used:
            filler.append((rid, 1, 2, "spouse"))
        rid += 1
    cur.executemany("INSERT INTO relationships (id, person_a_id,"
                    " person_b_id, relationship_type) VALUES (?,?,?,?)",
                    filler)
    # person_photos: fillers to 3219, is_primary left at its default.
    cur.executemany("INSERT INTO person_photos (id, person_id, photo_id)"
                    " VALUES (?,?,?)",
                    [(i, 1, 1) for i in range(1, 3220)])
    con.commit()
    con.close()


def rearm():
    """Copy the shipped spec and rewrite every gated id from ARMED."""
    spec = copy.deepcopy(SHIPPED)
    for g in spec["gates"]["persons"]:
        pid_ = g["person_id"]
        if g["fact_ids"] is not None:
            g["fact_ids"] = ARMED["fact_ids"][pid_]
        if pid_ in ARMED["rel_rows"]:
            g["relationship_rows"] = ARMED["rel_rows"][pid_]
    return spec


def main():
    tmp = Path(tempfile.mkdtemp(prefix="wright-harness-"))
    pkg = tmp / "fixes" / "wright-line"
    pkg.mkdir(parents=True)
    for f in HERE.iterdir():
        if f.is_file() and f.name != Path(__file__).name:
            shutil.copy2(f, pkg / f.name)
    (tmp / "preservation_output").mkdir()
    db = tmp / "preservation_output" / "genealogy_preservation.db"
    build_mock(db)
    (pkg / "wright_line_package.json").write_text(
        json.dumps(rearm(), indent=1))

    def run():
        return subprocess.run(
            [sys.executable, str(pkg / "apply_wright_line_package.py")],
            cwd=tmp, capture_output=True, text=True)

    r = run()
    print(r.stdout[-2500:])
    if r.stderr:
        print("STDERR:", r.stderr[-500:])
    check(r.returncode == 0, "apply exits 0")
    check("COMMITTED" in r.stdout, "apply commits")

    con = sqlite3.connect(db)
    cur = con.cursor()
    q = lambda s, a=(): cur.execute(s, a).fetchone()[0]
    check(q("SELECT COUNT(*) FROM persons") == 3825, "persons 3825")
    check(q("SELECT COUNT(*) FROM facts") == 25969, "facts 25969")
    check(q("SELECT COUNT(*) FROM citations") == 35580,
          "citations 35580")
    check(q("SELECT COUNT(*) FROM relationships") == 3945,
          "relationships 3945 (+6)")
    check(q("SELECT COUNT(*) FROM sources") == 2712, "sources 2712")
    check(q("SELECT COUNT(*) FROM person_photos") == 3219,
          "person_photos 3219")

    hit = cur.execute("SELECT person_id, birth_info, death_info,"
                      " dataset_source, evidence_level, notes FROM"
                      " persons WHERE name='David W. Wright (1846-1913)'").fetchone()
    check(bool(hit), "David W. Wright created")
    david = hit[0] if hit else -1
    check(hit and hit[1] == "25 May 1846" and hit[2] == "30 Oct 1913",
          "David carries the compilation dates")
    check(hit and hit[3] == "mitsawokett_compilation"
          and hit[4] == 1, "David dataset_source and evidence_level")
    check(hit and "Wright line package" in (hit[5] or "")
          and "2466" in (hit[5] or ""),
          "David notes carry the marker and the 2466 candidate flag")
    check(q("SELECT COUNT(*) FROM facts WHERE person_id=?",
            (david,)) == 3, "David has exactly 3 facts")
    check(q("SELECT COUNT(*) FROM citations ci JOIN facts fa"
            " ON ci.fact_id=fa.fact_id WHERE fa.person_id=?"
            " AND ci.source_id=611", (david,)) == 3,
          "all 3 of David's facts cite source 611")

    def rel(a, b, t):
        return q("SELECT COUNT(*) FROM relationships WHERE"
                 " person_a_id=? AND person_b_id=?"
                 " AND relationship_type=?", (a, b, t))

    check(rel(david, 7941, "spouse") == 1, "spouse David <-> 7941")
    check(rel(7989, david, "child_of") == 1, "7989 child_of David")
    check(rel(7989, 7941, "child_of") == 1, "7989 child_of 7941")
    check(rel(12036, 7989, "child_of") == 1, "12036 child_of 7989")
    check(rel(10538, david, "child_of") == 1, "10538 child_of David")
    check(rel(10538, 7941, "child_of") == 1, "10538 child_of 7941")
    check(q("SELECT COUNT(*) FROM relationships WHERE person_a_id=?"
            " OR person_b_id=?", (david, david)) == 3,
          "exactly 3 rows touch David (spouse + 2 as parent)")

    for pid_, n in ((7941, 7), (7989, 7), (10538, 5), (12036, 4)):
        check(q("SELECT COUNT(*) FROM facts WHERE person_id=?",
                (pid_,)) == n, f"{pid_} fact count unchanged at {n}")
        kept = [r_[0] for r_ in cur.execute(
            "SELECT fact_id FROM facts WHERE person_id=?", (pid_,))]
        check(sorted(kept) == sorted(ARMED["fact_ids"][pid_]),
              f"{pid_} keeps exactly its armed facts")
        notes = cur.execute("SELECT notes FROM persons WHERE"
                            " person_id=?", (pid_,)).fetchone()[0]
        check(notes and "Wright line package" in notes,
              f"{pid_} notes carry the package marker")
    check(q("SELECT name FROM persons WHERE person_id=7989")
          == "Talbert Wright", "7989 NOT renamed")
    check(q("SELECT COUNT(*) FROM relationships WHERE person_a_id=493"
            " OR person_b_id=493") == 0, "493 fenced out, still unlinked")
    check(q("SELECT name FROM persons WHERE person_id=493")
          == "David Wright Emily Johnson", "493 untouched")
    for pid_ in (9963, 9964):
        check(q("SELECT COUNT(*) FROM relationships WHERE"
                " person_a_id=? OR person_b_id=?", (pid_, pid_)) == 0,
              f"{pid_} gained no relationships")
        notes = cur.execute("SELECT notes FROM persons WHERE"
                            " person_id=?", (pid_,)).fetchone()[0]
        check(not notes or "Wright line package" not in notes,
              f"{pid_} notes untouched")
    check(q("SELECT COUNT(*) FROM persons WHERE name LIKE"
            " 'Horace%'") == 0, "no Horace profile created (deferred)")
    con.close()

    r2 = run()
    check("ALREADY APPLIED" in r2.stdout, "second run is a no-op")
    print(f"\n{CHECKS[1]}/{CHECKS[0]} checks passed")
    return 0 if CHECKS[0] == CHECKS[1] else 1


if __name__ == "__main__":
    sys.exit(main())
