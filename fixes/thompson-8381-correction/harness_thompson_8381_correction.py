import hashlib, json, os, shutil, sqlite3, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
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
    "CREATE TABLE persons (person_id INTEGER PRIMARY KEY, name TEXT UNIQUE, first_name TEXT, middle_name TEXT, maiden_name TEXT, married_last_name TEXT, suffix TEXT, birth_info TEXT, death_info TEXT, notes TEXT, dataset_source TEXT, source_page TEXT, evidence_level INTEGER)",
    "CREATE TABLE facts (fact_id INTEGER PRIMARY KEY, person_id INTEGER, fact_type TEXT, date_string TEXT, place_string TEXT, value_string TEXT, place_id INTEGER)",
    "CREATE TABLE citations (citation_id INTEGER PRIMARY KEY, fact_id INTEGER, source_id INTEGER, evidence_text TEXT)",
    "CREATE TABLE relationships (id INTEGER PRIMARY KEY, person_a_id INTEGER, person_b_id INTEGER, relationship_type TEXT, evidence_text TEXT, certainty TEXT, UNIQUE(person_a_id, person_b_id, relationship_type))",
    "CREATE TABLE sources (source_id INTEGER PRIMARY KEY, title TEXT, url TEXT, dataset TEXT)",
    "CREATE TABLE person_photos (id INTEGER PRIMARY KEY, person_id INTEGER, photo_id INTEGER, confidence_score REAL, is_primary INTEGER)",
    "CREATE TABLE person_obituaries (id INTEGER PRIMARY KEY, person_id INTEGER, obituary_id INTEGER, role TEXT, confidence_score REAL)",
    "CREATE TABLE personas (persona_id INTEGER PRIMARY KEY, source_id INTEGER, citation_id INTEGER, name_as_recorded TEXT, recorded_text TEXT, created_by TEXT, created_at TEXT)",
    "CREATE TABLE person_persona_links (link_id INTEGER PRIMARY KEY, persona_id INTEGER, person_id INTEGER, status TEXT, rationale TEXT, decided_in TEXT, decided_at TEXT, UNIQUE(persona_id, person_id))",
    "CREATE TABLE unified_photo_catalog (photo_id INTEGER PRIMARY KEY, primary_person_id INTEGER)",
    "CREATE TABLE photo_catalog (photo_id INTEGER PRIMARY KEY, primary_person_id INTEGER)",
]
TABLES = ["persons", "facts", "citations", "relationships", "sources", "person_photos", "person_obituaries", "personas", "person_persona_links"]

BRIEFED_BASELINE = {"persons": 3845, "facts": 25901, "citations": 35485, "relationships": 3917, "sources": 2716, "person_photos": 3209, "person_obituaries": 122, "personas": 23476, "person_persona_links": 23476}
# The brief's summary line said citations 35487 ("add 6"), but its own eleven
# operations add 7 citations (death-cert source cited by two new facts, bond,
# birth-census, three census facts). The shipped spec arms the operations
# arithmetic: 35485 - 4 + 7 = 35488. Flagged in SPEC.md.
OPERATIONS_POST = {"persons": 3845, "facts": 25904, "citations": 35488, "relationships": 3917, "sources": 2718, "person_photos": 3209, "person_obituaries": 122, "personas": 23476, "person_persona_links": 23476}

LINK = "GEDCOM Family tree linkage"
PARENT = "Davis Family Tree GEDCOM parent-child record"
RELS_8381 = [
    (1828, 8381, 9109, "child_of", LINK, "confirmed"),
    (1864, 8381, 8382, "spouse", "GEDCOM Family @F202@ marriage 5 Dec 1885 Delaware, USA", "confirmed"),
    (1865, 8372, 8381, "child_of", LINK, "confirmed"),
    (1867, 8373, 8381, "child_of", LINK, "confirmed"),
    (1871, 9097, 8381, "child_of", LINK, "confirmed"),
    (1873, 8383, 8381, "child_of", LINK, "confirmed"),
    (1875, 8363, 8381, "child_of", LINK, "confirmed"),
    (1877, 8362, 8381, "child_of", LINK, "confirmed"),
    (1879, 8294, 8381, "child_of", LINK, "confirmed"),
    (1883, 9768, 8381, "child_of", LINK, "confirmed"),
    (1885, 9509, 8381, "child_of", LINK, "confirmed"),
    (1887, 8371, 8381, "child_of", LINK, "confirmed"),
    (31401, 8381, 8372, "parent_of", PARENT, "confirmed"),
    (31402, 8381, 8640, "parent_of", PARENT, "confirmed"),
    (31403, 8381, 8261, "parent_of", PARENT, "confirmed"),
    (31404, 8381, 8362, "parent_of", PARENT, "confirmed"),
    (31405, 8381, 11870, "parent_of", PARENT, "confirmed"),
    (31406, 8381, 9768, "parent_of", PARENT, "confirmed"),
    (31407, 8381, 8371, "parent_of", PARENT, "confirmed"),
]

def build_mock(db, name_collision=False):
    con = sqlite3.connect(str(db))
    cur = con.cursor()
    for s in SCHEMA:
        cur.execute(s)
    def person(pid, name, first="", middle="", maiden="", married="", suffix=None, birth=None, death=None, notes="", dataset="mock", page="mock", level=3):
        cur.execute("INSERT INTO persons VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)", (pid, name, first, middle, maiden, married, suffix, birth, death, notes, dataset, page, level))
    def fact(fid, pid, ftype, date, place, value, cits):
        cur.execute("INSERT INTO facts VALUES (?,?,?,?,?,?,?)", (fid, pid, ftype, date, place, value, None))
        for cid, src, ev in cits:
            cur.execute("INSERT INTO citations VALUES (?,?,?,?)", (cid, fid, src, ev))
    for sid in [622, 855, 856, 857, 858, 859, 861, 862, 1270, 1281]:
        cur.execute("INSERT INTO sources VALUES (?, 'mock source', NULL, 'mock')", (sid,))
    cur.execute("INSERT INTO sources VALUES (2715, 'Social Security NUMIDENT record for Ethel Gwendolyn Clarke (Davis), born 15 Nov 1918 Milton, Delaware; parents John Clarke and Lula Carey (FamilySearch)', 'https://www.familysearch.org/ark:/61903/1:1:6K36-W2P1', 'familysearch')")
    # Relationship endpoints (children of 8381, bare rows).
    for pid, nm in [(8372, "Louise Thompson"), (8373, "Maggie Thompson"), (9097, "Samuel L. Thompson"), (8383, "Gertrude M Thompson"),
                    (8363, "Maud Thompson"), (8362, "Elias H Thompson"), (8294, "Frank W Thompson"), (9768, "Joseph R. Thompson Sr"),
                    (9509, "Joseph B. S. Thompson"), (8371, "Helena J Thompson"), (8640, "Elizabeth Thompson"), (8261, "Gertrude Thompson"),
                    (11870, "William James Thompson" if name_collision else "Frank Thompson")]:
        person(pid, nm)
    # 9109 Robert Thompson: exact audited person row; one mock fact carrying a
    # NULL-source filler citation (9109's live fact layer was not printed by
    # the audit, so its fingerprint is re-armed from this mock, not checked
    # against the shipped live value; the shipped spec keeps the live value).
    person(9109, "Robert Thompson", first="Robert", middle="", maiden="", married="Thompson", suffix=None,
           birth="abt 1844 Delaware, USA", death="16 January 1929 Millsboro, Sussex County, Delaware, United States of America",
           notes="", dataset="davis_family_gedcom", page="Davis Family Tree.ged", level=3)
    fact(900109, 9109, "Name", None, None, "Robert Thompson", [(9001091, 622, None), (990001, None, "mock null-source citation")])
    # 8382 Mary C Thompson: exact audited live values (the gated bystander).
    person(8382, "Mary C Thompson", first="Mary", middle="C", maiden="", married="Thompson", suffix=None,
           birth="abt 1872 Pennsylvania", death="20 May 1960 Chester, Delaware, Pennsylvania, USA",
           notes="", dataset="davis_family_gedcom", page="Davis Family Tree.ged", level=3)
    fact(7884, 8382, "Name", None, None, "Mary C Thompson", [(7878, 622, None)])
    fact(7885, 8382, "Birth", "abt 1872 Pennsylvania", None, None, [(7879, 622, None), (30658, 1270, "Civil & Vital Birth Registration; Official vital return recording Mary C Thompson, born abt 1872 Pennsylvania.")])
    fact(7886, 8382, "Death", "20 May 1960 Chester, Delaware, Pennsylvania, USA", None, None, [(7880, 622, None), (30659, 1270, "Bureau of Vital Statistics, Certificate and Return of Death; Official vital registration recording Mary C Thompson, deceased 20 May 1960 Chester, Delaware, Pennsylvania, USA.")])
    fact(24586, 8382, "Census", "1880", "Delaware / Delmarva Peninsula", "Enumerated in 1880 US Federal Census", [(30660, 856, "1880 United States Federal Census Schedule; Population schedule enumeration record for Mary C Thompson in Delmarva."), (30661, 862, "1950 United States Federal Census Schedule; Population schedule enumeration record for Mary C Thompson in Delmarva.")])
    fact(24587, 8382, "Social Security Application", "1872", "United States", "Social Security Account Application (Form SS-5) on file for Mary C Thompson", [(30662, 1281, "Social Security Administration Numerical Identification (NUMIDENT) Files; Form SS-5 Application for Account Number filed for Mary C Thompson.")])
    fact(24588, 8382, "Marriage", None, "Delaware", "Marriage record documented for Mary C Thompson", [(30663, 1270, "Delaware County Marriage Records, Bonds and Licenses; Marriage record on file for Mary C Thompson.")])
    # 8381: exact audited live values.
    person(8381, "James W Thompson", first="James", middle="W", maiden="", married="Thompson", suffix=None,
           birth="August 1863 Delaware, United States", death="7 Dec 1948 West Bradford, Chester, Pennsylvania, USA",
           notes="", dataset="davis_family_gedcom", page="Davis Family Tree.ged", level=3)
    fact(7881, 8381, "Name", None, None, "James W Thompson", [(7875, 622, None)])
    fact(7882, 8381, "Birth", "August 1863 Delaware, United States", None, None, [(7876, 622, None), (30653, 1270, "Civil & Vital Birth Registration; Official vital return recording James W Thompson, born August 1863 Delaware, United States.")])
    fact(7883, 8381, "Death", "7 Dec 1948 West Bradford, Chester, Pennsylvania, USA", None, None, [(7877, 622, None), (30654, 1270, "Bureau of Vital Statistics, Certificate and Return of Death; Official vital registration recording James W Thompson, deceased 7 Dec 1948 West Bradford, Chester, Pennsylvania, USA.")])
    fact(24584, 8381, "Census", "1870", "Delaware / Delmarva Peninsula", "Enumerated in 1870 US Federal Census", [(30655, 855, "1870 United States Federal Census Schedule; Population schedule enumeration record for James W Thompson in Delmarva."), (30656, 861, "1940 United States Federal Census Schedule; Population schedule enumeration record for James W Thompson in Delmarva.")])
    fact(24585, 8381, "Marriage", None, "Delaware", "Marriage record documented for James W Thompson", [(30657, 1270, "Delaware County Marriage Records, Bonds and Licenses; Marriage record on file for James W Thompson.")])
    for r in RELS_8381:
        cur.execute("INSERT INTO relationships VALUES (?,?,?,?,?,?)", r)
    # 8381's four accepted persona links (source personas for the GEDCOM name).
    for lid, src in [(16193, 622), (16194, 855), (16195, 861), (16196, 1270)]:
        cur.execute("INSERT INTO personas VALUES (?,?,?,?,?,?,?)", (lid, src, None, "James W Thompson", "{}", "backfill", "2026-11-30"))
        cur.execute("INSERT INTO person_persona_links VALUES (?,?,?,?,?,?,?)", (lid, lid, 8381, "accepted", None, "backfill", None))
    con.commit()
    con.close()

def run_apply(script_dir, db):
    env = dict(os.environ)
    env["THOMPSON8381_DB"] = str(db)
    return subprocess.run([sys.executable, str(script_dir / "apply_thompson_8381_correction.py")], capture_output=True, text=True, env=env)

def rearm(spec, db):
    con = sqlite3.connect(str(db))
    cur = con.cursor()
    base = {t: cur.execute("SELECT COUNT(*) FROM " + t).fetchone()[0] for t in TABLES}
    mspec = json.loads(json.dumps(spec))
    mspec["baseline"] = base
    post = dict(base)
    post["facts"] = base["facts"] - len(spec["facts_detach"]) + len(spec["new_facts"])
    add_cits = sum(len(nf["citations"]) for nf in spec["new_facts"]) + sum(len(e.get("add_citations", [])) for e in spec["fact_edits"])
    post["citations"] = base["citations"] - sum(len(d["citation_ids"]) for d in spec["facts_detach"]) + add_cits
    post["sources"] = base["sources"] + len(spec["new_sources"])
    mspec["post"] = post
    for pid_s in mspec["fingerprints"]:
        mspec["fingerprints"][pid_s] = fingerprint(cur, int(pid_s))
    con.close()
    return mspec, base, post

def main():
    spec = json.loads((HERE / "thompson_8381_correction_package.json").read_text())
    check("shipped spec baseline matches the briefed live counts", spec["baseline"] == BRIEFED_BASELINE)
    check("shipped spec post-state matches the operations arithmetic (facts 25904, citations 35488, sources 2718; brief summary said 35487, flagged in SPEC)", spec["post"] == OPERATIONS_POST)
    tmp = Path(tempfile.mkdtemp(prefix="thompson8381-harness-"))
    sdir = tmp / "fixes" / "thompson-8381-correction"
    sdir.mkdir(parents=True)
    shutil.copyfile(str(HERE / "apply_thompson_8381_correction.py"), str(sdir / "apply_thompson_8381_correction.py"))
    db = tmp / "mock.db"
    build_mock(db)
    con = sqlite3.connect(str(db))
    cur = con.cursor()
    check("mock 8381 fingerprint equals the shipped (live-armed) fingerprint", fingerprint(cur, 8381) == spec["fingerprints"]["8381"])
    check("mock 8382 fingerprint equals the shipped (live-armed) fingerprint", fingerprint(cur, 8382) == spec["fingerprints"]["8382"])
    con.close()
    mspec, base, post = rearm(spec, db)
    (sdir / "thompson_8381_correction_package.json").write_text(json.dumps(mspec))
    r = run_apply(sdir, db)
    print(r.stdout)
    check("apply exits 0 on mock", r.returncode == 0 and "APPLIED" in r.stdout)
    con = sqlite3.connect(str(db))
    cur = con.cursor()
    got = {t: cur.execute("SELECT COUNT(*) FROM " + t).fetchone()[0] for t in TABLES}
    check("post counts match re-armed spec", got == post)
    srow = cur.execute("SELECT name, first_name, middle_name, maiden_name, married_last_name, suffix, birth_info, death_info, dataset_source, source_page, evidence_level, notes FROM persons WHERE person_id=8381").fetchone()
    check("8381 renamed exactly (William James Thompson; death_info 11 Jan 1944 Millsboro...; birth_info and all other fields unchanged; note appended)",
          srow[0] == "William James Thompson" and srow[1] == "William" and srow[2] == "James" and srow[3] == "" and srow[4] == "Thompson" and srow[5] is None
          and srow[6] == "August 1863 Delaware, United States" and srow[7] == "11 Jan 1944 Millsboro, Sussex, Delaware, United States"
          and srow[8] == "davis_family_gedcom" and srow[9] == "Davis Family Tree.ged" and srow[10] == 3
          and (srow[11] or "").startswith("[Thompson 8381 correction package 2026-12-03") and "Robert R Thompson" in srow[11] and "William J Ingram" in srow[11])
    f7881 = cur.execute("SELECT value_string FROM facts WHERE fact_id=7881").fetchone()
    c7881 = sorted(x[0] for x in cur.execute("SELECT citation_id FROM citations WHERE fact_id=7881"))
    check("fact 7881 value corrected to William James Thompson; citation 7875 kept", f7881[0] == "William James Thompson" and c7881 == [7875])
    check("detached facts 7883/24584 and citations 7877/30654/30655/30656 are gone",
          cur.execute("SELECT COUNT(*) FROM facts WHERE fact_id IN (7883, 24584)").fetchone()[0] == 0 and cur.execute("SELECT COUNT(*) FROM citations WHERE citation_id IN (7877, 30654, 30655, 30656)").fetchone()[0] == 0)
    srcs = {row[1]: row for row in cur.execute("SELECT source_id, title, url, dataset FROM sources").fetchall() if row[1] in (spec["new_sources"][0]["title"], spec["new_sources"][1]["title"])}
    dc = srcs.get(spec["new_sources"][0]["title"])
    mb = srcs.get(spec["new_sources"][1]["title"])
    check("two new sources created with armed titles/urls and dataset mirrored from source 2715",
          dc is not None and mb is not None and dc[2] == spec["new_sources"][0]["url"] and mb[2] == spec["new_sources"][1]["url"] and dc[3] == "familysearch" and mb[3] == "familysearch")
    def new_fact(ftype, date, value):
        return cur.execute("SELECT fact_id FROM facts WHERE person_id=8381 AND fact_type=? AND date_string IS ? AND value_string IS ?", (ftype, date, value)).fetchone()
    def cit_of(fid):
        return cur.execute("SELECT source_id, evidence_text FROM citations WHERE fact_id=?", (fid,)).fetchall()
    nf = {nf["key"]: nf for nf in spec["new_facts"]}
    drow = new_fact("Death", "11 Jan 1944", None)
    check("new Death fact (11 Jan 1944, Millsboro) cited to the death-certificate source with the armed evidence text",
          drow is not None and cit_of(drow[0]) == [(dc[0], nf["death"]["citations"][0]["evidence_text"])] and cur.execute("SELECT place_string FROM facts WHERE fact_id=?", (drow[0],)).fetchone()[0] == "Millsboro, Sussex, Delaware, United States")
    nrow = new_fact("Name", None, "William J Thompson")
    check("new Name fact 'William J Thompson' cited to the death-certificate source with the armed evidence text",
          nrow is not None and cit_of(nrow[0]) == [(dc[0], nf["name_variant"]["citations"][0]["evidence_text"])])
    cens_ok = True
    for key, srcid in [("census_1900", 857), ("census_1910", 858), ("census_1920", 859)]:
        f = new_fact("Census", nf[key]["date_string"], nf[key]["value_string"])
        if f is None or cit_of(f[0]) != [(srcid, nf[key]["citations"][0]["evidence_text"])]:
            cens_ok = False
    check("three new Census facts (1900/1910/1920) cited to sources 857/858/859 with the armed household evidence texts", cens_ok)
    c7882 = sorted(x[0] for x in cur.execute("SELECT citation_id FROM citations WHERE fact_id=7882"))
    new7882 = cur.execute("SELECT source_id, evidence_text FROM citations WHERE fact_id=7882 AND citation_id NOT IN (7876, 30653)").fetchall()
    check("fact 7882 (Birth) keeps citations 7876/30653 and gains the 1900 census citation (source 857)",
          c7882[:2] == [7876, 30653] and len(c7882) == 3 and new7882 == [(857, nf["census_1900"]["citations"][0]["evidence_text"])])
    f24585 = cur.execute("SELECT date_string, place_string, value_string FROM facts WHERE fact_id=24585").fetchone()
    c24585 = sorted(x[0] for x in cur.execute("SELECT citation_id FROM citations WHERE fact_id=24585"))
    new24585 = cur.execute("SELECT source_id, evidence_text FROM citations WHERE fact_id=24585 AND citation_id != 30657").fetchall()
    bond_text = [e for e in spec["fact_edits"] if e["fact_id"] == 24585][0]["add_citations"][0]["evidence_text"]
    check("fact 24585 (Marriage) dated 5 Dec 1885, value names the bond and bride, place unchanged, citation 30657 kept plus the bond citation",
          f24585 == ("5 Dec 1885", "Delaware", "Marriage bond for the marriage of William J Thompson and Elizabeth Dickerson") and c24585[0] == 30657 and len(c24585) == 2 and new24585 == [(mb[0], bond_text)])
    rels_now = cur.execute("SELECT id, person_a_id, person_b_id, relationship_type, evidence_text, certainty FROM relationships WHERE person_a_id=8381 OR person_b_id=8381 ORDER BY id").fetchall()
    check("all 19 relationship rows on 8381 unchanged in full", rels_now == RELS_8381)
    links = sorted(x[0] for x in cur.execute("SELECT link_id FROM person_persona_links WHERE person_id=8381"))
    check("8381's four persona links unchanged", links == [16193, 16194, 16195, 16196])
    brow = cur.execute("SELECT name, first_name, middle_name, birth_info, death_info, notes FROM persons WHERE person_id=8382").fetchone()
    check("bystanders unchanged: 8382 fingerprint and person row; 9109 fingerprint (re-armed) unchanged",
          fingerprint(cur, 8382) == mspec["fingerprints"]["8382"] and brow == ("Mary C Thompson", "Mary", "C", "abt 1872 Pennsylvania", "20 May 1960 Chester, Delaware, Pennsylvania, USA", "")
          and fingerprint(cur, 9109) == mspec["fingerprints"]["9109"])
    check("NULL-source filler citation survives on mock fact 900109", cur.execute("SELECT COUNT(*) FROM citations WHERE citation_id=990001 AND fact_id=900109 AND source_id IS NULL").fetchone()[0] == 1)
    reg_path = sdir / "thompson_8381_correction_register.json"
    reg = json.loads(reg_path.read_text()) if reg_path.exists() else {}
    det = reg.get("detached_facts", [])
    check("register records 2 detached facts with 4 citations in full, the person update, 2 new sources, 5 new facts, 2 added citations",
          sorted(d["fact"]["fact_id"] for d in det) == [7883, 24584] and sorted(c["citation_id"] for d in det for c in d["citations"]) == [7877, 30654, 30655, 30656]
          and reg.get("person_update", {}).get("before", {}).get("name") == "James W Thompson" and reg.get("person_update", {}).get("after", {}).get("name") == "William James Thompson"
          and len(reg.get("new_sources", [])) == 2 and sorted(n["key"] for n in reg.get("new_facts", [])) == ["census_1900", "census_1910", "census_1920", "death", "name_variant"]
          and len(reg.get("added_citations", [])) == 2 and reg.get("post_counts") == post)
    con.close()
    r2 = run_apply(sdir, db)
    check("second run is idempotent (ALREADY APPLIED, exit 0)", r2.returncode == 0 and "ALREADY APPLIED" in r2.stdout)
    # Negative test 1: corrupt the subject fingerprint; apply must abort and change nothing.
    tmp2 = Path(tempfile.mkdtemp(prefix="thompson8381-harness-neg-"))
    sdir2 = tmp2 / "fixes" / "thompson-8381-correction"
    sdir2.mkdir(parents=True)
    shutil.copyfile(str(HERE / "apply_thompson_8381_correction.py"), str(sdir2 / "apply_thompson_8381_correction.py"))
    db2 = tmp2 / "mock.db"
    build_mock(db2)
    bad = json.loads((sdir / "thompson_8381_correction_package.json").read_text())
    bad["fingerprints"]["8381"] = "0" * 64
    (sdir2 / "thompson_8381_correction_package.json").write_text(json.dumps(bad))
    con = sqlite3.connect(str(db2))
    before = {t: con.execute("SELECT COUNT(*) FROM " + t).fetchone()[0] for t in TABLES}
    con.close()
    r3 = run_apply(sdir2, db2)
    con = sqlite3.connect(str(db2))
    after = {t: con.execute("SELECT COUNT(*) FROM " + t).fetchone()[0] for t in TABLES}
    con.close()
    check("fingerprint mismatch aborts with no writes", r3.returncode == 1 and "ABORT" in r3.stdout and before == after)
    # Negative test 2: a person already named "William James Thompson" at baseline counts; apply must abort at the name-collision gate with no writes.
    tmp3 = Path(tempfile.mkdtemp(prefix="thompson8381-harness-neg2-"))
    sdir3 = tmp3 / "fixes" / "thompson-8381-correction"
    sdir3.mkdir(parents=True)
    shutil.copyfile(str(HERE / "apply_thompson_8381_correction.py"), str(sdir3 / "apply_thompson_8381_correction.py"))
    db3 = tmp3 / "mock.db"
    build_mock(db3, name_collision=True)
    shutil.copyfile(str(sdir / "thompson_8381_correction_package.json"), str(sdir3 / "thompson_8381_correction_package.json"))
    con = sqlite3.connect(str(db3))
    before3 = {t: con.execute("SELECT COUNT(*) FROM " + t).fetchone()[0] for t in TABLES}
    con.close()
    r4 = run_apply(sdir3, db3)
    con = sqlite3.connect(str(db3))
    after3 = {t: con.execute("SELECT COUNT(*) FROM " + t).fetchone()[0] for t in TABLES}
    con.close()
    check("pre-existing 'William James Thompson' aborts at the name-collision gate with no writes", r4.returncode == 1 and "name collision" in r4.stdout and before3 == after3)
    failed = [n for n, ok in CHECKS if not ok]
    print("HARNESS COMPLETE: " + str(len(CHECKS) - len(failed)) + "/" + str(len(CHECKS)) + " checks passed", flush=True)
    return 1 if failed else 0

if __name__ == "__main__":
    sys.exit(main())
