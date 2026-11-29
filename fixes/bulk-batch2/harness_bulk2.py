#!/usr/bin/env python3
"""Standalone harness for the Bulk Phase 2 Batch 2 split package.

Builds a mock DB at the live pre-state counts with the five
split profiles seeded at their live person ids and their live
fact/citation/photo structure (ids auto-assigned by the mock).
The armed fact and citation ids in the shipped package JSON
are the LIVE ids, so the harness RE-ARMS a copy of the spec
from the mock it built (every gated fact id and citation id
is read back from the mock, never inherited from the shipped
JSON and never hard-coded), runs the apply script against the
re-armed copy, and asserts the end state. Relationship rows
and person_photos rows are armed by endpoints/photo in the
spec itself, so there is nothing to re-arm for them; the mock
seeds the stored rows in deliberately non-uniform shapes
(a single forward 'spouse' row for 337<->183, a reciprocal
pair for 337<->186 and 75<->11873, a stored 'child_of' row
rendering 'parent_of' on 409) to prove the apply resolves
each pair as stored. The shipped JSON on disk is never
modified. NOT a pytest file.
Run: .venv/bin/python fixes/bulk-batch2/harness_bulk2.py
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
SHIPPED = json.loads((HERE / "bulk_batch2_package.json").read_text())
CHECKS = [0, 0]
FACT_MAP = {}   # live fact_id -> mock fact_id
CIT_MAP = {}    # live citation_id -> mock citation_id

# (live_fact_id, fact_type, date_string, value_string,
#  [(live_citation_id, source_id, evidence_text), ...])
SEED_FACTS = {
    337: [
        (538, "Name", None, "Hannah Durham",
         [(538, 53, "durhm-j1 family list text")]),
        (539, "Birth", "unknown", None,
         [(539, 53, "durhm-j1 family list text"),
          (17085, 1270, "boilerplate")]),
        (540, "Death", "6 Sep 1941", None,
         [(540, 53, "durhm-j1 family list text"),
          (17086, 1270, "boilerplate")]),
        (11568, "Name", None, "daughter Hannah",
         [(11161, 659, "joel petition: Jeremiah's daughter "
                       "Hannah married Perry Cork")]),
        (12518, "Death", "1840", "d. 1840",
         [(16225, 659, "joel petition text")]),
        (12953, "Document Mention", None,
         "Documented in primary record: Concilor",
         [(11755, 29, "concl-e1: Elijah married John Durham's "
                      "daughter Hannah before 1788")]),
        (13002, "Document Mention", None,
         "Documented in primary record: Jeremiah Concilor",
         [(11804, 31, "concl-j1: Jeremiah son of Elijah and "
                      "Hannah Durham")]),
        (13011, "Document Mention", None,
         "Documented in primary record: Concilor",
         [(11813, 32, "concl-w1: He married Hannah Durham, "
                      "daughter of John Durham")]),
        (13299, "Document Mention", None,
         "Documented in primary record: Benjamin Durham",
         [(12101, 46, "durhm-b1: Benjamin and Elizabeth Hansor "
                      "had children Hannah")]),
        (13350, "Document Mention", None,
         "Documented in primary record: Daniel Durham",
         [(12152, 708, "daniel durham will: children Hannah")]),
        (13591, "Document Mention", None,
         "Documented in primary record: Elizabeth Hansor",
         [(12393, 64, "hansr-e1: Benjamin and Elizabeth had "
                      "children Hannah")]),
        (13700, "Document Mention", None,
         "Documented in primary record: Hewes",
         [(12502, 642, "hewes-e1 family list text")]),
        (15063, "Document Mention", None,
         "Documented in primary record: Sisco",
         [(13865, 110, "sisco: Jeremiah was the son of Elijah "
                       "Concilor and Hannah Durham")]),
        (16571, "Burial", "6 Sep 1941",
         "Interred in Delmarva cemetery (Find a Grave "
         "#297355147)", [(17087, 1357, "gravestone survey")]),
        (16572, "Census", "1880",
         "Enumerated in 1880 US Federal Census",
         [(17088, 856, "boilerplate"),
          (17089, 861, "boilerplate")]),
        (16573, "Marriage", None,
         "Marriage record documented for Hannah Durham",
         [(17090, 1270, "boilerplate")]),
    ],
    409: [
        (658, "Name", None, "Robert B. Jackson",
         [(658, 67, "jacksnja family text")]),
        (659, "Birth", "Nov 1883", None,
         [(659, 67, "jacksnja family text"),
          (17265, 1270, "boilerplate")]),
        (660, "Death", "23 Aug 1886 (aged 2)", None,
         [(660, 67, "jacksnja family text"),
          (17266, 1270, "boilerplate")]),
        (11742, "Death", "8 January, 1939", "died 8 January, 1939",
         [(15452, 982, "memorial boilerplate")]),
        (11743, "Death", "8 January, 1939", "died 8 January, 1939",
         [(15453, 982, "memorial boilerplate")]),
        (15664, "Racial Classification", "1850",
         "Enumerated as 'M' (Mulatto), age 7",
         [(14466, 15, "1850 census text")]),
        (15764, "Racial Classification", "1860",
         "Enumerated as 'M' (Mulatto), age 17",
         [(14566, 687, "1860 census text")]),
        (15872, "Racial Classification", "1870",
         "Enumerated as 'M' (Mulatto), age 27",
         [(14674, 688, "1870 census text")]),
        (16662, "Burial", "23 Aug 1886 (aged 2)",
         "Interred in Delmarva cemetery (Find a Grave "
         "#197860963)", [(17267, 982, "gravestone survey")]),
        (16663, "Marriage", None,
         "Marriage record documented for Robert B. Jackson",
         [(17268, 1270, "boilerplate")]),
    ],
    6307: [
        (5217, "Name", None, "Patience Wright.",
         [(5211, 360, None)]),
        (5218, "Birth", "unknown", None,
         [(5212, 360, None),
          (26765, 1271, "boilerplate: born 1793")]),
        (5219, "Death", "30 Sep 1897", None,
         [(5213, 360, None),
          (26766, 1270, "boilerplate: deceased 4 Dec 1858")]),
        (5560, "Name", None, "Patience Wright",
         [(5554, 417, None)]),
        (5561, "Birth", "1793", None, [(5555, 417, None)]),
        (5562, "Death", "4 Dec 1858 (aged 64–65)", None,
         [(5556, 417, None)]),
        (22396, "Burial", "4 Dec 1858 (aged 64–65)",
         "Interred in Delmarva cemetery (Find a Grave "
         "#81925798)", [(26767, 2039, "gravestone survey")]),
        (22397, "Census", "1800",
         "Enumerated in 1800 US Federal Census",
         [(26768, 1276, "boilerplate"),
          (26769, 853, "boilerplate")]),
        (22398, "Marriage", None,
         "Marriage record documented for Patience Wright",
         [(26770, 1270, "boilerplate")]),
    ],
    75: [
        (142, "Name", None, "Sarah Carter",
         [(142, 12, "carty-w2 text")]),
        (143, "Birth", "1807", None,
         [(143, 12, "carty-w2 text"),
          (16467, 1271, "boilerplate")]),
        (144, "Death", "22 Mar 1841 (aged 33–34)", None,
         [(144, 12, "carty-w2 text"),
          (16468, 1271, "boilerplate")]),
        (3200, "Name", None, "Sarah Catherine Ridgeway Carter",
         [(3194, 219, None)]),
        (3201, "Birth", "1807", None, [(3195, 219, None)]),
        (3202, "Death", "9 Feb 1867 (aged 59–60)", None,
         [(3196, 219, None)]),
        (11687, "Marriage", "30 October 1967",
         "married Burt Schroeder   Hopewell died on "
         "30 October 1967",
         [(15397, 929, "memorial assertion"),
          (16472, 1270, "boilerplate")]),
        (12014, "Marriage", "30 October 1967",
         "married Burt Schroeder   Hopewell died on "
         "30 October 1967",
         [(15724, 929, "memorial assertion")]),
        (12604, "Document Mention", None,
         "Documented in primary record: William W. Carty",
         [(11406, 12, "carty page text")]),
        (16274, "Burial", "22 Mar 1841 (aged 33–34)",
         "Interred in Delmarva cemetery (Find a Grave "
         "#17853026)", [(16469, 929, "gravestone survey")]),
        (16275, "Census", "1810",
         "Enumerated in 1810 US Federal Census",
         [(16470, 1277, "boilerplate"),
          (16471, 1280, "boilerplate")]),
    ],
    5091: [
        (4405, "Name", None, "Robert John)",
         [(4399, 302, None)]),
        (4406, "Birth", "19 Apr 1848", None,
         [(4400, 302, None), (24696, 1271, "boilerplate")]),
        (4407, "Death", "2 Jun 1914 (aged 66)", None,
         [(4401, 302, None), (24697, 1270, "boilerplate")]),
        (4431, "Name", None, "Robert John). He",
         [(4425, 302, None)]),
        (4432, "Birth", "1862", None, [(4426, 302, None)]),
        (4433, "Death", "1916 (aged 53–54)", None,
         [(4427, 302, None)]),
        (21154, "Burial", "2 Jun 1914 (aged 66)",
         "Interred in Delmarva cemetery (Find a Grave "
         "#168673117)", [(24698, 1869, "gravestone survey")]),
        (21155, "Census", "1850",
         "Enumerated in 1850 US Federal Census",
         [(24699, 853, "boilerplate"),
          (24700, 858, "boilerplate")]),
        (21156, "Marriage", None,
         "Marriage record documented for Robert John",
         [(24701, 1270, "boilerplate")]),
    ],
}

# Stored relationship rows seeded in the mock, in deliberately
# non-uniform shapes: (a, b, type, evidence).
SEED_RELS = [
    (337, 183, "spouse", "Hannah Durham married to Elijah "
                         "Concilor"),
    (337, 186, "spouse", "daughter Hannah married Perry Cork."),
    (186, 337, "spouse", "daughter Hannah married Perry Cork."),
    (409, 7978, "spouse", "GEDCOM Family @F70@ marriage"),
    (8791, 409, "child_of", "GEDCOM Family tree linkage"),
    (75, 76, "spouse", "Sarah Carter who married Thomas HALL"),
    (75, 11873, "spouse", "Documented Marriage"),
    (11873, 75, "spouse", "Documented Marriage"),
]

# (photo_id, is_primary) per person, aligned with each split's
# shipped photo_rows_expected.
SEED_PHOTOS = {
    337: [],
    409: [(3248, 1)],
    6307: [(1434, 1), (3275, 0), (3276, 0), (3277, 0)],
    75: [(376, 0), (3051, 0)],
    5091: [(82, 0), (907, 1)],
}
PHOTO_PRIMARY = {3248: 409, 1434: 6307, 3275: 6307, 3276: 6307,
                 3277: 6307, 376: 75, 3051: 75, 82: 5091,
                 907: 5091}

PERSON_ROWS = {
    337: ("Hannah Durham", "durhm-j1.htm", "unknown",
          "6 Sep 1941", "notes on 337", "lynncjackson",
          "Hannah", "", "", "Durham", 3),
    409: ("Robert B. Jackson", "jacksnja.htm", "Nov 1883",
          "23 Aug 1886 (aged 2)", "notes on 409",
          "lynncjackson", "Robert", "B.", "", "Jackson", 3),
    6307: ("Patience Wright", "JohnsonWilliam&Patience.htm",
           "1793", "4 Dec 1858 (aged 64–65)", "notes on 6307",
           "mitsawokett_delaware", "Patience", "", "",
           "Wright", 3),
    75: ("Sarah Carter", "carty-w2.htm", "1807",
         "22 Mar 1841 (aged 33–34)", "notes on 75",
         "lynncjackson", "Sarah", "", "", "Carter", 3),
    5091: ("Robert John", "DurhamLeshiaKelly.htm",
           "19 Apr 1848", "2 Jun 1914 (aged 66)",
           "notes on 5091", "mitsawokett_delaware", "Robert",
           "", "", "John)", 3),
}
TOUCHING = {183: "Elijah Concilor", 186: "Perry Cork",
            7978: "Lydia Ann Wright Jackson",
            8791: "Mary E Jackson", 76: "Hall Thomas",
            11873: "Burt Schroeder"}

EC = SHIPPED["expected_counts"]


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
    while len(fillers) < EC["persons_before"] - len(seeded):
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
         for i in range(1, EC["sources_before"] + 1)])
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
        [(filler_pid, "Name")] * (EC["facts_before"] - n))
    filler_fact = cur.execute(
        "SELECT fact_id FROM facts WHERE person_id=? LIMIT 1",
        (filler_pid,)).fetchone()[0]
    n = cur.execute("SELECT COUNT(*) FROM citations").fetchone()[0]
    cur.executemany(
        "INSERT INTO citations (fact_id, source_id,"
        " evidence_text) VALUES (?,?,?)",
        [(filler_fact, 1, "filler")] * (EC["citations_before"] - n))
    for a, b, rtype, ev in SEED_RELS:
        cur.execute(
            "INSERT INTO relationships (person_a_id,"
            " person_b_id, relationship_type, evidence_text)"
            " VALUES (?,?,?,?)", (a, b, rtype, ev))
    n = cur.execute(
        "SELECT COUNT(*) FROM relationships").fetchone()[0]
    cur.executemany(
        "INSERT INTO relationships (person_a_id, person_b_id,"
        " relationship_type) VALUES (?,?,?)",
        [(filler_pid, fillers[1][0], "spouse")]
        * (EC["relationships_before"] - n))
    for pid, rows in SEED_PHOTOS.items():
        for photo_id, is_primary in rows:
            cur.execute(
                "INSERT INTO person_photos (person_id, photo_id,"
                " is_primary) VALUES (?,?,?)",
                (pid, photo_id, is_primary))
    n = cur.execute(
        "SELECT COUNT(*) FROM person_photos").fetchone()[0]
    cur.executemany(
        "INSERT INTO person_photos (person_id, photo_id) "
        "VALUES (?,?)",
        [(filler_pid, 1)] * (EC["person_photos_before"] - n))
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
    for d in spec["detach_facts"]:
        d["fact_id"] = FACT_MAP[d["fact_id"]]
    for cs in spec["citation_supersede"]:
        cs["citation_id"] = CIT_MAP[cs["citation_id"]]
        cs["fact_id"] = FACT_MAP[cs["fact_id"]]
    return spec


def main():
    tmp = Path(tempfile.mkdtemp(prefix="bulk2-harness-"))
    pkg = tmp / "fixes" / "bulk-batch2"
    pkg.mkdir(parents=True)
    for f in HERE.iterdir():
        if f.is_file() and f.name != Path(__file__).name:
            shutil.copy2(f, pkg / f.name)
    (tmp / "preservation_output").mkdir()
    db = tmp / "preservation_output" / "genealogy_preservation.db"
    build_mock(db)
    spec = rearm()
    (pkg / "bulk_batch2_package.json").write_text(
        json.dumps(spec, indent=1))

    def run():
        return subprocess.run(
            [sys.executable,
             str(pkg / "apply_bulk_batch2_package.py")],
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

    def photo_ids(pid):
        return sorted(x[0] for x in cur.execute(
            "SELECT photo_id FROM person_photos WHERE "
            "person_id=?", (pid,)))

    def rel_pairs(pid):
        out = set()
        for a, b, t in cur.execute(
                "SELECT person_a_id, person_b_id,"
                " relationship_type FROM relationships WHERE "
                "person_a_id=? OR person_b_id=?", (pid, pid)):
            other = b if a == pid else a
            if t == "spouse":
                out.add((other, "spouse_of"))
            elif t == "child_of":
                out.add((other, "child_of" if a == pid
                         else "parent_of"))
            elif t == "parent_of":
                out.add((other, "parent_of" if a == pid
                         else "child_of"))
            else:
                out.add((other, t))
        return sorted(out)

    for t in ("persons", "facts", "citations", "sources",
              "person_photos"):
        check(q(f"SELECT COUNT(*) FROM {t}") == EC[f"{t}_after"],
              f"{t} = {EC[f'{t}_after']}")
    check(q("SELECT COUNT(*) FROM relationships")
          == EC["relationships_before"] - 2,
          "relationships = before minus the 2 detached Perry "
          "Cork stored rows")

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

    hannah = new_ids.get("hannah1788")
    check(rel_pairs(337) == [],
          "337 has no relationship links left")
    check(rel_pairs(hannah) == [(183, "spouse_of")],
          "new Hannah holds the Elijah Concilor spouse link")
    check(q("SELECT COUNT(*) FROM relationships WHERE "
            "(person_a_id=? AND person_b_id=183) OR "
            "(person_a_id=183 AND person_b_id=?)", (hannah, hannah))
          == 1, "exactly one stored row between new Hannah "
          "and 183 (the re-pointed single row)")
    check(q("SELECT COUNT(*) FROM relationships WHERE "
            "person_a_id=186 OR person_b_id=186") == 0,
          "Perry Cork 186 fully detached")

    row = cur.execute(
        "SELECT name, birth_info, death_info FROM persons "
        "WHERE person_id=409").fetchone()
    check(tuple(row) == ("Robert B. Jackson", "15 Feb 1842",
                         "29 Dec 1915"),
          f"409 person row rebuilt for the adult: {row}")
    check(rel_pairs(409) == [(7978, "spouse_of"),
                             (8791, "parent_of")],
          "409 keeps spouse and child links")
    check(FACT_MAP[11742] in fact_ids(409)
          and FACT_MAP[11743] in fact_ids(409),
          "409 still carries the 1939 death facts (Batch 3 "
          "scope, untouched)")

    check(photo_ids(6307) == [1434],
          "6307 keeps only photo 1434")
    for ph in (3275, 3276, 3277):
        check(q("SELECT COUNT(*) FROM person_photos WHERE "
                "photo_id=?", (ph,)) == 0,
              f"photo {ph} detached from all profiles")
        check(q("SELECT primary_person_id FROM "
                "unified_photo_catalog WHERE photo_id=?", (ph,))
              is None, f"photo {ph} catalog primary cleared")
    check(photo_ids(new_ids.get("patience1897")) == [],
          "new Patience profile has no photos")

    check(photo_ids(75) == [3051], "75 keeps only photo 3051")
    check(photo_ids(new_ids.get("carter1867")) == [376],
          "new Carter profile holds photo 376")
    check(rel_pairs(75) == [(76, "spouse_of"),
                            (11873, "spouse_of")],
          "75 keeps both spouse links (Hall Thomas unassigned; "
          "Schroeder is Batch 3 scope)")
    check(FACT_MAP[11687] in fact_ids(75)
          and FACT_MAP[12014] in fact_ids(75),
          "75 still carries the Schroeder marriage facts "
          "(Batch 3 scope, untouched)")

    check(photo_ids(5091) == [907], "5091 keeps only photo 907")
    check(q("SELECT COUNT(*) FROM person_photos WHERE "
            "photo_id=82") == 0, "photo 82 detached")
    check(q("SELECT primary_person_id FROM "
            "unified_photo_catalog WHERE photo_id=82") is None,
          "photo 82 catalog primary cleared")

    for cs in spec["citation_supersede"]:
        text = q("SELECT evidence_text FROM citations WHERE "
                 "citation_id=?", (cs["citation_id"],))
        check("Marked SUPERSEDED by bulk-batch2 package"
              in (text or ""),
              f"citation on fact {cs['fact_id']} marked "
              "SUPERSEDED")
    for live_cid, label in ((17086, "vital citation on 337's "
                             "death fact"), (5213, "Harmon page "
                             "citation on 5219")):
        text = q("SELECT evidence_text FROM citations WHERE "
                 "citation_id=?", (CIT_MAP[live_cid],))
        check("SUPERSEDED" not in (text or ""),
              f"{label} untouched")

    reg = json.loads(
        (pkg / "unassigned_evidence_register.json").read_text())
    check(sorted(e["fact"]["fact_id"]
                 for e in reg["detached_facts"])
          == sorted(d["fact_id"] for d in spec["detach_facts"]),
          "register holds exactly the 5 detached facts")
    check(len(reg["detached_relationships"]) == 2
          and all(e["relationship"]["person_a_id"] in (337, 186)
                  and e["relationship"]["person_b_id"]
                  in (337, 186)
                  for e in reg["detached_relationships"]),
          "register holds both stored Perry Cork rows")
    check(sorted(e["person_photo_row"]["photo_id"]
                 for e in reg["detached_photos"])
          == [82, 3275, 3276, 3277],
          "register holds exactly the 4 detached photos")
    check(all(e["catalog_primary_cleared"]
              for e in reg["detached_photos"]),
          "all 4 detached photos had their catalog primaries "
          "cleared")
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
