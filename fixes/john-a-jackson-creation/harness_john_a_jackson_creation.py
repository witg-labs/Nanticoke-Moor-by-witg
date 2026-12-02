import hashlib, json, os, shutil, sqlite3, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
APPLY = "apply_john_a_jackson_creation.py"
SPEC = "john_a_jackson_creation_package.json"
REGISTER = "john_a_jackson_creation_register.json"
CONVENTION_NAME = "John A. Jackson (1869-1939)"
CHECKS = []
def check(name, cond):
    CHECKS.append((name, bool(cond)))
    print(("PASS " if cond else "FAIL ") + name, flush=True)

def fingerprint(cur, pid):
    h = hashlib.sha256()
    facts = cur.execute("SELECT fact_id, fact_type, date_string, place_string, value_string FROM facts WHERE person_id=? ORDER BY fact_id", (pid,)).fetchall()
    for f in facts:
        h.update(("|F" + str(f[0]) + "|" + str(f[1]) + "|" + str(f[2]) + "|" + str(f[3]) + "|" + str(f[4])).encode("utf-8", "replace"))
        for c in cur.execute("SELECT citation_id, source_id, evidence_text FROM citations WHERE fact_id=? ORDER BY citation_id", (f[0],)).fetchall():
            h.update(("|C" + str(c[0]) + "|" + str(c[1]) + "|" + str(c[2])).encode("utf-8", "replace"))
    return h.hexdigest()

SCHEMA = [
    "CREATE TABLE persons (person_id INTEGER PRIMARY KEY, name TEXT UNIQUE, source_page TEXT, birth_info TEXT, death_info TEXT, notes TEXT, dataset_source TEXT DEFAULT 'lynncjackson', first_name TEXT, middle_name TEXT, maiden_name TEXT, married_last_name TEXT, evidence_level INTEGER DEFAULT 1, suffix TEXT)",
    "CREATE TABLE facts (fact_id INTEGER PRIMARY KEY, person_id INTEGER, fact_type TEXT NOT NULL, date_string TEXT, place_string TEXT, value_string TEXT, place_id INTEGER)",
    "CREATE TABLE citations (citation_id INTEGER PRIMARY KEY, fact_id INTEGER, source_id INTEGER, evidence_text TEXT)",
    "CREATE TABLE relationships (id INTEGER PRIMARY KEY, person_a_id INTEGER, person_b_id INTEGER, relationship_type TEXT, evidence_text TEXT, certainty TEXT DEFAULT 'confirmed')",
    "CREATE TABLE sources (source_id INTEGER PRIMARY KEY, title TEXT, url TEXT, dataset TEXT)",
    "CREATE TABLE person_photos (id INTEGER PRIMARY KEY, person_id INTEGER, photo_id INTEGER, confidence_score REAL, is_primary INTEGER NOT NULL DEFAULT 0)",
    "CREATE TABLE person_obituaries (id INTEGER PRIMARY KEY, person_id INTEGER, obituary_id INTEGER, role TEXT, confidence_score REAL)",
    "CREATE TABLE personas (persona_id INTEGER PRIMARY KEY, source_id INTEGER, citation_id INTEGER, name_as_recorded TEXT, recorded_text TEXT, created_by TEXT NOT NULL, created_at TEXT NOT NULL)",
    "CREATE TABLE persona_facts (persona_fact_id INTEGER PRIMARY KEY, persona_id INTEGER NOT NULL, fact_type TEXT NOT NULL, date_string TEXT, place_string TEXT, value_string TEXT, place_id INTEGER)",
    "CREATE TABLE person_persona_links (link_id INTEGER PRIMARY KEY, persona_id INTEGER NOT NULL, person_id INTEGER NOT NULL, status TEXT NOT NULL, rationale TEXT, decided_in TEXT, decided_at TEXT, UNIQUE (persona_id, person_id))",
    "CREATE TABLE unified_photo_catalog (photo_id INTEGER PRIMARY KEY, primary_person_id INTEGER)",
    "CREATE TABLE photo_catalog (photo_id INTEGER PRIMARY KEY, primary_person_id INTEGER)",
]
TABLES = ["persons", "facts", "citations", "relationships", "sources", "person_photos", "person_obituaries", "personas", "person_persona_links"]

JACKSNJA = "John A. Jackson Preserved Primary Document \u2022 jacksnja.htm John A. Jackson was the son of Robert B. Jackson and Lydia Ann Wright. He was born in Sussex Co., DE. on 2 April, 1869 and died 8 January, 1939 in Sussex Co., DE."
NOTES_409 = "Linked to jacksnr2.htm | Verified via FindAGrave: https://www.findagrave.com/memorial/197860963/robert-jackson [Bulk batch2 split package 2026-11-29] Per the Bulk Accuracy Ruling Sheet (Section 1, approved 2026-11-28), the infant Robert B. Jackson (b. Nov 1883, d. 23 Aug 1886) was split off to his own profile."
NOTES_410 = "Linked to wright-l.htm | Verified via FindAGrave: https://www.findagrave.com/memorial/108017060/lydia-wright Bulk batch3: Racial Classification fact 15813 flagged generic_unverified (the 1860 census entry is a 10-year-old Lydia; this woman was born 1827). Death facts 11744/11745 (8 Jan 1939) are left in place, fenced pending the John A. Jackson profile decision. [Bulk batch3 package 2026-11-29]"

def build_mock(db):
    con = sqlite3.connect(str(db))
    cur = con.cursor()
    for s in SCHEMA:
        cur.execute(s)
    def person(pid, name, page, birth, death, notes, first="", middle="", maiden="", married="", level=3):
        cur.execute("INSERT INTO persons VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)", (pid, name, page, birth, death, notes, "lynncjackson", first, middle, maiden, married, level, None))
    def fact(fid, pid, ftype, date, place, value, cits):
        cur.execute("INSERT INTO facts VALUES (?,?,?,?,?,?,?)", (fid, pid, ftype, date, place, value, None))
        for cid, src, text in cits:
            cur.execute("INSERT INTO citations VALUES (?,?,?,?)", (cid, fid, src, text))
    def link(lid, per, pid, src, name):
        cur.execute("INSERT INTO personas VALUES (?,?,?,?,?,?,?)", (per, src, None, name, "{}", "harness", "2026-12-02"))
        cur.execute("INSERT INTO person_persona_links VALUES (?,?,?,?,?,?,?)", (lid, per, pid, "accepted", None, "backfill", None))
    for sid, title in [(15, "1850 Census"), (67, "Record: jacksnja.htm"), (74, "Record: jacksonl.htm"), (687, "1860 Census"), (688, "1870 Census"), (857, "1900 Census"), (982, "Record: FindAGrave Memorial 197860963"), (983, "Record: FindAGrave Memorial 108017060"), (1270, "Delaware Vital Statistics"), (1271, "Colonial Vital Register"), (1279, "1830 Census")]:
        cur.execute("INSERT INTO sources VALUES (?,?,?,?)", (sid, title, None, "mock"))
    person(409, "Robert B. Jackson", "jacksnja.htm", "15 Feb 1842", "29 Dec 1915", NOTES_409, first="Robert", middle="B.", married="Jackson")
    person(410, "Lydia Ann Wright", "jacksnja.htm", "1827", "1902 (aged 74\u201375)", NOTES_410, first="Lydia", middle="Ann", married="Wright")
    person(18, "John Jackson", "mock", "1864", "29 Apr 1914 (aged 49\u201350)", "")
    person(418, "John A. Jackson", "jacksnr2.htm", "1816", "23 Oct 1877 (aged 60\u201361)", "Linked to jacksnja.htm")
    person(7978, "Lydia Ann Wright Jackson", "mock", None, None, "")
    person(8791, "Mary E Jackson", "mock", None, None, "")
    # Profile 409: 7 facts, incl. citation 658 (source 67) and the fenced pair.
    fact(658, 409, "Name", None, None, "Robert B. Jackson", [(658, 67, JACKSNJA)])
    fact(11742, 409, "Death", "8 January, 1939", None, "died 8 January, 1939", [(15452, 982, "Memorial assertion: Robert B. Jackson documented in FindAGrave Memorial #197860963.")])
    fact(11743, 409, "Death", "8 January, 1939", None, "died 8 January, 1939", [(15453, 982, "Memorial assertion: Robert B. Jackson documented in FindAGrave Memorial #197860963.")])
    fact(15664, 409, "Racial Classification", "1850", "Sussex County, Delaware", "Enumerated as 'M' (Mulatto), age 7", [(14466, 15, "1850 Census: Jackson, Robert \u2014 F | Robert | 7 | M | James M. | 4"), (999001, None, "mock NULL-source citation (live shape: citations with source_id NULL)")])
    fact(15764, 409, "Racial Classification", "1860", "Sussex County, Delaware", "Enumerated as 'M' (Mulatto), age 17", [(14566, 687, "1860 Census: Jackson, Robert \u2014 M | Robert | 17 | M | M | James")])
    fact(15872, 409, "Racial Classification", "1870", "Sussex County, Delaware", "Enumerated as 'M' (Mulatto), age 27", [(14674, 688, "1870 Census: Jackson, Robert \u2014 JACKSON | Robert | 27 | M | M | seaman")])
    fact(16663, 409, "Marriage", None, "Delaware", "Marriage record documented for Robert B. Jackson", [(17268, 1270, "Delaware County Marriage Records, Bonds and Licenses; Marriage record on file for Robert B. Jackson.")])
    # Profile 410: 12 facts, incl. the fenced pair.
    fact(661, 410, "Name", None, None, "Lydia Ann Wright", [(661, 67, JACKSNJA)])
    fact(662, 410, "Birth", "1827", None, None, [(662, 67, JACKSNJA), (17269, 1271, "Civil & Vital Birth Registration; Official vital return recording Lydia Ann Wright, born 1827.")])
    fact(663, 410, "Death", "1902 (aged 74\u201375)", None, None, [(663, 67, JACKSNJA), (17270, 1270, "Bureau of Vital Statistics, Certificate and Return of Death; Official vital registration recording Lydia Ann Wright, deceased 1902 (aged 74\u201375).")])
    fact(733, 410, "Name", None, None, "Lydia Wright", [(733, 74, "Levin Jackson Preserved Primary Document \u2022 jacksonl.htm Levin Jackson was the son of Robert B. Jackson and Lydia Wright.")])
    fact(734, 410, "Birth", "1827", None, None, [(734, 74, "Levin Jackson Preserved Primary Document \u2022 jacksonl.htm Levin Jackson was the son of Robert B. Jackson and Lydia Wright.")])
    fact(735, 410, "Death", "1902 (aged 74\u201375)", None, None, [(735, 74, "Levin Jackson Preserved Primary Document \u2022 jacksonl.htm Levin Jackson was the son of Robert B. Jackson and Lydia Wright.")])
    fact(11744, 410, "Death", "8 January, 1939", None, "died 8 January, 1939", [(15454, 983, "Memorial assertion: Lydia Ann Wright documented in FindAGrave Memorial #108017060.")])
    fact(11745, 410, "Death", "8 January, 1939", None, "died 8 January, 1939", [(15455, 983, "Memorial assertion: Lydia Ann Wright documented in FindAGrave Memorial #108017060.")])
    fact(15813, 410, "Racial Classification", "1860", "Sussex County, Delaware", "Enumerated as 'M' (Mulatto), age 10", [(14615, 687, "1860 Census: Wright, Lydia \u2014 Lydia | 10 | F | M | Return | 9")])
    fact(16664, 410, "Burial", "1902 (aged 74\u201375)", "Delmarva", "Interred in Delmarva cemetery (Find a Grave #108017060)", [(17271, 983, "Gravestone photographic survey and memorial record for Lydia Ann Wright (Find a Grave Memorial #108017060).")])
    fact(16665, 410, "Census", "1830", "Delaware / Delmarva Peninsula", "Enumerated in 1830 US Federal Census", [(17272, 1279, "1830 United States Federal Census Schedule; Population schedule enumeration record for Lydia Ann Wright in Delmarva."), (17273, 857, "1900 United States Federal Census Schedule; Population schedule enumeration record for Lydia Ann Wright in Delmarva.")])
    fact(16666, 410, "Marriage", None, "Delaware", "Marriage record documented for Lydia Ann Wright", [(17274, 1270, "Delaware County Marriage Records, Bonds and Licenses; Marriage record on file for Lydia Ann Wright.")])
    cur.execute("INSERT INTO relationships VALUES (?,?,?,?,?,?)", (882, 409, 7978, "spouse", "GEDCOM Family @F70@ marriage", "confirmed"))
    cur.execute("INSERT INTO relationships VALUES (?,?,?,?,?,?)", (883, 8791, 409, "child_of", "GEDCOM Family tree linkage", "confirmed"))
    link(1718, 1718, 409, 15, "Robert B. Jackson")
    link(1719, 1719, 409, 67, "Robert B. Jackson")
    link(1722, 1722, 409, 982, "Robert B. Jackson")
    link(1724, 1724, 410, 67, "Lydia Ann Wright")
    link(1728, 1728, 410, 983, "Lydia Ann Wright")
    con.commit()
    con.close()

def counts_of(db):
    con = sqlite3.connect(str(db))
    got = {t: con.execute("SELECT COUNT(*) FROM " + t).fetchone()[0] for t in TABLES}
    con.close()
    return got

def rearm(db):
    spec = json.loads((HERE / SPEC).read_text())
    con = sqlite3.connect(str(db))
    cur = con.cursor()
    base = {t: cur.execute("SELECT COUNT(*) FROM " + t).fetchone()[0] for t in TABLES}
    post = dict(base)
    post["persons"] = base["persons"] + 1
    post["facts"] = base["facts"] - 1
    post["citations"] = base["citations"] - 1
    post["relationships"] = base["relationships"] + 2
    post["personas"] = base["personas"] + 1
    post["person_persona_links"] = base["person_persona_links"] + 1
    spec["baseline"] = base
    spec["post"] = post
    spec["fingerprints"] = {"409": fingerprint(cur, 409), "410": fingerprint(cur, 410)}
    con.close()
    return spec

def stage(tmp, spec):
    sdir = tmp / "fixes" / "john-a-jackson-creation"
    sdir.mkdir(parents=True)
    shutil.copyfile(str(HERE / APPLY), str(sdir / APPLY))
    (sdir / SPEC).write_text(json.dumps(spec))
    return sdir

def run_apply(sdir, db):
    env = dict(os.environ)
    env["JOHN_A_JACKSON_DB"] = str(db)
    return subprocess.run([sys.executable, str(sdir / APPLY)], capture_output=True, text=True, env=env)

def main():
    shipped = json.loads((HERE / SPEC).read_text())
    check("shipped spec arms the disambiguated name in new_person.name and exists_gate.name; Name fact value and persona name_as_recorded stay plain",
          shipped["new_person"]["name"] == CONVENTION_NAME and shipped["exists_gate"]["name"] == CONVENTION_NAME
          and shipped["new_facts"][0]["value_string"] == "John A. Jackson" and shipped["new_persona"]["name_as_recorded"] == "John A. Jackson")
    # ---- MAIN: full mechanics against a temp spec copy re-armed from the
    # mock. The shipped spec already arms the disambiguated name
    # 'John A. Jackson (1869-1939)' (the archive's convention, cf. 'Robert
    # B. Jackson (1883-1886)'), so no name override is needed here; the
    # shipped spec JSON on disk is never touched.
    tmp = Path(tempfile.mkdtemp(prefix="jaj-harness-main-"))
    db = tmp / "mock.db"
    build_mock(db)
    specB = rearm(db)
    sdir = stage(tmp, specB)
    con = sqlite3.connect(str(db))
    by_before = {pid: con.execute("SELECT * FROM persons WHERE person_id=?", (pid,)).fetchone() for pid in (18, 418)}
    con.close()
    r = run_apply(sdir, db)
    print(r.stdout)
    check("MAIN: apply exits 0 on mock", r.returncode == 0 and "APPLIED" in r.stdout)
    check("MAIN: post counts match re-armed spec", counts_of(db) == specB["post"])
    con = sqlite3.connect(str(db))
    cur = con.cursor()
    row = cur.execute("SELECT * FROM persons WHERE name=?", (CONVENTION_NAME,)).fetchone()
    cols = [d[0] for d in cur.description]
    prow = dict(zip(cols, row)) if row else {}
    np = specB["new_person"]
    check("MAIN: new person row carries the armed fields",
          prow.get("name") == CONVENTION_NAME and prow.get("first_name") == np["first_name"] and prow.get("middle_name") == np["middle_name"]
          and prow.get("maiden_name") == np["maiden_name"] and prow.get("married_last_name") == np["married_last_name"] and prow.get("suffix") is None
          and prow.get("birth_info") == np["birth_info"] and prow.get("death_info") == np["death_info"] and prow.get("dataset_source") == np["dataset_source"]
          and prow.get("source_page") == np["source_page"] and prow.get("evidence_level") == np["evidence_level"] and prow.get("notes") == np["notes"])
    new_id = prow.get("person_id")
    check("MAIN: fenced facts and citations detached; parent fact counts drop by two each",
          cur.execute("SELECT COUNT(*) FROM facts WHERE fact_id IN (11742,11743,11744,11745)").fetchone()[0] == 0
          and cur.execute("SELECT COUNT(*) FROM citations WHERE citation_id IN (15452,15453,15454,15455)").fetchone()[0] == 0
          and cur.execute("SELECT COUNT(*) FROM facts WHERE person_id=409").fetchone()[0] == 5
          and cur.execute("SELECT COUNT(*) FROM facts WHERE person_id=410").fetchone()[0] == 10)
    check("MAIN: NULL-source citation shape survives untouched on fact 15664",
          cur.execute("SELECT COUNT(*) FROM citations WHERE citation_id=999001 AND fact_id=15664 AND source_id IS NULL").fetchone()[0] == 1)
    nfacts = cur.execute("SELECT fact_id, fact_type, date_string, place_string, value_string FROM facts WHERE person_id=? ORDER BY fact_id", (new_id,)).fetchall()
    ok_facts = len(nfacts) == 3 and [f[1] for f in nfacts] == ["Name", "Birth", "Death"] and nfacts[0][4] == "John A. Jackson" and nfacts[1][2] == "2 April 1869" and nfacts[1][3] == "Sussex County, Delaware" and nfacts[2][2] == "8 January 1939"
    new_cits = []
    ok_cits = ok_facts
    if ok_facts:
        for f in nfacts:
            cs = cur.execute("SELECT citation_id, source_id, evidence_text FROM citations WHERE fact_id=?", (f[0],)).fetchall()
            if len(cs) != 1 or cs[0][1] != 67 or cs[0][2] != JACKSNJA:
                ok_cits = False
            else:
                new_cits.append(cs[0][0])
    check("MAIN: new profile has Name/Birth/Death facts, each with one source-67 citation carrying the verbatim copied text", ok_cits and len(new_cits) == 3)
    name_cit = cur.execute("SELECT citation_id FROM citations WHERE fact_id=?", (nfacts[0][0],)).fetchone()[0] if ok_facts else None
    per = cur.execute("SELECT * FROM personas WHERE source_id=67 AND citation_id=?", (name_cit,)).fetchone() if name_cit else None
    persona_ok = False
    if per:
        pcols = [d[0] for d in cur.description]
        pd = dict(zip(pcols, per))
        rec = json.loads(pd["recorded_text"])
        persona_ok = (pd["name_as_recorded"] == "John A. Jackson" and pd["created_by"] == "john-a-jackson-creation package 2026-12-02"
                      and rec.get("name_from") == "record" and rec.get("evidence_text") == JACKSNJA and sorted(rec.get("cluster_citation_ids", [])) == sorted(new_cits))
        link = cur.execute("SELECT * FROM person_persona_links WHERE persona_id=? AND person_id=?", (pd["persona_id"], new_id)).fetchone()
        persona_ok = persona_ok and bool(link) and link[3] == "accepted" and link[4] == specB["new_persona"]["link_rationale"] and link[5] == specB["new_persona"]["decided_in"]
    check("MAIN: persona and accepted link created with the cluster recorded_text", persona_ok)
    rels = cur.execute("SELECT person_b_id, relationship_type, certainty, evidence_text FROM relationships WHERE person_a_id=?", (new_id,)).fetchall()
    check("MAIN: two child_of rows to 409 and 410 with the armed evidence text",
          sorted(r[0] for r in rels) == [409, 410] and all(r[1] == "child_of" and r[2] == "confirmed" and r[3] == specB["new_relationships"][0]["evidence_text"] for r in rels))
    n409 = cur.execute("SELECT notes FROM persons WHERE person_id=409").fetchone()[0]
    n410 = cur.execute("SELECT notes FROM persons WHERE person_id=410").fetchone()[0]
    check("MAIN: package notes appended to 409 and 410 exactly",
          n409 == NOTES_409 + shipped["notes_append"]["409"]["text"] and n410 == NOTES_410 + shipped["notes_append"]["410"]["text"])
    by_after = {pid: cur.execute("SELECT * FROM persons WHERE person_id=?", (pid,)).fetchone() for pid in (18, 418)}
    check("MAIN: bystanders 18 and 418 byte-identical", by_before == by_after)
    reg_path = sdir / REGISTER
    reg = json.loads(reg_path.read_text()) if reg_path.exists() else {}
    check("MAIN: register records the four detached facts and citations in full, the new ids, and the 410/7978 follow-up",
          sorted(x["fact"]["fact_id"] for x in reg.get("detached_facts", [])) == [11742, 11743, 11744, 11745]
          and sorted(c["citation_id"] for x in reg.get("detached_facts", []) for c in x["citations"]) == [15452, 15453, 15454, 15455]
          and reg.get("new_person_id") == new_id
          and any(f.get("profiles") == [410, 7978] for f in reg.get("spotted_followups", [])))
    con.close()
    r2 = run_apply(sdir, db)
    check("MAIN: second run is idempotent (ALREADY APPLIED, exit 0)", r2.returncode == 0 and "ALREADY APPLIED" in r2.stdout)
    # Negative test: arm the bare name 'John A. Jackson' in a temp spec
    # copy. Profile 418 holds that exact name and persons.name is UNIQUE,
    # so the apply must abort on its name-collision gate with no writes.
    tmpB = Path(tempfile.mkdtemp(prefix="jaj-harness-neg0-"))
    dbB = tmpB / "mock.db"
    build_mock(dbB)
    specBar = rearm(dbB)
    specBar["new_person"]["name"] = "John A. Jackson"
    sdirB = stage(tmpB, specBar)
    beforeB = counts_of(dbB)
    rB = run_apply(sdirB, dbB)
    check("negative: arming the bare name 'John A. Jackson' aborts at the collision gate (418 holds it; persons.name UNIQUE) with no writes",
          rB.returncode == 1 and "name collision" in rB.stdout and counts_of(dbB) == beforeB and not (sdirB / REGISTER).exists())
    # Negative test: the plain-name exists guard. Give profile 418 a
    # birth_info containing '1869' in the mock (fingerprints cover facts
    # and citations only, so re-arming is unaffected); the apply must abort
    # pre-flight, because the creation target would already exist under the
    # plain name. (As shipped, 418's birth_info is '1816' and never trips
    # this guard.) Zero writes.
    tmpP = Path(tempfile.mkdtemp(prefix="jaj-harness-negp-"))
    dbP = tmpP / "mock.db"
    build_mock(dbP)
    con = sqlite3.connect(str(dbP))
    con.execute("UPDATE persons SET birth_info=? WHERE person_id=418", ("abt 1869",))
    con.commit()
    con.close()
    specP = rearm(dbP)
    sdirP = stage(tmpP, specP)
    beforeP = counts_of(dbP)
    rP = run_apply(sdirP, dbP)
    check("negative: a plain-named 'John A. Jackson' with birth_info containing '1869' aborts at the plain-name exists guard with no writes",
          rP.returncode == 1 and "already exists under the plain name" in rP.stdout and counts_of(dbP) == beforeP and not (sdirP / REGISTER).exists())
    # Negative test 1: corrupt a fingerprint; apply must abort, no writes.
    tmpN = Path(tempfile.mkdtemp(prefix="jaj-harness-neg1-"))
    dbN = tmpN / "mock.db"
    build_mock(dbN)
    specN = rearm(dbN)
    specN["fingerprints"]["409"] = "0" * 64
    sdirN = stage(tmpN, specN)
    beforeN = counts_of(dbN)
    rN = run_apply(sdirN, dbN)
    check("negative: fingerprint mismatch aborts with no writes", rN.returncode == 1 and "ABORT" in rN.stdout and counts_of(dbN) == beforeN)
    # Negative test 2: tamper citation 658's text (drop the comma in the
    # birth date) and re-arm fingerprints, so only the citation gate can fire.
    tmpT = Path(tempfile.mkdtemp(prefix="jaj-harness-neg2-"))
    dbT = tmpT / "mock.db"
    build_mock(dbT)
    con = sqlite3.connect(str(dbT))
    con.execute("UPDATE citations SET evidence_text=? WHERE citation_id=658", (JACKSNJA.replace("2 April, 1869", "2 April 1869"),))
    con.commit()
    con.close()
    specT = rearm(dbT)
    sdirT = stage(tmpT, specT)
    beforeT = counts_of(dbT)
    rT = run_apply(sdirT, dbT)
    check("negative: citation 658 text missing a required substring aborts at the source-text gate with no writes",
          rT.returncode == 1 and "source citation gate failed" in rT.stdout and counts_of(dbT) == beforeT)
    failed = [n for n, ok in CHECKS if not ok]
    print("HARNESS COMPLETE: " + str(len(CHECKS) - len(failed)) + "/" + str(len(CHECKS)) + " checks passed", flush=True)
    return 1 if failed else 0

if __name__ == "__main__":
    sys.exit(main())
