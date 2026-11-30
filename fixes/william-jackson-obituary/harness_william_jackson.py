#!/usr/bin/env python3
"""William E. Jackson obituary package harness.

Builds mock DBs at the live counts (persons 3831, facts 25948,
citations 35553, relationships 3945, sources 2712, person_photos
3215) with the real schema constraints in force (persons.name
UNIQUE, facts.fact_type NOT NULL, fact_quality_flags.fact_id
PRIMARY KEY, person_photos.is_primary NOT NULL), seeds profile
12019 and every row the package touches from the shipped spec,
runs the shipped apply against each mock in a temp package dir,
and checks the post-state.

The Agnes-source branch is exercised BOTH ways:
  - Mock A seeds no Agnes obituary source, so the apply must take
    the "created" branch (sources 2712 -> 2714).
  - Mock B seeds source 2714, "Obituary of Agnes G. Jackson
    (Mitsawokett obituary collection)", so the apply must take the
    "existing" branch (sources 2712 -> 2713) and point the Name
    fact citation at 2714.
Citations rise to 35559 and facts to 25950 on both branches.

Re-arm rule (3591 lesson): the shipped spec's relationship gates
carry the LIVE row ids (32198, 32199). The mocks seed the two
child_of rows at mock ids (900101, 900102), and this harness
RE-ARMS the temp package copy's relationship_gates from the mock
it built before running the apply. The shipped
william_jackson_package.json is never written to; the harness
asserts its sha256 is unchanged at the end. New source/fact/
citation ids are allocated by the apply at runtime (max+1), so
the harness reads them back by content, never by assumed id.

Also runs a stop-on-surprise check: a mock whose 12019 notes tail
is tampered must make the apply abort with the DB unchanged.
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
SPEC_PATH = os.path.join(HERE, "william_jackson_package.json")
APPLY_NAME = "apply_william_jackson_package.py"
SPEC_NAME = "william_jackson_package.json"

PID = 12019
MOCK_REL_IDS = [900101, 900102]
MOCK_2711_DATASET = "mitsawokett_obituaries"
AGNES_SEED_ID = 2714
AGNES_SEED_TITLE = ("Obituary of Agnes G. Jackson "
                    "(Mitsawokett obituary collection)")

# Existing facts on 12019, from the PC audit 2026-11-30:
# fact_id -> (fact_type, date_string, place_string, value_string)
FACT_SHAPES = {
    10129: ("Name", None, None, "William E Jackson"),
    10130: ("Birth", "Oct 1930", "Millsboro, Sussex County, Delaware",
            None),
    10131: ("Death",
            "15 July 2003 Millsboro, Sussex County, Delaware, "
            "United States of America", None, None),
    28332: ("Burial", "19 Jul 2003",
            "Harmony Cemetery, Millsboro, Delaware",
            "Buried 19 Jul 2003, Harmony Cemetery, Millsboro "
            "(Mitsawokett family-history pages)."),
    28333: ("Marriage", None, None,
            "Married Allece Dorene Clark, daughter of Walter Linford "
            "Clark and Arzelia Ellen Morris (Mitsawokett "
            "family-history pages). No marriage date on file; no "
            "profile for Allece yet, so no spouse link."),
    28334: ("Nickname", None, None, "Billy"),
}
# Existing citations on those facts: fact_id -> [(citation_id, source_id)]
EXISTING_CITS = {
    10129: [(10123, 622), (37817, 2711)],
    10130: [(10124, 622), (37723, 71), (37724, 1270), (37813, 2710),
            (37814, 2712), (37815, 2713)],
    10131: [(10125, 622), (37816, 2710)],
    28332: [(37818, 2712)],
    28333: [(37819, 2712)],
    28334: [(37820, 2712)],
}
# Real sources seeded around the gate source 2711.
SEED_SOURCES = {
    2710: ("SSDI-derived listings (William E Jackson)", None),
    2711: ("Watson Funeral Home obituary of Betty Bernice "
           "(Jackson) Hall", MOCK_2711_DATASET),
    2712: ("Mitsawokett family-history pages", None),
    2713: ("Split research register (2026-11-22)", None),
}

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


def build_mock(db_path, spec, agnes_seed=False, tamper_notes=False):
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
        "INSERT INTO persons (person_id, name, source_page, birth_info,"
        " death_info, notes, dataset_source, first_name, middle_name,"
        " evidence_level, suffix) VALUES (?, ?, "
        "'Davis Family Tree.ged', ?, ?, ?, 'davis_family_gedcom', ?, "
        "?, ?, ?)",
        (PID, armed["name"], armed["birth_info"], armed["death_info"],
         notes, armed["first_name"], armed["middle_name"],
         armed["evidence_level"], armed["suffix"]))
    for pid, name in ((10725, "Samuel Jackson"),
                      (9964, "Agnes Beatrice Wright")):
        cur.execute("INSERT INTO persons (person_id, name) "
                    "VALUES (?, ?)", (pid, name))
    pad_persons = before["persons"] - 3
    cur.executemany(
        "INSERT INTO persons (person_id, name) VALUES (?, ?)",
        [(900000 + i, "Pad Person %d" % i) for i in range(pad_persons)])

    for fid, (ftype, date_s, place_s, value_s) in FACT_SHAPES.items():
        cur.execute(
            "INSERT INTO facts (fact_id, person_id, fact_type, "
            "date_string, place_string, value_string) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (fid, PID, ftype, date_s, place_s, value_s))
    pad_facts = before["facts"] - len(FACT_SHAPES)
    cur.executemany(
        "INSERT INTO facts (fact_id, person_id, fact_type) "
        "VALUES (?, 900000, 'Name')",
        [(800000 + i,) for i in range(pad_facts)])

    seeded_cits = 0
    for fid, cits in EXISTING_CITS.items():
        for cid, sid in cits:
            cur.execute(
                "INSERT INTO citations (citation_id, fact_id, "
                "source_id, evidence_text) VALUES (?, ?, ?, "
                "'audit text')", (cid, fid, sid))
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
            "(?, ?, ?, ?, 'armed evidence', 'confirmed')",
            (mock_id, gate["person_a_id"], gate["person_b_id"],
             gate["relationship_type"]))
    pad_rels = before["relationships"] - len(MOCK_REL_IDS)
    cur.executemany(
        "INSERT INTO relationships (id, person_a_id, person_b_id, "
        "relationship_type) VALUES (?, 900000, 900001, 'spouse')",
        [(700000 + i,) for i in range(pad_rels)])

    seeds = dict(SEED_SOURCES)
    if agnes_seed:
        seeds[AGNES_SEED_ID] = (AGNES_SEED_TITLE, MOCK_2711_DATASET)
    for sid, (title, dataset) in seeds.items():
        cur.execute(
            "INSERT INTO sources (source_id, title, dataset) "
            "VALUES (?, ?, ?)", (sid, title, dataset))
    pad_sources = before["sources"] - len(seeds)
    cur.executemany(
        "INSERT INTO sources (source_id, title) VALUES (?, 'pad')",
        [(600000 + i,) for i in range(pad_sources)])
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
        "FROM relationships WHERE person_a_id = ? "
        "AND relationship_type = 'child_of'", (PID,))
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


def inspect_post(db_path, spec):
    """Read back the created rows by content. Returns a dict."""
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    out = {}
    cur.execute("SELECT source_id, dataset FROM sources WHERE title = ?",
                (spec["new_sources"][0]["title"],))
    row = cur.fetchone()
    out["william_source"] = row
    william_sid = row[0] if row else None
    new_facts = {}
    for entry in spec["new_facts"]:
        cur.execute(
            "SELECT fact_id FROM facts WHERE person_id = ? "
            "AND fact_type = ? AND value_string = ?",
            (PID, entry["fact_type"], entry["value_string"]))
        frow = cur.fetchone()
        fid = frow[0] if frow else None
        cit = None
        if fid is not None:
            cur.execute(
                "SELECT source_id, evidence_text FROM citations "
                "WHERE fact_id = ? AND evidence_text = ?",
                (fid, entry["citation"]["evidence_text"]))
            cit = cur.fetchone()
        new_facts[entry["key"]] = (fid, cit)
    out["new_facts"] = new_facts
    attaches = {}
    for entry in spec["citation_attaches"]:
        cur.execute(
            "SELECT source_id FROM citations WHERE fact_id = ? "
            "AND evidence_text = ?",
            (entry["fact_id"], entry["evidence_text"]))
        arow = cur.fetchone()
        attaches[entry["fact_id"]] = arow[0] if arow else None
    out["attaches"] = attaches
    cur.execute("SELECT notes FROM persons WHERE person_id = ?", (PID,))
    out["notes"] = cur.fetchone()[0]
    cur.execute("SELECT fact_id FROM facts WHERE person_id = ?", (PID,))
    out["fact_set"] = sorted(r[0] for r in cur.fetchall())
    cit_counts = {}
    for fid in FACT_SHAPES:
        cur.execute("SELECT COUNT(*) FROM citations WHERE fact_id = ?",
                    (fid,))
        cit_counts[fid] = cur.fetchone()[0]
    out["cit_counts"] = cit_counts
    out["william_sid"] = william_sid
    conn.close()
    return out


def branch_checks(tag, db_path, spec, result, expected_counts,
                  expected_branch, expected_agnes_sid):
    check("%s apply rc 0" % tag, result.returncode == 0,
          "rc=%d" % result.returncode)
    check("%s apply DONE" % tag, "DONE" in result.stdout)
    check("%s branch printed" % tag,
          ("Agnes branch: %s" % expected_branch) in result.stdout)
    check("%s post counts" % tag,
          counts_of(db_path) == expected_counts,
          str(counts_of(db_path)))
    post = inspect_post(db_path, spec)
    check("%s william source created, dataset reused from 2711" % tag,
          post["william_source"] is not None
          and post["william_source"][1] == MOCK_2711_DATASET,
          str(post["william_source"]))
    facts_ok = True
    for key, (fid, cit) in post["new_facts"].items():
        if fid is None or cit is None \
                or cit[0] != post["william_sid"]:
            facts_ok = False
    check("%s new facts present, cited to the william source" % tag,
          facts_ok, str(post["new_facts"]))
    new_ids = sorted(fid for fid, _cit in post["new_facts"].values()
                     if fid is not None)
    check("%s post fact set = gated 6 + 2 new" % tag,
          post["fact_set"] == sorted(
              list(spec["fact_set_gates"][str(PID)]) + new_ids)
          and len(new_ids) == 2, str(post["fact_set"]))
    att = post["attaches"]
    check("%s attaches to william source (10131, 28332, 28333)" % tag,
          att.get(10131) == post["william_sid"]
          and att.get(28332) == post["william_sid"]
          and att.get(28333) == post["william_sid"], str(att))
    if expected_agnes_sid is not None:
        check("%s agnes attach source" % tag,
              att.get(10129) == expected_agnes_sid,
              "got %s, want %s" % (att.get(10129), expected_agnes_sid))
    armed_notes = spec["person_rows"][str(PID)]["notes"] \
        + spec["notes_append"]["append"]
    check("%s notes = armed + append exactly" % tag,
          post["notes"] == armed_notes)
    expected_cit_counts = {fid: len(cits)
                           for fid, cits in EXISTING_CITS.items()}
    for fid in (10129, 10131, 28332, 28333):
        expected_cit_counts[fid] += 1
    check("%s existing citations untouched, +1 on attach facts" % tag,
          post["cit_counts"] == expected_cit_counts,
          str(post["cit_counts"]))
    return post


def main():
    with open(SPEC_PATH, encoding="utf-8") as fh:
        spec = json.load(fh)
    shipped_hash = hashlib.sha256(
        open(SPEC_PATH, "rb").read()).hexdigest()

    tmp = tempfile.mkdtemp(prefix="wj-harness-")
    pkg_dir = os.path.join(tmp, "pkg")
    os.makedirs(pkg_dir)
    for name in (APPLY_NAME, SPEC_NAME,
                 "unassigned_evidence_register.json"):
        shutil.copy2(os.path.join(HERE, name), os.path.join(pkg_dir, name))

    # ---- Branch A: no Agnes source seeded -> apply creates it ----
    db_a = os.path.join(tmp, "mock_a.db")
    build_mock(db_a, spec, agnes_seed=False)
    check("A mock counts", counts_of(db_a) == spec["counts_before"],
          str(counts_of(db_a)))
    rearmed = rearm_pkg_copy(pkg_dir, db_a)
    check("A re-arm read 2 mock rel rows", rearmed == MOCK_REL_IDS,
          str(rearmed))
    rels_before_a = rel_rows_of(db_a)
    result_a = run_apply(pkg_dir, db_a)
    print(result_a.stdout[-1200:])
    post_a = branch_checks(
        "A", db_a, spec, result_a,
        spec["counts_after_agnes_source_created"], "created", None)
    # On branch A the agnes attach must point at a NEW source whose
    # title is the created Agnes title; resolve it by title.
    conn = sqlite3.connect(db_a)
    cur = conn.cursor()
    cur.execute("SELECT source_id, dataset FROM sources WHERE title = ?",
                (AGNES_SEED_TITLE,))
    agnes_a = cur.fetchone()
    conn.close()
    check("A agnes source created with the armed title, dataset reused",
          agnes_a is not None and agnes_a[1] == MOCK_2711_DATASET
          and post_a["attaches"].get(10129) == agnes_a[0],
          str(agnes_a))
    check("A child_of rows unchanged", rel_rows_of(db_a) == rels_before_a)
    reg_path = os.path.join(pkg_dir, "unassigned_evidence_register.json")
    with open(reg_path, encoding="utf-8") as fh:
        register = json.load(fh)
    check("A register records creations + branch",
          register["agnes_branch"] == "created"
          and len(register["created_sources"]) == 2
          and len(register["created_facts"]) == 2
          and len(register["created_citations"]) == 6
          and register["detached_facts"] == []
          and register["detached_citations"] == [],
          str({k: (len(v) if isinstance(v, list) else v)
               for k, v in register.items()}))
    result_a2 = run_apply(pkg_dir, db_a)
    check("A re-run ALREADY APPLIED",
          result_a2.returncode == 0
          and "ALREADY APPLIED" in result_a2.stdout)
    check("A counts stable after re-run",
          counts_of(db_a) == spec["counts_after_agnes_source_created"])

    # ---- Branch B: Agnes source seeded at 2714 -> apply reuses it ----
    db_b = os.path.join(tmp, "mock_b.db")
    build_mock(db_b, spec, agnes_seed=True)
    check("B mock counts", counts_of(db_b) == spec["counts_before"],
          str(counts_of(db_b)))
    rearm_pkg_copy(pkg_dir, db_b)
    rels_before_b = rel_rows_of(db_b)
    result_b = run_apply(pkg_dir, db_b)
    print(result_b.stdout[-1200:])
    branch_checks("B", db_b, spec, result_b, spec["counts_after"],
                  "existing", AGNES_SEED_ID)
    check("B child_of rows unchanged", rel_rows_of(db_b) == rels_before_b)
    with open(reg_path, encoding="utf-8") as fh:
        register_b = json.load(fh)
    check("B register records branch existing, 1 source created",
          register_b["agnes_branch"] == "existing"
          and len(register_b["created_sources"]) == 1
          and len(register_b["created_citations"]) == 6)

    # ---- Stop-on-surprise: tampered notes tail aborts ----
    db_c = os.path.join(tmp, "mock_c.db")
    build_mock(db_c, spec, agnes_seed=False, tamper_notes=True)
    before_c = counts_of(db_c)
    result_c = run_apply(pkg_dir, db_c)
    check("C surprise aborts", result_c.returncode == 1
          and "ABORTED" in result_c.stdout)
    check("C surprise leaves DB unchanged", counts_of(db_c) == before_c)

    final_hash = hashlib.sha256(open(SPEC_PATH, "rb").read()).hexdigest()
    check("shipped JSON byte-stable", final_hash == shipped_hash)

    failed = [c for c in CHECKS if not c[1]]
    print("=" * 60)
    print("HARNESS: %d/%d checks passed" % (len(CHECKS) - len(failed),
                                            len(CHECKS)))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
