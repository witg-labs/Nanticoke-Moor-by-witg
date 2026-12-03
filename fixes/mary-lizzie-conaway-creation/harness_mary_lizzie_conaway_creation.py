import hashlib, json, os, shutil, sqlite3, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
CHECKS = []
def check(name, cond):
    CHECKS.append((name, bool(cond)))
    print(("PASS " if cond else "FAIL ") + name, flush=True)

US = "\x1f"
def _val(s):
    return "NULL" if s is None else str(s)

def fingerprint(cur, pid):
    # The arming audit's algorithm, identical to the apply's.
    parts = []
    prows = cur.execute(
        "SELECT person_id, name, source_page, birth_info, death_info, notes, dataset_source, "
        "first_name, middle_name, maiden_name, married_last_name, evidence_level, suffix "
        "FROM persons WHERE person_id=?", (pid,)).fetchall()
    for p in prows:
        parts.extend(["P"] + [_val(x) for x in p])
    facts = cur.execute(
        "SELECT fact_id, fact_type, date_string, place_string, value_string, place_id "
        "FROM facts WHERE person_id=? ORDER BY fact_id", (pid,)).fetchall()
    fact_ids = [f[0] for f in facts]
    for f in facts:
        parts.extend(["F"] + [_val(x) for x in f])
    if fact_ids:
        ph = ",".join("?" for _ in fact_ids)
        cits = cur.execute(
            "SELECT citation_id, fact_id, source_id, evidence_text FROM citations "
            "WHERE fact_id IN (" + ph + ") ORDER BY citation_id", tuple(fact_ids)).fetchall()
        for c in cits:
            parts.extend(["C"] + [_val(x) for x in c])
        flags = cur.execute(
            "SELECT fact_id, flag, note FROM fact_quality_flags "
            "WHERE fact_id IN (" + ph + ") ORDER BY fact_id, flag, note", tuple(fact_ids)).fetchall()
        for fl in flags:
            parts.extend(["Q"] + [_val(x) for x in fl])
    return hashlib.sha256(US.join(parts).encode("utf-8", "replace")).hexdigest()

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
    "CREATE TABLE fact_quality_flags (fact_id INTEGER PRIMARY KEY, flag TEXT, note TEXT, applied_at TEXT)",
    "CREATE TABLE unified_photo_catalog (photo_id INTEGER PRIMARY KEY, primary_person_id INTEGER)",
    "CREATE TABLE photo_catalog (photo_id INTEGER PRIMARY KEY, primary_person_id INTEGER)",
]
TABLES = ["persons", "facts", "citations", "relationships", "sources", "person_photos", "person_obituaries", "personas", "person_persona_links"]

BRIEFED_BASELINE = {"persons": 3845, "facts": 25907, "citations": 35490, "relationships": 3913, "sources": 2719, "person_photos": 3209, "person_obituaries": 122, "personas": 23476, "person_persona_links": 23476}
# Operations arithmetic: persons +1, facts +2, citations +2, relationships +7,
# sources +1, personas +1, person_persona_links +1.
OPERATIONS_POST = {"persons": 3846, "facts": 25909, "citations": 35492, "relationships": 3920, "sources": 2720, "person_photos": 3209, "person_obituaries": 122, "personas": 23477, "person_persona_links": 23477}

LINK = "GEDCOM Family tree linkage"
PARENT = "Davis Family Tree GEDCOM parent-child record"
RELS = [
    (2398, 8380, 10203, "spouse", "GEDCOM Family @F268@ marriage", "confirmed"),
    (3255, 8380, 8378, "child_of", LINK, "confirmed"),
    (3257, 8379, 8378, "child_of", LINK, "confirmed"),
    (3259, 10193, 8378, "child_of", LINK, "confirmed"),
    (31685, 8378, 8380, "parent_of", PARENT, "confirmed"),
    (31686, 8378, 8379, "parent_of", PARENT, "confirmed"),
    (31687, 8378, 10193, "parent_of", PARENT, "confirmed"),
]

SPEC = json.loads((HERE / "mary_lizzie_conaway_creation.json").read_text())

def build_mock(db, name_collision=False):
    con = sqlite3.connect(str(db))
    cur = con.cursor()
    for s in SCHEMA:
        cur.execute(s)
    def person_from_gate(pid, gate):
        cur.execute("INSERT INTO persons VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (pid, gate["name"], gate["first_name"], gate["middle_name"], gate["maiden_name"],
                     gate["married_last_name"], gate["suffix"], gate["birth_info"], gate["death_info"],
                     gate["notes"], gate["dataset_source"], gate["source_page"], gate["evidence_level"]))
    def fact(fid, pid, ftype, date, place, value, cits):
        cur.execute("INSERT INTO facts VALUES (?,?,?,?,?,?,?)", (fid, pid, ftype, date, place, value, None))
        for cid, src, ev in cits:
            cur.execute("INSERT INTO citations VALUES (?,?,?,?)", (cid, fid, src, ev))
    for sid in [622, 856, 858, 859, 861, 862, 1270, 1281]:
        cur.execute("INSERT INTO sources VALUES (?, 'mock source', NULL, 'mock')", (sid,))
    # Gated profiles: person rows taken from the shipped spec's gates, which
    # were verified mechanically against the arming audit output.
    for pid_s, gate in SPEC["subject_person_gates"].items():
        person_from_gate(int(pid_s), gate)
    for pid_s, gate in SPEC["bystander_person_gates"].items():
        person_from_gate(int(pid_s), gate)
    if name_collision:
        cur.execute("INSERT INTO persons VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (999001, "Mary Lizzie Conaway", "Mary", "Lizzie", "", "Conaway", None, "abt 1885", "unknown", "", "mock", "mock", 1))
    # The four subjects' exact audited fact layers (reproduce the shipped fingerprints).
    fact(7872, 8378, "Name", None, None, "Robert James Conaway", [(7866, 622, None)])
    fact(7873, 8378, "Birth", "29 apr 1872 Delaware", None, None, [(7867, 622, None), (30635, 1270, "Civil & Vital Birth Registration; Official vital return recording Robert James Conaway, born 29 apr 1872 Delaware.")])
    fact(7874, 8378, "Death", "03 Feb 1961 Millsboro, Delaware, USA", None, None, [(7868, 622, None), (30636, 1270, "Bureau of Vital Statistics, Certificate and Return of Death; Official vital registration recording Robert James Conaway, deceased 03 Feb 1961 Millsboro, Delaware, USA.")])
    fact(24575, 8378, "Census", "1880", "Delaware / Delmarva Peninsula", "Enumerated in 1880 US Federal Census", [(30637, 856, "1880 United States Federal Census Schedule; Population schedule enumeration record for Robert James Conaway in Delmarva."), (30638, 862, "1950 United States Federal Census Schedule; Population schedule enumeration record for Robert James Conaway in Delmarva.")])
    fact(24576, 8378, "Social Security Application", "1872", "United States", "Social Security Account Application (Form SS-5) on file for Robert James Conaway", [(30639, 1281, "Social Security Administration Numerical Identification (NUMIDENT) Files; Form SS-5 Application for Account Number filed for Robert James Conaway.")])
    fact(24577, 8378, "Marriage", None, "Delaware", "Marriage record documented for Robert James Conaway", [(30640, 1270, "Delaware County Marriage Records, Bonds and Licenses; Marriage record on file for Robert James Conaway.")])
    fact(7878, 8380, "Name", None, None, "William Thomas Conaway", [(7872, 622, None)])
    fact(7879, 8380, "Birth", "15 Sep 1906 Delaware", None, None, [(7873, 622, None), (30647, 1270, "Civil & Vital Birth Registration; Official vital return recording William Thomas Conaway, born 15 Sep 1906 Delaware.")])
    fact(7880, 8380, "Death", "27 February 1970 Lewes, Sussex County, Delaware, United States of America", None, None, [(7874, 622, None), (30648, 1270, "Bureau of Vital Statistics, Certificate and Return of Death; Official vital registration recording William Thomas Conaway, deceased 27 February 1970 Lewes, Sussex County, Delaware, United States of America.")])
    fact(24581, 8380, "Census", "1910", "Delaware / Delmarva Peninsula", "Enumerated in 1910 US Federal Census", [(30649, 858, "1910 United States Federal Census Schedule; Population schedule enumeration record for William Thomas Conaway in Delmarva."), (30650, 862, "1950 United States Federal Census Schedule; Population schedule enumeration record for William Thomas Conaway in Delmarva.")])
    fact(24582, 8380, "Social Security Application", "1906", "United States", "Social Security Account Application (Form SS-5) on file for William Thomas Conaway", [(30651, 1281, "Social Security Administration Numerical Identification (NUMIDENT) Files; Form SS-5 Application for Account Number filed for William Thomas Conaway.")])
    fact(24583, 8380, "Marriage", None, "Delaware", "Marriage record documented for William Thomas Conaway", [(30652, 1270, "Delaware County Marriage Records, Bonds and Licenses; Marriage record on file for William Thomas Conaway.")])
    fact(7875, 8379, "Name", None, None, "Sarah Luvenia Conaway", [(7869, 622, None)])
    fact(7876, 8379, "Birth", "11 September 1909 Millsboro, Sussex County, Delaware, United States of America", None, None, [(7870, 622, None), (30641, 1270, "Civil & Vital Birth Registration; Official vital return recording Sarah Luvenia Conaway, born 11 September 1909 Millsboro, Sussex County, Delaware, United States of America.")])
    fact(7877, 8379, "Death", "27 November 1944 Dagsboro, Sussex County, Delaware, United States of America", None, None, [(7871, 622, None), (30642, 1270, "Bureau of Vital Statistics, Certificate and Return of Death; Official vital registration recording Sarah Luvenia Conaway, deceased 27 November 1944 Dagsboro, Sussex County, Delaware, United States of America.")])
    fact(24578, 8379, "Census", "1910", "Delaware / Delmarva Peninsula", "Enumerated in 1910 US Federal Census", [(30643, 858, "1910 United States Federal Census Schedule; Population schedule enumeration record for Sarah Luvenia Conaway in Delmarva."), (30644, 861, "1940 United States Federal Census Schedule; Population schedule enumeration record for Sarah Luvenia Conaway in Delmarva.")])
    fact(24579, 8379, "Social Security Application", "1909", "United States", "Social Security Account Application (Form SS-5) on file for Sarah Luvenia Conaway", [(30645, 1281, "Social Security Administration Numerical Identification (NUMIDENT) Files; Form SS-5 Application for Account Number filed for Sarah Luvenia Conaway.")])
    fact(24580, 8379, "Marriage", None, "Delaware", "Marriage record documented for Sarah Luvenia Conaway", [(30646, 1270, "Delaware County Marriage Records, Bonds and Licenses; Marriage record on file for Sarah Luvenia Conaway.")])
    fact(9554, 10193, "Name", None, None, "Annie Conaway", [(9548, 622, None)])
    fact(9555, 10193, "Birth", "18 March 1913 Delaware", None, None, [(9549, 622, None), (33519, 1270, "Civil & Vital Birth Registration; Official vital return recording Annie Conaway, born 18 March 1913 Delaware.")])
    fact(9556, 10193, "Death", "17 August 1978", None, None, [(9550, 622, None), (33520, 1270, "Bureau of Vital Statistics, Certificate and Return of Death; Official vital registration recording Annie Conaway, deceased 17 August 1978.")])
    fact(25884, 10193, "Census", "1920", "Delaware / Delmarva Peninsula", "Enumerated in 1920 US Federal Census", [(33521, 859, "1920 United States Federal Census Schedule; Population schedule enumeration record for Annie Conaway in Delmarva."), (33522, 862, "1950 United States Federal Census Schedule; Population schedule enumeration record for Annie Conaway in Delmarva.")])
    fact(25885, 10193, "Social Security Application", "1913", "United States", "Social Security Account Application (Form SS-5) on file for Annie Conaway", [(33523, 1281, "Social Security Administration Numerical Identification (NUMIDENT) Files; Form SS-5 Application for Account Number filed for Annie Conaway.")])
    fact(25886, 10193, "Marriage", None, "Delaware", "Marriage record documented for Annie Conaway", [(33524, 1270, "Delaware County Marriage Records, Bonds and Licenses; Marriage record on file for Annie Conaway.")])
    # Gated bystanders: one Name fact each (their full live fact layers were
    # not printed by the audit, so their fingerprints are re-armed from this
    # mock; the shipped spec keeps the live values from Dump 2).
    fact(667401, 6674, "Name", None, None, "Mary Conaway", [(6674011, 622, None)])
    fact(939401, 9394, "Name", None, None, "Lillie M Conaway", [(9394011, 622, None)])
    fact(1000901, 10009, "Name", None, None, "Lucy A. Conaway", [(10009011, 622, None)])
    fact(1020301, 10203, "Name", None, None, "Elizabeth Conaway", [(10203011, 622, None)])
    for r in RELS:
        cur.execute("INSERT INTO relationships VALUES (?,?,?,?,?,?)", r)
    con.commit()
    con.close()

def run_apply(script_dir, db):
    env = dict(os.environ)
    env["MARY_LIZZIE_CONAWAY_DB"] = str(db)
    return subprocess.run([sys.executable, str(script_dir / "apply_mary_lizzie_conaway_creation.py")], capture_output=True, text=True, env=env)

def rearm(spec, db):
    con = sqlite3.connect(str(db))
    cur = con.cursor()
    base = {t: cur.execute("SELECT COUNT(*) FROM " + t).fetchone()[0] for t in TABLES}
    mspec = json.loads(json.dumps(spec))
    mspec["baseline"] = base
    post = dict(base)
    post["persons"] = base["persons"] + 1
    post["sources"] = base["sources"] + 1
    post["facts"] = base["facts"] + len(spec["new_facts"])
    post["citations"] = base["citations"] + sum(len(nf["citations"]) for nf in spec["new_facts"])
    post["relationships"] = base["relationships"] + len(spec["new_relationships"])
    post["personas"] = base["personas"] + 1
    post["person_persona_links"] = base["person_persona_links"] + 1
    mspec["post"] = post
    for pid_s in mspec["fingerprints"]:
        mspec["fingerprints"][pid_s] = fingerprint(cur, int(pid_s))
    con.close()
    return mspec, base, post

def stage(tmp, spec_obj):
    sdir = tmp / "fixes" / "mary-lizzie-conaway-creation"
    sdir.mkdir(parents=True)
    shutil.copyfile(str(HERE / "apply_mary_lizzie_conaway_creation.py"), str(sdir / "apply_mary_lizzie_conaway_creation.py"))
    (sdir / "mary_lizzie_conaway_creation.json").write_text(json.dumps(spec_obj))
    return sdir

def counts_of(db):
    con = sqlite3.connect(str(db))
    got = {t: con.execute("SELECT COUNT(*) FROM " + t).fetchone()[0] for t in TABLES}
    con.close()
    return got

def main():
    spec = SPEC
    check("shipped spec baseline matches the briefed live counts", spec["baseline"] == BRIEFED_BASELINE)
    check("shipped spec post-state matches the operations arithmetic (persons 3846, facts 25909, citations 35492, relationships 3920, sources 2720, personas 23477, links 23477)", spec["post"] == OPERATIONS_POST)
    check("shipped spec arms the briefed sets (8 fingerprint gates; pre-existing rows {2398, 3255, 3257, 3259, 31685, 31686, 31687}; 7 new relationships, all certainty 'confirmed' per the recorded decision; new source dataset 'familysearch_tree' per the recorded decision)",
          sorted(int(k) for k in spec["fingerprints"]) == [6674, 8378, 8379, 8380, 9394, 10009, 10193, 10203]
          and spec["preexisting_relationship_rows"] == [2398, 3255, 3257, 3259, 31685, 31686, 31687]
          and len(spec["new_relationships"]) == 7 and all(r["certainty"] == "confirmed" for r in spec["new_relationships"])
          and spec["new_source"]["dataset"] == "familysearch_tree" and "familysearch_tree" in spec["new_source"]["dataset_decision"]
          and "confirmed" in spec["certainty_decision"])
    tmp = Path(tempfile.mkdtemp(prefix="conaway-harness-"))
    db = tmp / "mock.db"
    build_mock(db)
    con = sqlite3.connect(str(db))
    cur = con.cursor()
    subj_fp_ok = all(fingerprint(cur, int(pid_s)) == spec["fingerprints"][pid_s] for pid_s in spec["subject_person_gates"])
    check("mock fingerprints of all four subjects equal the shipped (live-armed) fingerprints", subj_fp_ok)
    rels_before = cur.execute("SELECT id, person_a_id, person_b_id, relationship_type, evidence_text, certainty FROM relationships ORDER BY id").fetchall()
    con.close()
    mspec, base, post = rearm(spec, db)
    sdir = stage(tmp, mspec)
    r = run_apply(sdir, db)
    print(r.stdout)
    check("apply exits 0 on mock", r.returncode == 0 and "APPLIED" in r.stdout)
    con = sqlite3.connect(str(db))
    cur = con.cursor()
    got = {t: cur.execute("SELECT COUNT(*) FROM " + t).fetchone()[0] for t in TABLES}
    check("post counts match re-armed spec", got == post)
    src = cur.execute("SELECT source_id, title, url, dataset FROM sources WHERE title=?", (spec["new_source"]["title"],)).fetchone()
    check("new FamilySearch Tree source created with the armed title/url and dataset familysearch_tree",
          src is not None and src[2] == spec["new_source"]["url"] and src[3] == "familysearch_tree")
    src_id = src[0]
    prow = cur.execute("SELECT person_id, name, first_name, middle_name, maiden_name, married_last_name, suffix, birth_info, death_info, dataset_source, source_page, evidence_level, notes FROM persons WHERE name='Mary Lizzie Conaway'").fetchone()
    np_ = spec["new_person"]
    check("new profile exact (Mary Lizzie Conaway; maiden name empty; married name Conaway; birth abt 1885; death unknown; evidence level 1; dataset familysearch_tree; creation note present)",
          prow is not None and prow[1] == np_["name"] and prow[2] == "Mary" and prow[3] == "Lizzie" and prow[4] == "" and prow[5] == "Conaway"
          and prow[6] is None and prow[7] == "abt 1885" and prow[8] == "unknown" and prow[9] == "familysearch_tree" and prow[10] == "" and prow[11] == 1
          and (prow[12] or "").startswith("[Created by mary-lizzie-conaway-creation package 2026-12-03") and "LVZQ-5V1" in prow[12] and "QGNT-ZNB9" in prow[12])
    new_pid = prow[0]
    evid = spec["new_facts"][0]["citations"][0]["evidence_text"]
    facts_on = cur.execute("SELECT fact_id, fact_type, date_string, place_string, value_string FROM facts WHERE person_id=? ORDER BY fact_id", (new_pid,)).fetchall()
    name_fid = facts_on[0][0] if facts_on else None
    cits_ok = True
    for f in facts_on:
        cits = cur.execute("SELECT source_id, evidence_text FROM citations WHERE fact_id=?", (f[0],)).fetchall()
        if cits != [(src_id, evid)]:
            cits_ok = False
    check("new profile carries exactly the Name and Birth facts, each with one citation to the new source carrying the armed evidence text",
          len(facts_on) == 2 and facts_on[0][1] == "Name" and facts_on[0][4] == "Mary Lizzie Conaway"
          and facts_on[1][1] == "Birth" and facts_on[1][2] == "abt 1885" and cits_ok)
    name_cit = cur.execute("SELECT citation_id FROM citations WHERE fact_id=?", (name_fid,)).fetchone()[0]
    per = cur.execute("SELECT persona_id, source_id, citation_id, name_as_recorded, recorded_text, created_by FROM personas WHERE name_as_recorded='Mary Lizzie Conaway'").fetchone()
    nper = spec["new_persona"]
    check("persona created per the choir convention (created_by names the package; recorded_text JSON carries the Name citation, evidence text, name_from=record)",
          per is not None and per[1] == src_id and per[2] == name_cit and per[5] == "mary-lizzie-conaway-creation package 2026-12-03"
          and json.loads(per[4]) == {"cluster_citation_ids": [name_cit], "evidence_text": evid, "name_from": "record"})
    link = cur.execute("SELECT persona_id, person_id, status, rationale, decided_in FROM person_persona_links WHERE person_id=?", (new_pid,)).fetchone()
    check("persona link accepted with the armed rationale and decided_in",
          link is not None and link[0] == per[0] and link[2] == "accepted" and link[3] == nper["link_rationale"] and link[4] == nper["decided_in"])
    new_rels = cur.execute("SELECT person_a_id, person_b_id, relationship_type, evidence_text, certainty FROM relationships WHERE person_a_id=? OR person_b_id=? ORDER BY relationship_type, person_a_id", (new_pid, new_pid)).fetchall()
    want_rels = sorted([(nr["person_a_id"] if not nr.get("person_a_new") else new_pid,
                         nr["person_b_id"] if not nr.get("person_b_new") else new_pid,
                         nr["relationship_type"], nr["evidence_text"], nr["certainty"]) for nr in spec["new_relationships"]])
    got_rels = sorted([tuple(x) for x in new_rels])
    check("exactly the seven armed relationship rows exist (spouse to 8378; child_of and parent_of for each of 8380, 8379, 10193) with the armed evidence texts and certainty",
          got_rels == want_rels)
    rels_after = cur.execute("SELECT id, person_a_id, person_b_id, relationship_type, evidence_text, certainty FROM relationships ORDER BY id").fetchall()
    kept = [row for row in rels_after if row[0] in (2398, 3255, 3257, 3259, 31685, 31686, 31687)]
    check("the seven pre-existing relationship rows are unchanged and nothing else was added or removed",
          kept == rels_before and len(rels_after) == len(rels_before) + 7)
    gate_ok = True
    for pid_s, fp in mspec["fingerprints"].items():
        if fingerprint(cur, int(pid_s)) != fp:
            gate_ok = False
    check("all eight gated fingerprints unchanged post-apply (subjects and bystanders)", gate_ok)
    reg_path = sdir / "mary_lizzie_conaway_creation_register.json"
    reg = json.loads(reg_path.read_text()) if reg_path.exists() else {}
    check("register records the new source, person, 2 facts, persona, link, 7 relationships, and the certainty and dataset decisions",
          reg.get("new_source", {}).get("source_id") == src_id and reg.get("new_person_id") == new_pid
          and len(reg.get("new_facts", [])) == 2 and len(reg.get("new_relationships", [])) == 7
          and reg.get("new_persona", {}).get("created_by") == "mary-lizzie-conaway-creation package 2026-12-03"
          and "confirmed" in reg.get("certainty_decision", "") and "familysearch_tree" in reg.get("dataset_decision", "")
          and reg.get("post_counts") == post)
    con.close()
    r2 = run_apply(sdir, db)
    check("second run is idempotent (ALREADY APPLIED, exit 0)", r2.returncode == 0 and "ALREADY APPLIED" in r2.stdout)
    # Negative test 1: corrupt a subject fingerprint; apply must abort and change nothing.
    tmp2 = Path(tempfile.mkdtemp(prefix="conaway-harness-neg-"))
    db2 = tmp2 / "mock.db"
    build_mock(db2)
    bad = json.loads(json.dumps(mspec))
    bad["fingerprints"]["8378"] = "0" * 64
    sdir2 = stage(tmp2, bad)
    before = counts_of(db2)
    r3 = run_apply(sdir2, db2)
    after = counts_of(db2)
    check("fingerprint mismatch aborts with no writes", r3.returncode == 1 and "ABORT" in r3.stdout and before == after)
    # Negative test 2: a person already named "Mary Lizzie Conaway" at baseline
    # counts; apply must abort at the name-collision gate with no writes.
    tmp3 = Path(tempfile.mkdtemp(prefix="conaway-harness-neg2-"))
    db3 = tmp3 / "mock.db"
    build_mock(db3, name_collision=True)
    mspec3, base3, post3 = rearm(spec, db3)
    sdir3 = stage(tmp3, mspec3)
    before3 = counts_of(db3)
    r4 = run_apply(sdir3, db3)
    after3 = counts_of(db3)
    check("pre-existing 'Mary Lizzie Conaway' aborts at the name-collision gate with no writes", r4.returncode == 1 and "name collision" in r4.stdout and before3 == after3)
    failed = [n for n, ok in CHECKS if not ok]
    print("HARNESS COMPLETE: " + str(len(CHECKS) - len(failed)) + "/" + str(len(CHECKS)) + " checks passed", flush=True)
    return 1 if failed else 0

if __name__ == "__main__":
    sys.exit(main())
