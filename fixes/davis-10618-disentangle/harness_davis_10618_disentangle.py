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

BIRTH_T = "Civil & Vital Birth Registration; Official vital return recording William H Davis, born abt 1768."
DEATH_T = "Bureau of Vital Statistics, Certificate and Return of Death; Official vital registration recording William H Davis, deceased unknown."
C1790 = "1790 United States Federal Census Schedule; Population schedule enumeration record for William H Davis in Delmarva."
C1840 = "1840 United States Federal Census Schedule; Population schedule enumeration record for William H Davis in Delmarva."
MARR_T = "Delaware County Marriage Records, Bonds and Licenses; Marriage record on file for William H Davis."

BRIEFED_BASELINE = {"persons": 3844, "facts": 25904, "citations": 35489, "relationships": 3917, "sources": 2716, "person_photos": 3209, "person_obituaries": 122, "personas": 23475, "person_persona_links": 23475}
BRIEFED_POST = {"persons": 3845, "facts": 25901, "citations": 35485, "relationships": 3917, "sources": 2716, "person_photos": 3209, "person_obituaries": 122, "personas": 23476, "person_persona_links": 23476}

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
    def rel(rid, a, b, t, ev, cert="confirmed"):
        cur.execute("INSERT INTO relationships VALUES (?,?,?,?,?,?)", (rid, a, b, t, ev, cert))
    for sid in [286, 297, 311, 622, 855, 857, 1270, 1271, 1275, 1277, 1280, 1281, 1843, 1893]:
        cur.execute("INSERT INTO sources VALUES (?, 'mock source', NULL, 'mock')", (sid,))
    # Relationship endpoints on 10618.
    person(10136, "Lillie Roma Wright")
    person(10815, "Charles Morris Charlie Davis")
    person(10620, "Annie C Davis")
    person(11132, "Nancy J Carmean")
    person(8891, "George F. Davis")
    person(8892, "William A Davis" if name_collision else "Sarah J Davis")
    # 10618 William H Davis: exact audited live values (three triples + census + marriage).
    person(10618, "William H Davis", first="William", middle="H", maiden="Gusie", married="Davis", suffix=None,
           birth="abt 1768", death="unknown", notes="", dataset="davis_family_gedcom", page="Davis Family Tree.ged", level=3)
    fact(8200, 10618, "Name", None, None, "William H. Davis", [(8194, 622, None)])
    fact(8201, 10618, "Birth", "abt 1768", None, None, [(8195, 622, None), (34236, 1271, BIRTH_T)])
    fact(8202, 10618, "Death", "unknown", None, None, [(8196, 622, None), (34237, 1270, DEATH_T)])
    fact(8591, 10618, "Name", None, None, "William A Davis", [(8585, 622, None)])
    fact(8592, 10618, "Birth", "abt 1768", None, None, [(8586, 622, None), (37701, 1271, BIRTH_T)])
    fact(8593, 10618, "Death", "unknown", None, None, [(8587, 622, None)])
    fact(9984, 10618, "Name", None, None, "William H Davis", [(9978, 622, None)])
    fact(9985, 10618, "Birth", "abt 1768", None, None, [(9979, 622, None), (37702, 1271, BIRTH_T)])
    fact(9986, 10618, "Death", "unknown", None, None, [(9980, 622, None)])
    fact(26196, 10618, "Census", "1790", "Delaware / Delmarva Peninsula", "Enumerated in 1790 US Federal Census", [(34238, 1275, C1790), (34239, 1280, C1840)])
    fact(26197, 10618, "Marriage", None, "Delaware", "Marriage record documented for William H Davis", [(34240, 1270, MARR_T)])
    rel(3768, 10136, 10618, "spouse", "GEDCOM Family @F448@ marriage")
    rel(3923, 10618, 10815, "child_of", "GEDCOM Family tree linkage")
    rel(3957, 10620, 10618, "child_of", "GEDCOM Family tree linkage")
    rel(31856, 10618, 11132, "spouse", "Davis Family Tree GEDCOM family marriage record")
    rel(31857, 10618, 8891, "parent_of", "Davis Family Tree GEDCOM parent-child record")
    rel(31858, 10618, 8892, "parent_of", "Davis Family Tree GEDCOM parent-child record")
    rel(31859, 10618, 10620, "parent_of", "Davis Family Tree GEDCOM parent-child record")
    # Photos 688 (primary) and 690 stay on 10618, untouched.
    cur.execute("INSERT INTO person_photos VALUES (204879, 10618, 688, 1.0, 1)")
    cur.execute("INSERT INTO person_photos VALUES (206203, 10618, 690, 1.0, 0)")
    # 10618's five accepted persona links (William H name forms) stay.
    for lid, src, nm in [(20068, 622, "William H. Davis"), (20069, 1270, "William H Davis"), (20070, 1271, "William H Davis"), (20071, 1275, "William H Davis"), (20072, 1280, "William H Davis")]:
        cur.execute("INSERT INTO personas VALUES (?,?,?,?,?,?,?)", (lid, src, None, nm, "{}", "backfill", "2026-11-30"))
        cur.execute("INSERT INTO person_persona_links VALUES (?,?,?,?,?,?,?)", (lid, lid, 10618, "accepted", None, "backfill", None))
    # Bystander 4997 William Henry Davis (with a NULL-source filler citation on fact 4282).
    person(4997, "William Henry Davis", first=".", middle="William Henry", maiden="", married="Davis", birth="abt 1768", death="unknown", dataset="mitsawokett_delaware", page="DavisWilliamHenry.htm")
    fact(4282, 4997, "Name", None, None, "William Henry Davis", [(4276, 297, None), (990001, None, "mock null-source citation")])
    fact(4283, 4997, "Birth", "abt 1768", None, None, [(4277, 297, None)])
    fact(4284, 4997, "Death", "unknown", None, None, [(4278, 297, None)])
    fact(4331, 4997, "Name", None, None, ". William Henry Davis", [(4325, 297, None)])
    fact(4332, 4997, "Birth", "abt 1768", None, None, [(4326, 297, None)])
    fact(4333, 4997, "Death", "unknown", None, None, [(4327, 297, None)])
    fact(21036, 4997, "Census", "1790", "Delaware / Delmarva Peninsula", "Enumerated in 1790 US Federal Census", [(24519, 1275, "mock cit")])
    fact(21037, 4997, "Marriage", None, "Delaware", "Marriage record documented for William Henry Davis", [(24521, 1270, "mock cit")])
    # Bystander 4867 William Henry Davis Jr (1900-1973).
    person(4867, "William Henry Davis Jr", first="William", middle="Henry", maiden="Davis", married="Davis", suffix="Jr", birth="1900", death="1973 (aged 72–73)", dataset="mitsawokett_delaware", page="DavisMichael.htm")
    fact(4195, 4867, "Name", None, None, "William Henry Davis Jr.", [(4189, 286, None)])
    fact(4196, 4867, "Birth", "1900", None, None, [(4190, 286, None)])
    fact(4197, 4867, "Death", "1973 (aged 72–73)", None, None, [(4191, 286, None)])
    fact(4288, 4867, "Name", None, None, "William H. Davis Jr.", [(4282, 297, None)])
    fact(4289, 4867, "Birth", "1900", None, None, [(4283, 297, None)])
    fact(4290, 4867, "Death", "1973 (aged 72–73)", None, None, [(4284, 297, None)])
    fact(20875, 4867, "Burial", "1973 (aged 72–73)", "Delmarva", "Interred in Delmarva cemetery (Find a Grave #197637421)", [(24255, 1843, "mock cit")])
    fact(20876, 4867, "Census", "1900", "Delaware / Delmarva Peninsula", "Enumerated in 1900 US Federal Census", [(24256, 857, "mock cit")])
    fact(20877, 4867, "Social Security Application", "1900", "United States", "Social Security Account Application (Form SS-5) on file for William Henry Davis Jr", [(24258, 1281, "mock cit")])
    fact(20878, 4867, "Marriage", None, "Delaware", "Marriage record documented for William Henry Davis Jr", [(24259, 1270, "mock cit")])
    # Bystander 5265 William Henry Davis Jr. (d. 1878).
    person(5265, "William Henry Davis Jr.", first="William", middle="Henry", maiden="Davis", married="Davis Jr.", suffix="Jr", birth="unknown", death="1878", dataset="mitsawokett_delaware", page="DavisWHenry&Janet.htm")
    fact(4570, 5265, "Name", None, None, "W.H. Davis Jr.;", [(4564, 311, None)])
    fact(4571, 5265, "Birth", "unknown", None, None, [(4565, 311, None)])
    fact(4572, 5265, "Death", "1878", None, None, [(4566, 311, None)])
    fact(21367, 5265, "Burial", "1878", "Delmarva", "Interred in Delmarva cemetery (Find a Grave #125784239)", [(25042, 1893, "mock cit")])
    fact(21368, 5265, "Census", "1810", "Delaware / Delmarva Peninsula", "Enumerated in 1810 US Federal Census", [(25043, 1277, "mock cit")])
    fact(21369, 5265, "Marriage", None, "Delaware", "Marriage record documented for William Henry Davis Jr.", [(25045, 1270, "mock cit")])
    con.commit()
    con.close()

def run_apply(script_dir, db):
    env = dict(os.environ)
    env["DAVIS10618_DB"] = str(db)
    return subprocess.run([sys.executable, str(script_dir / "apply_davis_10618_disentangle.py")], capture_output=True, text=True, env=env)

def rearm(spec, db):
    con = sqlite3.connect(str(db))
    cur = con.cursor()
    base = {t: cur.execute("SELECT COUNT(*) FROM " + t).fetchone()[0] for t in TABLES}
    mspec = json.loads(json.dumps(spec))
    mspec["baseline"] = base
    post = dict(base)
    post["persons"] = base["persons"] + 1
    post["facts"] = base["facts"] - len(spec["facts_detach"])
    post["citations"] = base["citations"] - sum(len(d["citation_ids"]) for d in spec["facts_detach"])
    post["personas"] = base["personas"] + 1
    post["person_persona_links"] = base["person_persona_links"] + 1
    mspec["post"] = post
    for pid_s in mspec["fingerprints"]:
        mspec["fingerprints"][pid_s] = fingerprint(cur, int(pid_s))
    con.close()
    return mspec, base, post

def main():
    spec = json.loads((HERE / "davis_10618_disentangle_package.json").read_text())
    check("shipped spec baseline matches the briefed live counts", spec["baseline"] == BRIEFED_BASELINE)
    check("shipped spec post-state matches the briefed post counts", spec["post"] == BRIEFED_POST)
    tmp = Path(tempfile.mkdtemp(prefix="davis10618-harness-"))
    sdir = tmp / "fixes" / "davis-10618-disentangle"
    sdir.mkdir(parents=True)
    shutil.copyfile(str(HERE / "apply_davis_10618_disentangle.py"), str(sdir / "apply_davis_10618_disentangle.py"))
    db = tmp / "mock.db"
    build_mock(db)
    con = sqlite3.connect(str(db))
    cur = con.cursor()
    check("mock 10618 fingerprint equals the shipped (live-armed) fingerprint", fingerprint(cur, 10618) == spec["fingerprints"]["10618"])
    con.close()
    mspec, base, post = rearm(spec, db)
    (sdir / "davis_10618_disentangle_package.json").write_text(json.dumps(mspec))
    r = run_apply(sdir, db)
    print(r.stdout)
    check("apply exits 0 on mock", r.returncode == 0 and "APPLIED" in r.stdout)
    con = sqlite3.connect(str(db))
    cur = con.cursor()
    got = {t: cur.execute("SELECT COUNT(*) FROM " + t).fetchone()[0] for t in TABLES}
    check("post counts match re-armed spec", got == post)
    new_row = cur.execute("SELECT person_id FROM persons WHERE name='William A Davis'").fetchone()
    new_id = new_row[0] if new_row else None
    check("new profile created for William A Davis", new_id is not None)
    f10618 = sorted(x[0] for x in cur.execute("SELECT fact_id FROM facts WHERE person_id=10618"))
    fnew = sorted(x[0] for x in cur.execute("SELECT fact_id FROM facts WHERE person_id=?", (new_id,))) if new_id else []
    check("10618 keeps exactly the triple-1 + census + marriage facts; new profile carries the A triple", f10618 == [8200, 8201, 8202, 26196, 26197] and fnew == [8591, 8592, 8593])
    check("detached duplicate triple and its citations are gone", cur.execute("SELECT COUNT(*) FROM facts WHERE fact_id IN (9984, 9985, 9986)").fetchone()[0] == 0 and cur.execute("SELECT COUNT(*) FROM citations WHERE citation_id IN (9978, 9979, 37702, 9980)").fetchone()[0] == 0)
    cit_ok = all(sorted(x[0] for x in cur.execute("SELECT citation_id FROM citations WHERE fact_id=?", (int(fid),))) == sorted(want) for fid, want in spec["after"]["fact_citations"].items())
    check("citation sets exact on kept and moved facts", cit_ok)
    prow = cur.execute("SELECT first_name, middle_name, maiden_name, married_last_name, suffix, birth_info, death_info, dataset_source, source_page, evidence_level, notes FROM persons WHERE person_id=?", (new_id,)).fetchone() if new_id else None
    check("new profile fields armed exactly (William / A / Davis, abt 1768, unknown, level 1, split notes)", prow is not None and prow[0] == "William" and prow[1] == "A" and prow[2] == "" and prow[3] == "Davis" and prow[4] is None and prow[5] == "abt 1768" and prow[6] == "unknown" and prow[7] == "davis_family_gedcom" and prow[8] == "Davis Family Tree.ged" and prow[9] == 1 and prow[10].startswith("[Created by split package 2026-12-02 from profile 10618.]") and "mis-initialed rendering of William H Davis is unproven" in prow[10])
    rels10618 = sorted(x[0] for x in cur.execute("SELECT id FROM relationships WHERE person_a_id=10618 OR person_b_id=10618"))
    relsnew = cur.execute("SELECT COUNT(*) FROM relationships WHERE person_a_id=? OR person_b_id=?", (new_id, new_id)).fetchone()[0] if new_id else -1
    check("10618's seven relationship rows unchanged; new profile has none", rels10618 == [3768, 3923, 3957, 31856, 31857, 31858, 31859] and relsnew == 0)
    photos = cur.execute("SELECT id, person_id, photo_id, is_primary FROM person_photos WHERE person_id=10618 ORDER BY id").fetchall()
    check("photo rows 204879/206203 untouched (688 primary, 690 on 10618)", photos == [(204879, 10618, 688, 1), (206203, 10618, 690, 0)])
    links10618 = sorted(x[0] for x in cur.execute("SELECT link_id FROM person_persona_links WHERE person_id=10618"))
    per = cur.execute("SELECT persona_id, source_id, citation_id, name_as_recorded, recorded_text FROM personas WHERE name_as_recorded='William A Davis'").fetchall()
    link_ok = False
    if len(per) == 1 and new_id:
        pid_new = per[0][0]
        lrows = cur.execute("SELECT persona_id, person_id, status FROM person_persona_links WHERE persona_id=?", (pid_new,)).fetchall()
        link_ok = lrows == [(pid_new, new_id, "accepted")]
    rec_ok = len(per) == 1 and per[0][1] == 622 and per[0][2] == 8585 and json.loads(per[0][4]) == {"cluster_citation_ids": [8585, 8586, 8587, 37701], "evidence_text": None, "name_from": "record"}
    check("10618's five persona links unchanged; exactly one new persona (source 622, citation 8585) with the recorded_text pattern and one accepted link", links10618 == [20068, 20069, 20070, 20071, 20072] and rec_ok and link_ok)
    srow = cur.execute("SELECT maiden_name, notes FROM persons WHERE person_id=10618").fetchone()
    check("10618 note appended; 'Gusie' maiden_name artifact unchanged", srow[0] == "Gusie" and "10618 disentangle package 2026-12-02" in (srow[1] or ""))
    check("NULL-source filler citation survives on bystander fact 4282", cur.execute("SELECT COUNT(*) FROM citations WHERE citation_id=990001 AND fact_id=4282 AND source_id IS NULL").fetchone()[0] == 1)
    check("bystander fingerprints unchanged by the apply", all(fingerprint(cur, int(pid_s)) == mspec["fingerprints"][pid_s] for pid_s in ("4997", "4867", "5265")))
    reg_path = sdir / "davis_10618_disentangle_register.json"
    reg = json.loads(reg_path.read_text()) if reg_path.exists() else {}
    det = reg.get("detached_facts", [])
    mov = reg.get("facts_moved", [])
    check("register records 3 detached facts with citations in full, 3 moved facts, the new person, persona and link", sorted(d["fact"]["fact_id"] for d in det) == [9984, 9985, 9986] and sorted(c["citation_id"] for d in det for c in d["citations"]) == [9978, 9979, 9980, 37702] and sorted(m["fact"]["fact_id"] for m in mov) == [8591, 8592, 8593] and reg.get("new_person_id") == new_id and reg.get("new_persona", {}).get("citation_id") == 8585 and reg.get("new_persona_link", {}).get("person_id") == new_id and reg.get("post_counts") == post)
    con.close()
    r2 = run_apply(sdir, db)
    check("second run is idempotent (ALREADY APPLIED, exit 0)", r2.returncode == 0 and "ALREADY APPLIED" in r2.stdout)
    # Negative test 1: corrupt the subject fingerprint; apply must abort and change nothing.
    tmp2 = Path(tempfile.mkdtemp(prefix="davis10618-harness-neg-"))
    sdir2 = tmp2 / "fixes" / "davis-10618-disentangle"
    sdir2.mkdir(parents=True)
    shutil.copyfile(str(HERE / "apply_davis_10618_disentangle.py"), str(sdir2 / "apply_davis_10618_disentangle.py"))
    db2 = tmp2 / "mock.db"
    build_mock(db2)
    bad = json.loads((sdir / "davis_10618_disentangle_package.json").read_text())
    bad["fingerprints"]["10618"] = "0" * 64
    (sdir2 / "davis_10618_disentangle_package.json").write_text(json.dumps(bad))
    con = sqlite3.connect(str(db2))
    before = {t: con.execute("SELECT COUNT(*) FROM " + t).fetchone()[0] for t in TABLES}
    con.close()
    r3 = run_apply(sdir2, db2)
    con = sqlite3.connect(str(db2))
    after = {t: con.execute("SELECT COUNT(*) FROM " + t).fetchone()[0] for t in TABLES}
    con.close()
    check("fingerprint mismatch aborts with no writes", r3.returncode == 1 and "ABORT" in r3.stdout and before == after)
    # Negative test 2: a person already named "William A Davis" at baseline counts; apply must abort at the name-collision gate with no writes.
    tmp3 = Path(tempfile.mkdtemp(prefix="davis10618-harness-neg2-"))
    sdir3 = tmp3 / "fixes" / "davis-10618-disentangle"
    sdir3.mkdir(parents=True)
    shutil.copyfile(str(HERE / "apply_davis_10618_disentangle.py"), str(sdir3 / "apply_davis_10618_disentangle.py"))
    db3 = tmp3 / "mock.db"
    build_mock(db3, name_collision=True)
    shutil.copyfile(str(sdir / "davis_10618_disentangle_package.json"), str(sdir3 / "davis_10618_disentangle_package.json"))
    con = sqlite3.connect(str(db3))
    before3 = {t: con.execute("SELECT COUNT(*) FROM " + t).fetchone()[0] for t in TABLES}
    con.close()
    r4 = run_apply(sdir3, db3)
    con = sqlite3.connect(str(db3))
    after3 = {t: con.execute("SELECT COUNT(*) FROM " + t).fetchone()[0] for t in TABLES}
    con.close()
    check("pre-existing 'William A Davis' aborts at the name-collision gate with no writes", r4.returncode == 1 and "name collision" in r4.stdout and before3 == after3)
    failed = [n for n, ok in CHECKS if not ok]
    print("HARNESS COMPLETE: " + str(len(CHECKS) - len(failed)) + "/" + str(len(CHECKS)) + " checks passed", flush=True)
    return 1 if failed else 0

if __name__ == "__main__":
    sys.exit(main())
