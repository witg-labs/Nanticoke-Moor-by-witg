#!/usr/bin/env python3
"""Standalone harness for the Bulk Phase 2 Batch 1 split package.

Builds a mock DB at the live pre-state counts with the five
split profiles seeded at their live person ids and their live
fact/citation/relationship/photo structure (ids auto-assigned
by the mock). The armed ids in the shipped package JSON are
the LIVE ids, so the harness RE-ARMS a copy of the spec from
the mock it built (every gated fact id, citation id,
relationship row id and person_photos row id is read back from
the mock, never inherited from the shipped JSON and never
hard-coded), runs the apply script against the re-armed copy,
and asserts the end state. The shipped JSON on disk is never
modified. NOT a pytest file.
Run: .venv/bin/python fixes/bulk-batch1/harness_bulk1.py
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
SHIPPED = json.loads((HERE / "bulk_batch1_package.json").read_text())
CHECKS = [0, 0]
FACT_MAP = {}   # live fact_id -> mock fact_id
CIT_MAP = {}    # live citation_id -> mock citation_id
REL_MAP = {}    # live relationship id -> mock id
PHOTO_ROW_MAP = {}  # live person_photos id -> mock id

# (live_fact_id, fact_type, date_string, value_string,
#  [(live_citation_id, source_id, evidence_text), ...])
SEED_FACTS = {
    135: [
        (247, "Name", None, "Donald Coker",
         [(247, 24, "coker-j2 family text")]),
        (248, "Birth", "24 May 1924", None,
         [(248, 24, "coker-j2 family text"),
          (16641, 1270, "boilerplate")]),
        (249, "Death", "15 Jul 2015 (aged 91)", None,
         [(249, 24, "coker-j2 family text"),
          (16642, 1270, "boilerplate")]),
        (3314, "Name", None, "row: Donald Coker",
         [(3308, 222, None)]),
        (3315, "Birth", "16 Apr 1950", None, [(3309, 222, None)]),
        (3316, "Death", "25 Mar 2021 (aged 70)", None,
         [(3310, 222, None)]),
        (11700, "Marriage", "30 October 1967",
         "married Burt Schroeder   Hopewell died on "
         "30 October 1967",
         [(15410, 941, "memorial assertion"),
          (16647, 1270, "boilerplate")]),
        (12870, "Document Mention", None,
         "Documented in primary record: Alonzo Coker",
         [(11672, 690, "coker page text")]),
        (16360, "Burial", "15 Jul 2015 (aged 91)",
         "Interred in Delmarva cemetery",
         [(16643, 941, "gravestone survey")]),
        (16361, "Census", "1930", "Enumerated in 1930 Census",
         [(16644, 860, "boilerplate"), (16645, 862, "boilerplate")]),
        (16362, "Social Security Application", "1924",
         "SS-5 on file", [(16646, 1281, "boilerplate")]),
    ],
    2470: [
        (1998, "Name", None, "Mary Wright", [(1998, 139, None)]),
        (1999, "Birth", "1792", None,
         [(1999, 139, None), (20390, 1271, "boilerplate")]),
        (2000, "Death", "1888 (aged 95–96)", None,
         [(2000, 139, None), (20391, 1270, "boilerplate")]),
        (2011, "Name", None, ". Mary Wright", [(2011, 139, None)]),
        (2012, "Birth", "1792", None, [(2012, 139, None)]),
        (2013, "Death", "1888 (aged 95–96)", None,
         [(2013, 139, None)]),
        (2384, "Name", None, "Mary C. Simmons Wright",
         [(2378, 165, None)]),
        (2385, "Birth", "1792", None, [(2379, 165, None)]),
        (2386, "Death", "1888 (aged 95–96)", None,
         [(2380, 165, None)]),
        (7343, "Name", None, "Mary Wright.", [(7337, 610, None)]),
        (7344, "Birth", "12 Feb 1950", None, [(7338, 610, None)]),
        (7345, "Death", "21 Apr 2000 (aged 50)", None,
         [(7339, 610, None)]),
        (11933, "Marriage", "1840", "married sometime before 1840",
         [(15643, 1058, "memorial assertion"),
          (20395, 1270, "boilerplate")]),
        (18507, "Burial", "1888 (aged 95–96)",
         "Interred in Delmarva cemetery",
         [(20392, 1058, "gravestone survey")]),
        (18508, "Census", "1800", "Enumerated in 1800 Census",
         [(20393, 1276, "boilerplate"),
          (20394, 856, "boilerplate")]),
    ],
    4906: [
        (4238, "Name", None, ". Donald Marvin Durham",
         [(4232, 290, None)]),
        (4239, "Birth", "28 Jul 1933", None,
         [(4233, 290, None), (24338, 1270, "boilerplate")]),
        (4240, "Death", "26 Mar 2006 (aged 72)", None,
         [(4234, 290, None), (24339, 1270, "boilerplate")]),
        (4664, "Name", None, "Donald Marvin Durham",
         [(4658, 315, None)]),
        (4665, "Birth", "1914", None, [(4659, 315, None)]),
        (4666, "Death", "1987 (aged 72–73)", None,
         [(4660, 315, None)]),
        (12112, "Marriage", "18 January, 1922",
         "married Sarah Durham Elmira died in Cheswold",
         [(15822, 1128, "memorial assertion"),
          (24344, 1270, "boilerplate")]),
        (20925, "Burial", "26 Mar 2006 (aged 72)",
         "Interred in Delmarva cemetery",
         [(24340, 1128, "gravestone survey")]),
        (20926, "Census", "1940", "Enumerated in 1940 Census",
         [(24341, 861, "boilerplate"),
          (24342, 862, "boilerplate")]),
        (20927, "Social Security Application", "1933",
         "SS-5 on file", [(24343, 1281, "boilerplate")]),
    ],
    7356: [
        (959, "Name", None, "Frederick Seeney Hester Dean Seeney",
         [(959, 569, "family chart text")]),
        (960, "Birth", "1880", None,
         [(960, 569, "family chart text"),
          (28946, 1270, "boilerplate mismatched")]),
        (961, "Death", "13 Jan 1889 (aged 8–9)", None,
         [(961, 569, "family chart text"),
          (28947, 1270, "boilerplate mismatched")]),
        (6763, "Name", None, "Front: Frederick Seeney",
         [(6757, 563, None)]),
        (6764, "Birth", "2 Mar 1972", None, [(6758, 563, None)]),
        (6765, "Death", "9 May 2006 (aged 34)", None,
         [(6759, 563, None)]),
        (6811, "Name", None, "Frederick H. Seeney",
         [(6805, 566, None)]),
        (6812, "Birth", "1880", None, [(6806, 566, None)]),
        (6813, "Death", "13 Jan 1889 (aged 8–9)", None,
         [(6807, 566, None)]),
        (13213, "Document Mention", None,
         "Documented in primary record: Robert Dean",
         [(12015, 43, "dean page text")]),
        (13549, "Document Mention", None,
         "Documented in primary record: Forest Grove",
         [(12351, 59, "forest grove text")]),
        (14079, "Document Mention", None,
         "Documented in primary record: Catherine Morgan",
         [(12881, 82, "dean page text")]),
        (23656, "Burial", "9 May 2006 (aged 34)",
         "Interred in Delmarva cemetery",
         [(28948, 2219, "gravestone survey")]),
        (23657, "Social Security Application", "1972",
         "SS-5 on file", [(28949, 1281, "boilerplate")]),
        (23658, "Marriage", None,
         "Marriage record documented for Frederick Seeney",
         [(28950, 1270, "boilerplate")]),
    ],
    14: [
        (19, "Name", None, "Obediah Cott",
         [(19, 1, "bible text")]),
        (20, "Birth", "10 Mar 1845", None,
         [(20, 1, "bible text: Obediah Cott the son of John "
                 "Cott & Sallie Cott died July 25, 1848"),
          (16276, 1271, "boilerplate")]),
        (21, "Death", "5 Dec 1915 (aged 70)", None,
         [(21, 1, "bible text: Obediah Cott the son of John "
                 "Cott & Sallie Cott died July 25, 1848"),
          (16277, 1270, "boilerplate")]),
        (11237, "Name", None, "Obediah Cott the",
         [(10830, 1, "bible text")]),
        (13075, "Document Mention", None,
         "Documented in primary record: John D. Cott",
         [(11877, 36, "cott children list text"),
          (16281, 1282, "boilerplate")]),
        (15961, "Death", "July 25,  1848", "Died July 25,  1848",
         [(14771, None, "bible text")]),
        (16178, "Burial", "5 Dec 1915 (aged 70)",
         "Interred in Delmarva cemetery",
         [(16278, 1286, "gravestone survey")]),
        (16179, "Census", "1850", "Enumerated in 1850 Census",
         [(16279, 853, "boilerplate"),
          (16280, 858, "boilerplate")]),
        (16180, "Marriage", None,
         "Marriage record documented for Obediah Cott",
         [(16282, 1270, "boilerplate")]),
    ],
}

# Aligned with each split's shipped relationship_rows_expected.
SEED_RELS = {
    135: [(34, 135, 136, "spouse",
           "Donald Coker married Harriett Morgan"),
          (28888, 135, 11873, "spouse", "Documented Marriage"),
          (28889, 11873, 135, "spouse", "Documented Marriage")],
    2470: [(2853, 2470, 8603, "child_of",
            "GEDCOM Family tree linkage"),
           (2854, 2470, 8941, "child_of",
            "GEDCOM Family tree linkage")],
    4906: [(29168, 4906, 2372, "spouse", "Documented Marriage"),
           (29169, 2372, 4906, "spouse", "Documented Marriage")],
    7356: [(28852, 7356, 7401, "spouse",
            "Verified married couple Frederick Seeney & Hester "
            "Dean Seeney"),
           (30994, 7356, 7357, "spouse", "Family Group Record"),
           (30995, 7357, 7356, "spouse", "Family Group Record")],
    14: [(6, 14, 12, "child_of",
          "Obediah Cott the son of John Cott & Sallie Cott "
          "died July 25, 1848"),
         (29559, 12, 14, "parent_of", "Family Bible Register")],
}

# Aligned with each split's shipped photo_rows_expected.
SEED_PHOTOS = {
    135: [(205010, 480, 1), (205393, 482, 0)],
    2470: [(207985, 2651, 1), (207986, 2652, 0),
           (208065, 3171, 0)],
    4906: [(207779, 790, 0)],
    7356: [(208320, 2260, 1)],
    14: [],
}
PHOTO_PRIMARY = {480: 135, 482: 135, 2651: 2470, 2652: 2470,
                 3171: 2470, 790: 4906, 2260: 7356}

PERSON_ROWS = {
    135: ("Donald Coker", "coker-j2.htm", "24 May 1924",
          "15 Jul 2015 (aged 91)", "notes on 135", "lynncjackson",
          "Donald", "", "", "Coker", 3),
    2470: ("Mary C. Simmons Wright", "ApprenticeIndentures.htm",
           "1792", "1888 (aged 95–96)", "notes on 2470",
           "mitsawokett_delaware", ".", "Mary", "", "Wright", 3),
    4906: ("Donald Marvin Durham", "DurhamDonald.htm",
           "28 Jul 1933", "26 Mar 2006 (aged 72)",
           "notes on 4906", "mitsawokett_delaware", ".",
           "Donald Marvin", "", "Durham", 3),
    7356: ("Frederick Seeney", "ReedThomas&MaryMosley.htm",
           "2 Mar 1972", "9 May 2006 (aged 34)", "notes on 7356",
           "mitsawokett_delaware", "Front:", "Frederick", "",
           "Seeney", 3),
    14: ("Obediah Cott", "bible-c1.htm", "10 Mar 1845",
         "5 Dec 1915 (aged 70)", "notes on 14", "lynncjackson",
         "Obediah", "", "", "Cott", 3),
}
TOUCHING = {136: "Harriett Morgan", 11873: "Burt Schroeder",
            2372: "Sarah V. Durham", 7401: "Hester Dean Seeney",
            7357: "Harold Seeney", 12: "John Wesley Cott",
            8603: "William M Wright", 8941: "Winnie Ann Wright"}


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
    CREATE TABLE persons (person_id INTEGER PRIMARY KEY,
      name TEXT NOT NULL UNIQUE, source_page TEXT,
      birth_info TEXT, death_info TEXT, notes TEXT,
      dataset_source TEXT DEFAULT 'lynncjackson',
      first_name TEXT, middle_name TEXT, maiden_name TEXT,
      married_last_name TEXT, evidence_level INTEGER DEFAULT 1,
      suffix TEXT);
    CREATE TABLE facts (fact_id INTEGER PRIMARY KEY,
      person_id INTEGER, fact_type TEXT NOT NULL,
      date_string TEXT, place_string TEXT, value_string TEXT,
      place_id INTEGER);
    CREATE TABLE citations (citation_id INTEGER PRIMARY KEY,
      fact_id INTEGER, source_id INTEGER, evidence_text TEXT);
    CREATE TABLE relationships (id INTEGER PRIMARY KEY,
      person_a_id INTEGER, person_b_id INTEGER,
      relationship_type TEXT, evidence_text TEXT,
      certainty TEXT DEFAULT 'confirmed');
    CREATE TABLE sources (source_id INTEGER PRIMARY KEY,
      title TEXT, url TEXT, dataset TEXT);
    CREATE TABLE person_photos (id INTEGER PRIMARY KEY,
      person_id INTEGER, photo_id INTEGER,
      confidence_score REAL DEFAULT 1.0,
      is_primary INTEGER NOT NULL DEFAULT 0);
    CREATE TABLE unified_photo_catalog (
      photo_id INTEGER PRIMARY KEY,
      normalized_filename TEXT NOT NULL,
      original_filename TEXT NOT NULL,
      local_image_path TEXT NOT NULL,
      sha256_hash TEXT NOT NULL,
      primary_person_id INTEGER, title_or_caption TEXT,
      category TEXT);
    CREATE TABLE photo_catalog (photo_id INTEGER PRIMARY KEY,
      title_or_caption TEXT);
    """)
    seeded = set()
    for pid, row in PERSON_ROWS.items():
        cur.execute(
            "INSERT INTO persons (person_id, name, source_page,"
            " birth_info, death_info, notes, dataset_source,"
            " first_name, middle_name, maiden_name,"
            " married_last_name, evidence_level) VALUES "
            "(?,?,?,?,?,?,?,?,?,?,?,?)", (pid, *row))
        seeded.add(pid)
    for pid, name in TOUCHING.items():
        cur.execute("INSERT INTO persons (person_id, name) "
                    "VALUES (?,?)", (pid, name))
        seeded.add(pid)
    fillers = []
    fid = 1
    while len(fillers) < 3819 - len(seeded):
        if fid not in seeded:
            fillers.append((fid, f"Filler Person {fid}"))
        fid += 1
    cur.executemany("INSERT INTO persons (person_id, name) "
                    "VALUES (?,?)", fillers)
    filler_pid = fillers[0][0]
    cur.executemany(
        "INSERT INTO sources (source_id, title, dataset) "
        "VALUES (?,?,?)",
        [(i, f"Filler source {i}", "filler")
         for i in range(1, 2713)])
    for pid, facts in SEED_FACTS.items():
        for live_fid, ftype, dstr, vstr, cits in facts:
            cur.execute(
                "INSERT INTO facts (person_id, fact_type,"
                " date_string, value_string) VALUES (?,?,?,?)",
                (pid, ftype, dstr, vstr))
            FACT_MAP[live_fid] = cur.lastrowid
            for live_cid, sid, ev in cits:
                cur.execute(
                    "INSERT INTO citations (fact_id, source_id,"
                    " evidence_text) VALUES (?,?,?)",
                    (FACT_MAP[live_fid], sid, ev))
                CIT_MAP[live_cid] = cur.lastrowid
    n = cur.execute("SELECT COUNT(*) FROM facts").fetchone()[0]
    cur.executemany(
        "INSERT INTO facts (person_id, fact_type) VALUES (?,?)",
        [(filler_pid, "Name")] * (25972 - n))
    filler_fact = cur.execute(
        "SELECT fact_id FROM facts WHERE person_id=? LIMIT 1",
        (filler_pid,)).fetchone()[0]
    n = cur.execute("SELECT COUNT(*) FROM citations").fetchone()[0]
    cur.executemany(
        "INSERT INTO citations (fact_id, source_id,"
        " evidence_text) VALUES (?,?,?)",
        [(filler_fact, 1, "filler")] * (35587 - n))
    for pid, rels in SEED_RELS.items():
        for live_rid, a, b, rtype, ev in rels:
            cur.execute(
                "INSERT INTO relationships (person_a_id,"
                " person_b_id, relationship_type, evidence_text)"
                " VALUES (?,?,?,?)", (a, b, rtype, ev))
            REL_MAP[live_rid] = cur.lastrowid
    n = cur.execute(
        "SELECT COUNT(*) FROM relationships").fetchone()[0]
    cur.executemany(
        "INSERT INTO relationships (person_a_id, person_b_id,"
        " relationship_type) VALUES (?,?,?)",
        [(filler_pid, fillers[1][0], "spouse")] * (3943 - n))
    for pid, rows in SEED_PHOTOS.items():
        for live_row, photo_id, is_primary in rows:
            cur.execute(
                "INSERT INTO person_photos (person_id, photo_id,"
                " is_primary) VALUES (?,?,?)",
                (pid, photo_id, is_primary))
            PHOTO_ROW_MAP[live_row] = cur.lastrowid
    n = cur.execute(
        "SELECT COUNT(*) FROM person_photos").fetchone()[0]
    cur.executemany(
        "INSERT INTO person_photos (person_id, photo_id) "
        "VALUES (?,?)", [(filler_pid, 1)] * (3220 - n))
    for photo_id, primary in PHOTO_PRIMARY.items():
        cur.execute(
            "INSERT INTO unified_photo_catalog (photo_id,"
            " normalized_filename, original_filename,"
            " local_image_path, sha256_hash, primary_person_id,"
            " title_or_caption, category) VALUES "
            "(?,?,?,?,?,?,?,?)",
            (photo_id, f"norm_{photo_id}.jpg",
             f"orig_{photo_id}.jpg", f"/img/{photo_id}.jpg",
             f"hash{photo_id}", primary, f"caption {photo_id}",
             "people"))
        cur.execute(
            "INSERT INTO photo_catalog (photo_id,"
            " title_or_caption) VALUES (?,?)",
            (photo_id, f"caption {photo_id}"))
    con.commit()
    con.close()
    return filler_pid


def rearm():
    spec = copy.deepcopy(SHIPPED)
    for s in spec["splits"]:
        s["facts_expected"] = [FACT_MAP[f]
                               for f in s["facts_expected"]]
        s["facts_keep"] = [FACT_MAP[f] for f in s["facts_keep"]]
        s["facts_move"] = [FACT_MAP[f] for f in s["facts_move"]]
        for r in s["relationship_rows_expected"]:
            r["id"] = REL_MAP[r["id"]]
        for r in s["photo_rows_expected"]:
            r["row_id"] = PHOTO_ROW_MAP[r["row_id"]]
    for d in spec["detach_facts"]:
        d["fact_id"] = FACT_MAP[d["fact_id"]]
    for d in spec["detach_relationships"]:
        d["row_id"] = REL_MAP[d["row_id"]]
    for rp in spec["repoint_relationships"]:
        rp["row_id"] = REL_MAP[rp["row_id"]]
    for dp in spec["detach_photos"]:
        dp["person_photo_row_id"] = \
            PHOTO_ROW_MAP[dp["person_photo_row_id"]]
    for cs in spec["citation_supersede"]:
        cs["citation_id"] = CIT_MAP[cs["citation_id"]]
        cs["fact_id"] = FACT_MAP[cs["fact_id"]]
    return spec


def main():
    tmp = Path(tempfile.mkdtemp(prefix="bulk1-harness-"))
    pkg = tmp / "fixes" / "bulk-batch1"
    pkg.mkdir(parents=True)
    for f in HERE.iterdir():
        if f.is_file() and f.name != Path(__file__).name:
            shutil.copy2(f, pkg / f.name)
    (tmp / "preservation_output").mkdir()
    db = tmp / "preservation_output" / "genealogy_preservation.db"
    build_mock(db)
    spec = rearm()
    (pkg / "bulk_batch1_package.json").write_text(
        json.dumps(spec, indent=1))

    def run():
        return subprocess.run(
            [sys.executable,
             str(pkg / "apply_bulk_batch1_package.py")],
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

    def fact_ids(pid):
        return sorted(x[0] for x in cur.execute(
            "SELECT fact_id FROM facts WHERE person_id=?",
            (pid,)))

    ec = SHIPPED["expected_counts"]
    for t in ("persons", "facts", "citations", "relationships",
              "sources", "person_photos"):
        check(q(f"SELECT COUNT(*) FROM {t}") == ec[f"{t}_after"],
              f"{t} = {ec[f'{t}_after']}")

    new_ids = {}
    for s in spec["splits"]:
        pid = s["from_person_id"]
        check(fact_ids(pid) == sorted(s["facts_keep"]),
              f"{pid} keeps exactly its keep set")
        hit = cur.execute(
            "SELECT person_id, birth_info, death_info,"
            " evidence_level, notes FROM persons WHERE name=?",
            (s["new_person"]["name"],)).fetchone()
        check(bool(hit), f"new profile {s['new_person']['name']!r}"
              " exists")
        if hit:
            new_ids[s["key"]] = hit[0]
            check(fact_ids(hit[0]) == sorted(s["facts_move"]),
                  f"new profile {s['key']} holds exactly the "
                  "moved facts")
            check(hit[1] == s["new_person"]["birth_info"]
                  and hit[2] == s["new_person"]["death_info"],
                  f"new profile {s['key']} vitals match the spec")
            check(hit[3] == 1,
                  f"new profile {s['key']} evidence_level 1")
            check(hit[4].startswith(
                "[Created by split package 2026-11-29 from "
                f"profile {pid}.]"),
                f"new profile {s['key']} notes carry the "
                "created-by prefix")
        notes = q("SELECT notes FROM persons WHERE person_id=?",
                  (pid,))
        check(SHIPPED["marker"] in (notes or ""),
              f"{pid} notes carry the package marker")

    check(q("SELECT COUNT(*) FROM relationships WHERE "
            "person_a_id=135 OR person_b_id=135") == 1,
          "135 has exactly one relationship row left")
    check(q("SELECT COUNT(*) FROM relationships WHERE "
            "person_a_id=135 AND person_b_id=136 AND "
            "relationship_type='spouse'") == 1,
          "135 keeps the Harriett Morgan spouse row")
    check(q("SELECT COUNT(*) FROM relationships WHERE "
            "person_a_id=11873 OR person_b_id=11873") == 0,
          "Burt Schroeder 11873 fully detached")
    check(q("SELECT COUNT(*) FROM relationships WHERE "
            "person_a_id=2470 OR person_b_id=2470") == 2,
          "2470 keeps both child_of rows")
    check(q("SELECT COUNT(*) FROM relationships WHERE "
            "person_a_id=4906 OR person_b_id=4906") == 0,
          "4906 has no relationship rows left")
    check(q("SELECT COUNT(*) FROM relationships WHERE "
            "person_a_id=7356 OR person_b_id=7356") == 3,
          "7356 keeps all three spouse rows (Hester + Harold "
          "pair, flagged not removed)")
    row = cur.execute(
        "SELECT name, birth_info, death_info, first_name,"
        " middle_name FROM persons WHERE person_id=7356"
        ).fetchone()
    check(tuple(row) == ("Frederick Seeney", "unknown",
                         "unknown", "Frederick", ""),
          f"7356 person row rebuilt for Frederick H.: {row}")
    check(q("SELECT COUNT(*) FROM relationships WHERE "
            "person_a_id=14 OR person_b_id=14") == 0,
          "14 has no relationship rows left")
    cott = new_ids.get("cott1831")
    check(q("SELECT COUNT(*) FROM relationships WHERE "
            "person_a_id=? AND person_b_id=12 AND "
            "relationship_type='child_of'", (cott,)) == 1,
          "new Cott profile holds the child_of row to 12")
    check(q("SELECT COUNT(*) FROM relationships WHERE "
            "person_a_id=12 AND person_b_id=? AND "
            "relationship_type='parent_of'", (cott,)) == 1,
          "new Cott profile holds the parent_of reciprocal")

    check(q("SELECT COUNT(*) FROM person_photos WHERE "
            "photo_id=3171") == 0,
          "photo 3171 detached from all profiles")
    check(q("SELECT primary_person_id FROM "
            "unified_photo_catalog WHERE photo_id=3171")
          is None,
          "photo 3171 catalog primary cleared")
    check(q("SELECT COUNT(*) FROM person_photos WHERE "
            "person_id=2470") == 2,
          "2470 keeps photos 2651/2652")
    check(q("SELECT COUNT(*) FROM person_photos WHERE "
            "person_id=135") == 2, "135 keeps both photos")

    for cs in spec["citation_supersede"]:
        text = q("SELECT evidence_text FROM citations WHERE "
                 "citation_id=?", (cs["citation_id"],))
        check("Marked SUPERSEDED by bulk-batch1 package"
              in (text or ""),
              f"citation on fact {cs['fact_id']} marked "
              "SUPERSEDED")
    boiler = [cid for (lfid, cid) in
              ((20, CIT_MAP[16276]), (21, CIT_MAP[16277]))]
    for cid in boiler:
        text = q("SELECT evidence_text FROM citations WHERE "
                 "citation_id=?", (cid,))
        check("SUPERSEDED" not in (text or ""),
              "boilerplate citations on 14's facts untouched")

    reg = json.loads(
        (pkg / "unassigned_evidence_register.json").read_text())
    check(sorted(e["fact"]["fact_id"]
                 for e in reg["detached_facts"])
          == sorted(d["fact_id"] for d in spec["detach_facts"]),
          "register holds exactly the 6 detached facts")
    check(sorted(e["relationship"]["id"]
                 for e in reg["detached_relationships"])
          == sorted(d["row_id"]
                    for d in spec["detach_relationships"]),
          "register holds exactly the 4 detached relationships")
    check(len(reg["detached_photos"]) == 1
          and reg["detached_photos"][0]["person_photo_row"]["id"]
          == spec["detach_photos"][0]["person_photo_row_id"]
          and reg["detached_photos"][0]
          ["catalog_primary_cleared"] is True,
          "register holds the photo 3171 detach with catalog "
          "rows and the cleared primary")
    check(q("SELECT COUNT(*) FROM facts WHERE fact_id IN (%s)"
            % ",".join("?" * len(spec["detach_facts"])),
            [d["fact_id"] for d in spec["detach_facts"]]) == 0,
          "detached facts deleted from the DB")
    con.close()

    r2 = run()
    check("ALREADY APPLIED" in r2.stdout,
          "second run is a no-op")
    print(f"\n{CHECKS[1]}/{CHECKS[0]} checks passed")
    return 0 if CHECKS[0] == CHECKS[1] else 1


if __name__ == "__main__":
    sys.exit(main())
