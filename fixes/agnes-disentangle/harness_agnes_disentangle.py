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
    def rel(rid, a, b, t, cert="confirmed"):
        cur.execute("INSERT INTO relationships VALUES (?,?,?,?,?,?)", (rid, a, b, t, "mock", cert))
    def link(lid, per, pid):
        cur.execute("INSERT INTO personas VALUES (?,?,?,?,?,?,?)", (per, 622, None, "mock", "{}", "harness", "2026-12-02"))
        cur.execute("INSERT INTO person_persona_links VALUES (?,?,?,?,?,?,?)", (lid, per, pid, "accepted", None, "backfill", None))
    for sid in [622, 71, 137, 859, 861, 862, 1270, 1271, 1275, 1280, 1281]:
        cur.execute("INSERT INTO sources VALUES (?, 'mock source', NULL, 'mock')", (sid,))
    for pid, nm in [(10546, "Edward I Harmon"), (9982, "Robert Emanuel Harmon"), (439, "William Jackson"), (9564, "Robert Jackson"), (9965, "Betty Bernice Jackson"), (10727, "Robert Winston Jackson"), (9374, "Samuel Benson Jackson Jr"), (10728, "George Bendell Jackson"), (10729, "Blenda A. Jackson"), (10730, "Bruce L. Jackson"), (9963, "Arabella B. Wright"), (12019, "William Edward Jackson Sr"), (12048, "Horace E. Wright")]:
        person(pid, nm)
    # 9964 Agnes Beatrice Wright: fields swapped (maiden "", married "Wright")
    person(9964, "Agnes Beatrice Wright", maiden="", married="Wright", notes="[Horace Wright package 2026-11-29] mock notes")
    fact(9322, 9964, "Name", [(9316, 622), (990001, None)])
    fact(9323, 9964, "Birth", [(9317, 622), (33130, 1270)])
    fact(9324, 9964, "Death", [(9318, 622), (33131, 1270)])
    fact(25705, 9964, "Census", [(33132, 859), (33133, 862)])
    fact(25706, 9964, "Social Security Application", [(33134, 1281)])
    fact(25707, 9964, "Marriage", [(33135, 1270)])
    # 11663 Agnes Jackson: 1772 layer plus the 1940/1950 census layer
    person(11663, "Agnes Jackson", maiden="", married="Jackson", notes="[Harmon lineage package 2026-11-28] mock notes: this profile layers two women and needs its own split review.")
    fact(11418, 11663, "Name", [(11011, 71)])
    fact(12511, 11663, "Birth", [(16218, 71), (36949, 1271)])
    fact(15472, 11663, "Document Mention", [(14274, 137)])
    fact(16087, 11663, "Census", [(14897, 861), (36950, 1275), (36951, 1280)])
    fact(16107, 11663, "Census", [(14917, 862)])
    fact(27729, 11663, "Marriage", [(36952, 1270)])
    # 10725 Samuel Jackson: facts untouched by the package
    person(10725, "Samuel Jackson")
    fact(10126, 10725, "Name", [(10120, 622)])
    fact(10127, 10725, "Birth", [(10121, 622)])
    fact(16086, 10725, "Census", [(14890, 861)])
    # 11663's 11 relationship rows
    rel(26698, 11663, 10546, "spouse")
    rel(28830, 10725, 11663, "spouse", "census_confirmed")
    rel(28831, 439, 11663, "child_of", "census_confirmed")
    rel(28833, 9564, 11663, "child_of", "census_confirmed")
    rel(28837, 9965, 11663, "child_of", "census_confirmed")
    rel(28838, 10727, 11663, "child_of", "census_confirmed")
    rel(28839, 9374, 11663, "child_of", "census_confirmed")
    rel(28840, 10728, 11663, "child_of", "census_confirmed")
    rel(28841, 10729, 11663, "child_of", "census_confirmed")
    rel(28842, 10730, 11663, "child_of", "census_confirmed")
    rel(32230, 9982, 11663, "child_of")
    # 9964's 18 relationship rows
    rel(2439, 9964, 10725, "spouse")
    rel(2443, 9965, 9964, "child_of")
    rel(2445, 10727, 9964, "child_of")
    rel(2447, 9374, 9964, "child_of")
    rel(2449, 10728, 9964, "child_of")
    rel(2451, 10729, 9964, "child_of")
    rel(2453, 10730, 9964, "child_of")
    rel(4418, 9964, 9963, "child_of")
    rel(31495, 10725, 9964, "spouse")
    rel(31502, 9964, 9965, "parent_of")
    rel(31503, 9964, 10727, "parent_of")
    rel(31504, 9964, 9374, "parent_of")
    rel(31505, 9964, 10728, "parent_of")
    rel(31506, 9964, 10729, "parent_of")
    rel(31507, 9964, 10730, "parent_of")
    rel(31938, 9963, 9964, "parent_of")
    rel(32199, 12019, 9964, "child_of")
    rel(32251, 9964, 12048, "child_of")
    # Photo 157 stays on 11663, untouched
    cur.execute("INSERT INTO person_photos VALUES (207413, 11663, 157, 1.0, 1)")
    link(18728, 18728, 9964)
    link(22712, 22712, 11663)
    con.commit()
    con.close()

def run_apply(script_dir, db):
    env = dict(os.environ)
    env["AGNES_DB"] = str(db)
    return subprocess.run([sys.executable, str(script_dir / "apply_agnes_disentangle.py")], capture_output=True, text=True, env=env)

def main():
    spec = json.loads((HERE / "agnes_disentangle_package.json").read_text())
    tmp = Path(tempfile.mkdtemp(prefix="agnes-harness-"))
    sdir = tmp / "fixes" / "agnes-disentangle"
    sdir.mkdir(parents=True)
    shutil.copyfile(str(HERE / "apply_agnes_disentangle.py"), str(sdir / "apply_agnes_disentangle.py"))
    db = tmp / "mock.db"
    build_mock(db)
    con = sqlite3.connect(str(db))
    cur = con.cursor()
    base = {t: cur.execute("SELECT COUNT(*) FROM " + t).fetchone()[0] for t in TABLES}
    mspec = json.loads(json.dumps(spec))
    mspec["baseline"] = base
    post = dict(base)
    post["citations"] = base["citations"] - 3
    post["relationships"] = base["relationships"] - len(spec["relationships_delete"]) - len(spec["relationships_delete_superseded"])
    mspec["post"] = post
    for pid_s in mspec["fingerprints"]:
        mspec["fingerprints"][pid_s] = fingerprint(cur, int(pid_s))
    (sdir / "agnes_disentangle_package.json").write_text(json.dumps(mspec))
    con.close()
    r = run_apply(sdir, db)
    print(r.stdout)
    check("apply exits 0 on mock", r.returncode == 0 and "APPLIED" in r.stdout)
    con = sqlite3.connect(str(db))
    cur = con.cursor()
    got = {t: cur.execute("SELECT COUNT(*) FROM " + t).fetchone()[0] for t in TABLES}
    check("post counts match re-armed spec", got == post)
    f9964 = sorted(x[0] for x in cur.execute("SELECT fact_id FROM facts WHERE person_id=9964"))
    f11663 = sorted(x[0] for x in cur.execute("SELECT fact_id FROM facts WHERE person_id=11663"))
    check("census facts moved to 9964; fact sets match spec after-state", f9964 == sorted(spec["after"]["9964"]["facts"]) and f11663 == sorted(spec["after"]["11663"]["facts"]))
    cit_ok = all(sorted(x[0] for x in cur.execute("SELECT citation_id FROM citations WHERE fact_id=?", (int(fid),))) == sorted(want) for fid, want in spec["after"]["fact_citations"].items())
    check("fact citation sets exact after detach (16087 keeps 14897, 16107 keeps 14917, 25705 keeps 33132)", cit_ok and cur.execute("SELECT COUNT(*) FROM citations WHERE citation_id IN (36950, 36951, 33133)").fetchone()[0] == 0)
    check("NULL-source citation survives on fact 9322", cur.execute("SELECT COUNT(*) FROM citations WHERE citation_id=990001 AND fact_id=9322 AND source_id IS NULL").fetchone()[0] == 1)
    rels11663 = sorted(x[0] for x in cur.execute("SELECT id FROM relationships WHERE person_a_id=11663 OR person_b_id=11663"))
    rels9964 = sorted(x[0] for x in cur.execute("SELECT id FROM relationships WHERE person_a_id=9964 OR person_b_id=9964"))
    repointed = cur.execute("SELECT COUNT(*) FROM relationships WHERE id IN (28837, 28838, 28839, 28840, 28841, 28842) AND person_b_id=9964").fetchone()[0]
    check("rows re-pointed and deleted; 11663 keeps only 26698/32230; 9964 has exactly the expected 18 rows", repointed == 6 and rels11663 == [26698, 32230] and rels9964 == sorted(spec["after"]["9964"]["relationship_rows"]) and len(rels9964) == 18 and cur.execute("SELECT COUNT(*) FROM relationships WHERE id IN (28830, 28831, 28833)").fetchone()[0] == 0)
    check("9964 name fields un-swapped", cur.execute("SELECT maiden_name, married_last_name FROM persons WHERE person_id=9964").fetchone() == ("Wright", "Jackson"))
    check("notes markers present on both profiles", all("[Agnes disentangle package 2026-12-02" in (cur.execute("SELECT notes FROM persons WHERE person_id=?", (pid,)).fetchone()[0] or "") for pid in (9964, 11663)))
    check("photo row 207413 untouched (photo 157 primary on 11663)", cur.execute("SELECT person_id, photo_id, is_primary FROM person_photos WHERE id=207413").fetchone() == (11663, 157, 1))
    check("10725 fingerprint unchanged by the apply", fingerprint(cur, 10725) == mspec["fingerprints"]["10725"])
    reg_path = sdir / "agnes_disentangle_register.json"
    reg = json.loads(reg_path.read_text()) if reg_path.exists() else {}
    check("register records 2 moved facts, 3 detached citations, 6 re-pointed and 3 deleted rows in full", len(reg.get("facts_moved", [])) == 2 and sorted(c["citation_id"] for c in reg.get("citations_detached", [])) == [33133, 36950, 36951] and len(reg.get("relationships_repointed", [])) == 6 and sorted(x["id"] for x in reg.get("relationships_deleted", [])) == [28830, 28831, 28833])
    sup = reg.get("relationships_deleted_superseded", [])
    check("register records the 6 superseded GEDCOM child_of rows in full with reason; rows gone from DB", sorted(x["id"] for x in sup) == [2443, 2445, 2447, 2449, 2451, 2453] and all(x.get("relationship_type") == "child_of" and x.get("person_b_id") == 9964 and x.get("reason") and x.get("superseded_by") for x in sup) and cur.execute("SELECT COUNT(*) FROM relationships WHERE id IN (2443, 2445, 2447, 2449, 2451, 2453)").fetchone()[0] == 0)
    con.close()
    r2 = run_apply(sdir, db)
    check("second run is idempotent (ALREADY APPLIED, exit 0)", r2.returncode == 0 and "ALREADY APPLIED" in r2.stdout)
    # Negative test: corrupt a fingerprint in a fresh mock and spec copy; apply must abort and change nothing.
    tmp2 = Path(tempfile.mkdtemp(prefix="agnes-harness-neg-"))
    sdir2 = tmp2 / "fixes" / "agnes-disentangle"
    sdir2.mkdir(parents=True)
    shutil.copyfile(str(HERE / "apply_agnes_disentangle.py"), str(sdir2 / "apply_agnes_disentangle.py"))
    db2 = tmp2 / "mock.db"
    build_mock(db2)
    bad = json.loads((sdir / "agnes_disentangle_package.json").read_text())
    bad["fingerprints"]["11663"] = "0" * 64
    (sdir2 / "agnes_disentangle_package.json").write_text(json.dumps(bad))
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
