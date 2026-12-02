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
    "CREATE TABLE persons (person_id INTEGER PRIMARY KEY, name TEXT, first_name TEXT, middle_name TEXT, maiden_name TEXT, married_last_name TEXT, suffix TEXT, birth_info TEXT, death_info TEXT, notes TEXT, dataset_source TEXT, source_page TEXT, evidence_level INTEGER)",
    "CREATE TABLE facts (fact_id INTEGER PRIMARY KEY, person_id INTEGER, fact_type TEXT, date_string TEXT, place_string TEXT, value_string TEXT, place_id INTEGER)",
    "CREATE TABLE citations (citation_id INTEGER PRIMARY KEY, fact_id INTEGER, source_id INTEGER, evidence_text TEXT)",
    "CREATE TABLE relationships (id INTEGER PRIMARY KEY, person_a_id INTEGER, person_b_id INTEGER, relationship_type TEXT, evidence_text TEXT, certainty TEXT)",
    "CREATE TABLE sources (source_id INTEGER PRIMARY KEY, title TEXT, url TEXT, dataset TEXT)",
    "CREATE TABLE person_photos (id INTEGER PRIMARY KEY, person_id INTEGER, photo_id INTEGER, confidence_score REAL, is_primary INTEGER)",
    "CREATE TABLE person_obituaries (id INTEGER PRIMARY KEY, person_id INTEGER, obituary_id INTEGER, role TEXT, confidence_score REAL)",
    "CREATE TABLE personas (persona_id INTEGER PRIMARY KEY, source_id INTEGER, citation_id INTEGER, name_as_recorded TEXT, recorded_text TEXT, created_by TEXT, created_at TEXT)",
    "CREATE TABLE person_persona_links (link_id INTEGER PRIMARY KEY, persona_id INTEGER, person_id INTEGER, status TEXT, rationale TEXT, decided_in TEXT, decided_at TEXT)",
    "CREATE TABLE unified_photo_catalog (photo_id INTEGER PRIMARY KEY, primary_person_id INTEGER)",
    "CREATE TABLE photo_catalog (photo_id INTEGER PRIMARY KEY, primary_person_id INTEGER)",
]
TABLES = ["persons", "facts", "citations", "relationships", "sources", "person_photos", "person_obituaries", "personas", "person_persona_links"]

def build_mock(db):
    con = sqlite3.connect(str(db))
    cur = con.cursor()
    for s in SCHEMA:
        cur.execute(s)
    def person(pid, name, maiden="", married="", notes=""):
        cur.execute("INSERT INTO persons VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)", (pid, name, "", "", maiden, married, None, None, None, notes, "mock", "mock", 3))
    def fact(fid, pid, ftype, cit_ids_sources):
        cur.execute("INSERT INTO facts VALUES (?,?,?,?,?,?,?)", (fid, pid, ftype, None, None, "mock " + str(fid), None))
        for cid, src in cit_ids_sources:
            cur.execute("INSERT INTO citations VALUES (?,?,?,?)", (cid, fid, src, "mock cit " + str(cid)))
    def rel(rid, a, b, t):
        cur.execute("INSERT INTO relationships VALUES (?,?,?,?,?,?)", (rid, a, b, t, "mock", "confirmed"))
    def link(lid, per, pid):
        cur.execute("INSERT INTO personas VALUES (?,?,?,?,?,?,?)", (per, 622, None, "mock", "{}", "harness", "2026-11-30"))
        cur.execute("INSERT INTO person_persona_links VALUES (?,?,?,?,?,?,?)", (lid, per, pid, "accepted", None, "backfill", None))
    for pid in [10503, 10710, 10508, 9722, 10509, 10713, 10512, 10714, 8629]:
        person(pid, "Counterpart " + str(pid))
    cur.execute("INSERT INTO sources VALUES (622,'GEDCOM',NULL,'mock')")
    cur.execute("INSERT INTO sources VALUES (1270,'Vital',NULL,'mock')")
    # Merge 1 mock: survivor 9721, loser 10709
    person(9721, "Maria Elizabeth Morris", maiden="", married="Morris", notes="")
    person(10709, "Maria E Hanzer", maiden="", married="Hanzer", notes="")
    for fid in [9037, 9038, 9039, 25482, 25483, 25484]:
        fact(fid, 9721, "MockType", [(fid + 500000, 622)])
    fact(10095, 10709, "Name", [(10089, 622), (999001, None)])
    fact(10096, 10709, "Birth", [(10090, 622), (34449, 1270)])
    fact(10097, 10709, "Death", [(10091, 622), (34450, 1270)])
    fact(26297, 10709, "Census", [(34451, 622), (34452, 622)])
    fact(26298, 10709, "Social Security Application", [(34453, 622)])
    fact(26299, 10709, "Marriage", [(34454, 1270)])
    rel(2621, 9721, 10503, "spouse")
    rel(31531, 10503, 9721, "spouse")
    rel(31539, 9721, 10508, "parent_of")
    rel(31541, 9721, 10509, "parent_of")
    rel(31543, 9721, 10512, "parent_of")
    rel(1359, 10503, 10709, "spouse")
    rel(1361, 10710, 10709, "child_of")
    rel(1363, 10508, 10709, "child_of")
    rel(1365, 9722, 10709, "child_of")
    rel(1367, 10509, 10709, "child_of")
    rel(1369, 10713, 10709, "child_of")
    rel(1371, 10512, 10709, "child_of")
    rel(1373, 10714, 10709, "child_of")
    rel(31279, 10709, 10710, "parent_of")
    rel(31280, 10709, 10508, "parent_of")
    rel(31281, 10709, 10509, "parent_of")
    rel(31282, 10709, 10713, "parent_of")
    rel(31283, 10709, 10512, "parent_of")
    rel(31284, 10709, 10714, "parent_of")
    link(18211, 18211, 9721)
    for lid in [20298, 20299, 20300, 20301, 20302]:
        link(lid, lid, 10709)
    # Merge 2 mock: survivor 4960, loser 4984
    person(4960, "Robert Nehemiah Davis Sr", maiden="Davis", married="Davis", notes="Ingested from DavisWilliamHenry.htm | Verified via FindAGrave: mock")
    person(4984, "Robert Nehemiah Davis", notes="Ingested from DavisWilliamHenry.htm")
    for fid in [4045, 4179, 4300, 4301, 4302, 4695, 12120, 20995, 20996, 20997, 20998]:
        fact(fid, 4960, "MockType", [(fid + 600000, 622)])
    fact(4322, 4984, "Name", [(4316, 622)])
    fact(21024, 4984, "Birth", [(24502, 1270)])
    fact(21025, 4984, "Census", [(24503, 622), (24504, 622)])
    fact(21026, 4984, "Social Security Application", [(24505, 622)])
    fact(21027, 4984, "Marriage", [(24506, 1270)])
    rel(2175, 4960, 8629, "child_of")
    link(9975, 9975, 4960)
    for lid in [10021, 10022, 10023, 10024, 10025]:
        link(lid, lid, 4984)
    con.commit()
    con.close()

def run_apply(script_dir, db):
    env = dict(os.environ)
    env["SET1_DB"] = str(db)
    return subprocess.run([sys.executable, str(script_dir / "apply_set1_merges.py")], capture_output=True, text=True, env=env)

def main():
    spec = json.loads((HERE / "set1_merges_package.json").read_text())
    tmp = Path(tempfile.mkdtemp(prefix="set1-harness-"))
    sdir = tmp / "fixes" / "set1-merges"
    sdir.mkdir(parents=True)
    shutil.copyfile(str(HERE / "apply_set1_merges.py"), str(sdir / "apply_set1_merges.py"))
    db = tmp / "mock.db"
    build_mock(db)
    con = sqlite3.connect(str(db))
    cur = con.cursor()
    base = {t: cur.execute("SELECT COUNT(*) FROM " + t).fetchone()[0] for t in TABLES}
    mspec = json.loads(json.dumps(spec))
    mspec["baseline"] = base
    post = dict(base)
    post["persons"] = base["persons"] - 2
    post["facts"] = base["facts"] - sum(len(m["facts_delete"]) for m in spec["merges"])
    post["citations"] = base["citations"] - sum(len(m["citations_delete"]) for m in spec["merges"])
    post["relationships"] = base["relationships"] - sum(len(m["relationships_delete"]) for m in spec["merges"])
    mspec["post"] = post
    for m in mspec["merges"]:
        m["survivor_fingerprint"] = fingerprint(cur, m["survivor"])
        m["loser_fingerprint"] = fingerprint(cur, m["loser"])
    mspec["merges"][0]["survivor_relationship_rows_after"] = 15
    mspec["merges"][0]["survivor_persona_links_after"] = 6
    mspec["merges"][1]["survivor_relationship_rows_after"] = 1
    mspec["merges"][1]["survivor_persona_links_after"] = 6
    (sdir / "set1_merges_package.json").write_text(json.dumps(mspec))
    con.close()
    r = run_apply(sdir, db)
    print(r.stdout)
    check("apply exits 0 on mock", r.returncode == 0 and "APPLIED" in r.stdout)
    con = sqlite3.connect(str(db))
    cur = con.cursor()
    got = {t: cur.execute("SELECT COUNT(*) FROM " + t).fetchone()[0] for t in TABLES}
    check("post counts match re-armed spec", got == post)
    check("losers deleted", cur.execute("SELECT COUNT(*) FROM persons WHERE person_id IN (10709, 4984)").fetchone()[0] == 0)
    f1 = sorted(x[0] for x in cur.execute("SELECT fact_id FROM facts WHERE person_id=9721"))
    check("survivor 9721 fact set incl. moved Name fact and NULL-source citation carried", f1 == sorted(spec["merges"][0]["survivor_facts_after"]) and cur.execute("SELECT COUNT(*) FROM citations WHERE citation_id=999001 AND fact_id=10095").fetchone()[0] == 1)
    check("survivor 9721 name fields corrected", cur.execute("SELECT maiden_name, married_last_name FROM persons WHERE person_id=9721").fetchone() == ("Morris", "Hanzer"))
    check("duplicate relationship rows deleted, kept rows re-pointed", cur.execute("SELECT COUNT(*) FROM relationships WHERE person_a_id=10709 OR person_b_id=10709").fetchone()[0] == 0 and cur.execute("SELECT COUNT(*) FROM relationships WHERE person_a_id=9721 OR person_b_id=9721").fetchone()[0] == 15)
    check("persona links re-pointed", cur.execute("SELECT COUNT(*) FROM person_persona_links WHERE person_id=9721").fetchone()[0] == 6 and cur.execute("SELECT COUNT(*) FROM person_persona_links WHERE person_id=4960").fetchone()[0] == 6)
    reg_path = sdir / "set1_merges_register.json"
    reg = json.loads(reg_path.read_text()) if reg_path.exists() else {"merges": []}
    check("register records all deleted facts and citations", sum(len(x["facts_deleted"]) for x in reg["merges"]) == 10 and sum(len(x["citations_deleted"]) for x in reg["merges"]) == 14 and sum(len(x["relationships_deleted"]) for x in reg["merges"]) == 4)
    con.close()
    r2 = run_apply(sdir, db)
    check("second run is idempotent (ALREADY APPLIED, exit 0)", r2.returncode == 0 and "ALREADY APPLIED" in r2.stdout)
    # Negative test: corrupt a fingerprint in a fresh mock and spec copy; apply must abort and change nothing.
    tmp2 = Path(tempfile.mkdtemp(prefix="set1-harness-neg-"))
    sdir2 = tmp2 / "fixes" / "set1-merges"
    sdir2.mkdir(parents=True)
    shutil.copyfile(str(HERE / "apply_set1_merges.py"), str(sdir2 / "apply_set1_merges.py"))
    db2 = tmp2 / "mock.db"
    build_mock(db2)
    bad = json.loads((sdir / "set1_merges_package.json").read_text())
    bad["merges"][0]["loser_fingerprint"] = "0" * 64
    (sdir2 / "set1_merges_package.json").write_text(json.dumps(bad))
    con = sqlite3.connect(str(db2))
    before = {t: con.execute("SELECT COUNT(*) FROM " + t).fetchone()[0] for t in TABLES}
    con.close()
    r3 = run_apply(sdir2, db2)
    con = sqlite3.connect(str(db2))
    after = {t: con.execute("SELECT COUNT(*) FROM " + t).fetchone()[0] for t in TABLES}
    con.close()
    check("fingerprint mismatch aborts with no writes", r3.returncode == 1 and "ABORT" in r3.stdout and before == after)
    failed = [n for n, ok in CHECKS if not ok]
    print("HARNESS COMPLETE: " + str(len(CHECKS) - len(failed)) + "/" + str(len(CHECKS)) + " checks passed", flush=True)
    return 1 if failed else 0

if __name__ == "__main__":
    sys.exit(main())
