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

BRIEFED = {"persons": 3845, "facts": 25907, "citations": 35490, "relationships": 3913, "sources": 2719, "person_photos": 3209, "person_obituaries": 122, "personas": 23476, "person_persona_links": 23476}
# Operations arithmetic: net-zero on every counted table (facts -1 detached
# +1 created; citations -2 detached +1 on fact 8511 +1 on the new fact);
# fact_quality_flags (not a counted table) gains exactly one row.
OPERATIONS_POST = dict(BRIEFED)

LINK = "GEDCOM Family tree linkage"
PARENT = "Davis Family Tree GEDCOM parent-child record"
RELS_9071 = [
    (1108, 8606, 9071, "spouse", "GEDCOM Family @F102@ marriage", "confirmed"),
    (1110, 9073, 9071, "child_of", LINK, "confirmed"),
    (1112, 9075, 9071, "child_of", LINK, "confirmed"),
    (1114, 9077, 9071, "child_of", LINK, "confirmed"),
    (1116, 9072, 9071, "child_of", LINK, "confirmed"),
    (1118, 9074, 9071, "child_of", LINK, "confirmed"),
    (1120, 9076, 9071, "child_of", LINK, "confirmed"),
    (1122, 8382, 9071, "child_of", LINK, "confirmed"),
    (31243, 9071, 9073, "parent_of", PARENT, "confirmed"),
    (31244, 9071, 9075, "parent_of", PARENT, "confirmed"),
    (31245, 9071, 9077, "parent_of", PARENT, "confirmed"),
    (31246, 9071, 9072, "parent_of", PARENT, "confirmed"),
    (31247, 9071, 9074, "parent_of", PARENT, "confirmed"),
    (31248, 9071, 9076, "parent_of", PARENT, "confirmed"),
]

SPEC = json.loads((HERE / "minnie_dickerson_fix.json").read_text())

def build_mock(db, with_flag=False):
    con = sqlite3.connect(str(db))
    cur = con.cursor()
    for s in SCHEMA:
        cur.execute(s)
    def person_from_gate(pid, gate):
        cur.execute("INSERT INTO persons VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (pid, gate["name"], gate["first_name"], gate["middle_name"], gate["maiden_name"],
                     gate["married_last_name"], gate["suffix"], gate["birth_info"], gate["death_info"],
                     gate["notes"], gate["dataset_source"], gate["source_page"], gate["evidence_level"]))
    def bare(pid, nm):
        cur.execute("INSERT INTO persons VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (pid, nm, "", "", "", "", None, None, None, "", "mock", "mock", 3))
    def fact(fid, pid, ftype, date, place, value, cits):
        cur.execute("INSERT INTO facts VALUES (?,?,?,?,?,?,?)", (fid, pid, ftype, date, place, value, None))
        for cid, src, ev in cits:
            cur.execute("INSERT INTO citations VALUES (?,?,?,?)", (cid, fid, src, ev))
    for sid in [622, 853, 856, 1270, 1271, 1275]:
        cur.execute("INSERT INTO sources VALUES (?, 'mock source', NULL, 'mock')", (sid,))
    # Gated profiles: person rows taken from the shipped spec's gates, which
    # were parsed mechanically from the arming audit output.
    person_from_gate(9071, SPEC["subject_person_gate"])
    for pid_s, gate in SPEC["bystander_person_gates"].items():
        person_from_gate(int(pid_s), gate)
    # Bare relationship endpoints (9071's children).
    for pid, nm in [(9073, "Charles Dickerson"), (9075, "John Dickerson"), (9077, "Rachel Dickerson"),
                    (9072, "Jane Dickerson"), (9074, "William Dickerson"), (9076, "George Dickerson")]:
        bare(pid, nm)
    # 9071: the exact audited fact layer (reproduces the shipped fingerprint).
    fact(8510, 9071, "Name", None, None, "Minnie Dickerson", [(8504, 622, None)])
    fact(8511, 9071, "Birth", "abt 1784", None, None, [(8505, 622, None), (31756, 1271, "Civil & Vital Birth Registration; Official vital return recording Minnie Dickerson, born abt 1784.")])
    fact(8512, 9071, "Death", "unknown", None, None, [(8506, 622, None), (31757, 1270, "Bureau of Vital Statistics, Certificate and Return of Death; Official vital registration recording Minnie Dickerson, deceased unknown.")])
    fact(25087, 9071, "Census", "1790", "Delaware / Delmarva Peninsula", "Enumerated in 1790 US Federal Census", [(31758, 1275, "1790 United States Federal Census Schedule; Population schedule enumeration record for Minnie Dickerson in Delmarva."), (31759, 853, "1850 United States Federal Census Schedule; Population schedule enumeration record for Minnie Dickerson in Delmarva.")])
    fact(25088, 9071, "Marriage", None, "Delaware", "Marriage record documented for Minnie Dickerson", [(31760, 1270, "Delaware County Marriage Records, Bonds and Licenses; Marriage record on file for Minnie Dickerson.")])
    if with_flag:
        cur.execute("INSERT INTO fact_quality_flags VALUES (?,?,?,?)", (25088, "generic_unverified", "pre-existing mock flag", "2026-11-30"))
    # Gated bystanders: one Name fact each (their full live fact layers were
    # not printed by the audit, so their fingerprints are re-armed from this
    # mock; the shipped spec keeps the live values).
    fact(860601, 8606, "Name", None, None, "Richard Dickerson", [(8606011, 622, None)])
    fact(838201, 8382, "Name", None, None, "Mary Elizabeth Dickerson", [(8382011, 622, None)])
    for r in RELS_9071:
        cur.execute("INSERT INTO relationships VALUES (?,?,?,?,?,?)", r)
    # 9071's five accepted persona links (audit dump 4).
    for lid, src in [(17269, 622), (17270, 853), (17271, 1270), (17272, 1271), (17273, 1275)]:
        cur.execute("INSERT INTO personas VALUES (?,?,?,?,?,?,?)", (lid, src, None, "Minnie Dickerson", "{}", "backfill", "2026-11-30"))
        cur.execute("INSERT INTO person_persona_links VALUES (?,?,?,?,?,?,?)", (lid, lid, 9071, "accepted", None, "backfill", None))
    con.commit()
    con.close()

def run_apply(script_dir, db):
    env = dict(os.environ)
    env["MINNIE_DICKERSON_FIX_DB"] = str(db)
    return subprocess.run([sys.executable, str(script_dir / "apply_minnie_dickerson_fix.py")], capture_output=True, text=True, env=env)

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
    mspec["post"] = post
    for pid_s in mspec["fingerprints"]:
        mspec["fingerprints"][pid_s] = fingerprint(cur, int(pid_s))
    con.close()
    return mspec, base, post

def stage(tmp, spec_obj):
    sdir = tmp / "fixes" / "minnie-dickerson-fix"
    sdir.mkdir(parents=True)
    shutil.copyfile(str(HERE / "apply_minnie_dickerson_fix.py"), str(sdir / "apply_minnie_dickerson_fix.py"))
    (sdir / "minnie_dickerson_fix.json").write_text(json.dumps(spec_obj))
    return sdir

def counts_of(db):
    con = sqlite3.connect(str(db))
    got = {t: con.execute("SELECT COUNT(*) FROM " + t).fetchone()[0] for t in TABLES}
    con.close()
    return got

def main():
    spec = SPEC
    check("shipped spec baseline matches the briefed live counts", spec["baseline"] == BRIEFED)
    check("shipped spec post-state is net-zero on every counted table (baseline == post)", spec["post"] == OPERATIONS_POST and spec["post"] == spec["baseline"])
    check("shipped spec arms the briefed sets (9071: 14 relationship rows, 5 persona links, detach 25087, flag 25088)",
          spec["relationship_gate_9071"] == [1108, 1110, 1112, 1114, 1116, 1118, 1120, 1122, 31243, 31244, 31245, 31246, 31247, 31248]
          and spec["persona_links_untouched"]["9071"] == [17269, 17270, 17271, 17272, 17273]
          and [d["fact_id"] for d in spec["facts_detach"]] == [25087]
          and spec["quality_flag_insert"]["fact_id"] == 25088 and spec["quality_flag_insert"]["flag"] == "generic_unverified")
    tmp = Path(tempfile.mkdtemp(prefix="minnie-harness-"))
    db = tmp / "mock.db"
    build_mock(db)
    con = sqlite3.connect(str(db))
    cur = con.cursor()
    check("mock 9071 fingerprint equals the shipped (live-armed) fingerprint", fingerprint(cur, 9071) == spec["fingerprints"]["9071"])
    flags_before = cur.execute("SELECT COUNT(*) FROM fact_quality_flags").fetchone()[0]
    rels_before = cur.execute("SELECT id, person_a_id, person_b_id, relationship_type, evidence_text, certainty FROM relationships ORDER BY id").fetchall()
    con.close()
    mspec, base, post = rearm(spec, db)
    sdir = stage(tmp, mspec)
    r = run_apply(sdir, db)
    print(r.stdout)
    check("apply exits 0 on mock and reports fact_quality_flags delta +1", r.returncode == 0 and "APPLIED" in r.stdout and "fact_quality_flags delta: +1" in r.stdout)
    con = sqlite3.connect(str(db))
    cur = con.cursor()
    got = {t: cur.execute("SELECT COUNT(*) FROM " + t).fetchone()[0] for t in TABLES}
    check("post counts match re-armed spec (net-zero)", got == post)
    srow = cur.execute("SELECT birth_info, death_info, name, dataset_source, source_page, evidence_level, notes FROM persons WHERE person_id=9071").fetchone()
    check("9071 corrected exactly (birth_info abt 1826; all other person fields unchanged; correction note is the notes)",
          srow[0] == "abt 1826" and srow[1] == "unknown" and srow[2] == "Minnie Dickerson"
          and srow[3] == "davis_family_gedcom" and srow[4] == "Davis Family Tree.ged" and srow[5] == 3
          and (srow[6] or "").startswith("[Birth-year correction, minnie-dickerson-fix package 2026-12-03")
          and "age 54" in srow[6] and "1790" in srow[6])
    f8511 = cur.execute("SELECT fact_type, date_string, place_string, value_string FROM facts WHERE fact_id=8511").fetchone()
    c8511 = cur.execute("SELECT citation_id, source_id, evidence_text FROM citations WHERE fact_id=8511 ORDER BY citation_id").fetchall()
    census_text = spec["fact_edits"][0]["add_citations"][0]["evidence_text"]
    check("fact 8511 (Birth) date corrected to abt 1826; citations 8505 and 31756 kept, 31756 carrying the SUPERSEDED marker, plus the new 1880 census citation from source 856",
          f8511 == ("Birth", "abt 1826", None, None) and [c[0] for c in c8511[:2]] == [8505, 31756]
          and c8511[1][2] == "Civil & Vital Birth Registration; Official vital return recording Minnie Dickerson, born abt 1784." + spec["fact_edits"][0]["mark_superseded"][0]["append"]
          and len(c8511) == 3 and c8511[2][1] == 856 and c8511[2][2] == census_text)
    nf = spec["new_facts"][0]
    nrow = cur.execute("SELECT fact_id FROM facts WHERE person_id=9071 AND fact_type='Census' AND date_string='1880' AND place_string=? AND value_string=?",
                       (nf["place_string"], nf["value_string"])).fetchone()
    ncits = cur.execute("SELECT source_id, evidence_text FROM citations WHERE fact_id=?", (nrow[0],)).fetchall() if nrow else []
    check("new Census 1880 fact present with the armed place/value and one citation from source 856 with the armed text",
          nrow is not None and ncits == [(856, census_text)])
    check("detached fact 25087 and citations 31758/31759 are gone",
          cur.execute("SELECT COUNT(*) FROM facts WHERE fact_id=25087").fetchone()[0] == 0
          and cur.execute("SELECT COUNT(*) FROM citations WHERE citation_id IN (31758, 31759)").fetchone()[0] == 0)
    frow = cur.execute("SELECT flag, note FROM fact_quality_flags WHERE fact_id=25088").fetchone()
    check("fact 25088 carries exactly the armed generic_unverified flag, and the flags table grew by one",
          frow == (spec["quality_flag_insert"]["flag"], spec["quality_flag_insert"]["note"])
          and cur.execute("SELECT COUNT(*) FROM fact_quality_flags").fetchone()[0] == flags_before + 1)
    check("untouched facts 8510 and 8512 unchanged with their citations",
          cur.execute("SELECT date_string, value_string FROM facts WHERE fact_id=8510").fetchone() == (None, "Minnie Dickerson")
          and cur.execute("SELECT date_string FROM facts WHERE fact_id=8512").fetchone()[0] == "unknown"
          and cur.execute("SELECT COUNT(*) FROM citations WHERE fact_id IN (8510, 8512)").fetchone()[0] == 3)
    rels_after = cur.execute("SELECT id, person_a_id, person_b_id, relationship_type, evidence_text, certainty FROM relationships ORDER BY id").fetchall()
    check("relationship table completely unchanged (all 14 rows on 9071 intact)", rels_after == rels_before)
    links = sorted(x[0] for x in cur.execute("SELECT link_id FROM person_persona_links WHERE person_id=9071"))
    check("9071's five persona links unchanged", links == [17269, 17270, 17271, 17272, 17273])
    by_ok = True
    for pid_s, fp in mspec["fingerprints"].items():
        if int(pid_s) == 9071:
            continue
        if fingerprint(cur, int(pid_s)) != fp:
            by_ok = False
    check("bystander fingerprints unchanged post-apply (8606, 8382)", by_ok)
    reg_path = sdir / "minnie_dickerson_fix_register.json"
    reg = json.loads(reg_path.read_text()) if reg_path.exists() else {}
    det = reg.get("detached_facts", [])
    check("register records the detached 1790 census fact with both citations and reason, the flag insert, the superseded citation, 1 new fact, 1 added citation",
          len(det) == 1 and det[0]["fact"]["fact_id"] == 25087
          and sorted(c["citation_id"] for c in det[0]["citations"]) == [31758, 31759] and bool(det[0].get("reason"))
          and reg.get("quality_flag_inserted", {}).get("flag") == "generic_unverified"
          and len(reg.get("superseded_citations", [])) == 1 and reg["superseded_citations"][0]["citation_id"] == 31756
          and len(reg.get("new_facts", [])) == 1 and len(reg.get("added_citations", [])) == 1
          and reg.get("post_counts") == post and reg.get("post_flag_count") == reg.get("pre_flag_count", -9) + 1)
    con.close()
    r2 = run_apply(sdir, db)
    check("second run is idempotent (ALREADY APPLIED, exit 0)", r2.returncode == 0 and "ALREADY APPLIED" in r2.stdout)
    # Negative test 1: a pre-existing flag row on fact 25088 at baseline
    # counts must stop the apply with no writes (operation 5's stop rule).
    tmpf = Path(tempfile.mkdtemp(prefix="minnie-harness-flag-"))
    dbf = tmpf / "mock.db"
    build_mock(dbf, with_flag=True)
    mspecf, basef, postf = rearm(spec, dbf)
    sdirf = stage(tmpf, mspecf)
    beforef = counts_of(dbf)
    rf = run_apply(sdirf, dbf)
    afterf = counts_of(dbf)
    check("pre-existing flag on 25088 aborts with no writes", rf.returncode == 1 and "already carries a fact_quality_flags row" in rf.stdout and beforef == afterf)
    # Negative test 2: corrupt the subject fingerprint; apply must abort and change nothing.
    tmp2 = Path(tempfile.mkdtemp(prefix="minnie-harness-neg-"))
    db2 = tmp2 / "mock.db"
    build_mock(db2)
    bad = json.loads(json.dumps(mspec))
    bad["fingerprints"]["9071"] = "0" * 64
    sdir2 = stage(tmp2, bad)
    before = counts_of(db2)
    r3 = run_apply(sdir2, db2)
    after = counts_of(db2)
    check("fingerprint mismatch aborts with no writes", r3.returncode == 1 and "ABORT" in r3.stdout and before == after)
    failed = [n for n, ok in CHECKS if not ok]
    print("HARNESS COMPLETE: " + str(len(CHECKS) - len(failed)) + "/" + str(len(CHECKS)) + " checks passed", flush=True)
    return 1 if failed else 0

if __name__ == "__main__":
    sys.exit(main())
