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
    "CREATE TABLE relationships (id INTEGER PRIMARY KEY, person_a_id INTEGER, person_b_id INTEGER, relationship_type TEXT, evidence_text TEXT, certainty TEXT)",
    "CREATE TABLE sources (source_id INTEGER PRIMARY KEY, title TEXT, url TEXT, dataset TEXT)",
    "CREATE TABLE person_photos (id INTEGER PRIMARY KEY, person_id INTEGER, photo_id INTEGER, confidence_score REAL, is_primary INTEGER)",
    "CREATE TABLE person_obituaries (id INTEGER PRIMARY KEY, person_id INTEGER, obituary_id INTEGER, role TEXT, confidence_score REAL)",
    "CREATE TABLE personas (persona_id INTEGER PRIMARY KEY, source_id INTEGER, citation_id INTEGER, name_as_recorded TEXT, recorded_text TEXT, created_by TEXT NOT NULL, created_at TEXT NOT NULL)",
    "CREATE TABLE person_persona_links (link_id INTEGER PRIMARY KEY, persona_id INTEGER NOT NULL, person_id INTEGER NOT NULL, status TEXT NOT NULL, rationale TEXT, decided_in TEXT, decided_at TEXT, UNIQUE(persona_id, person_id))",
    "CREATE TABLE unified_photo_catalog (photo_id INTEGER PRIMARY KEY, primary_person_id INTEGER)",
    "CREATE TABLE photo_catalog (photo_id INTEGER PRIMARY KEY, primary_person_id INTEGER)",
]
TABLES = ["persons", "facts", "citations", "relationships", "sources", "person_photos", "person_obituaries", "personas", "person_persona_links"]
NOTES_9334 = "mock lydia notes"
NOTES_9350 = ""

def build_mock(db):
    con = sqlite3.connect(str(db))
    cur = con.cursor()
    for s in SCHEMA:
        cur.execute(s)
    def person(pid, name, notes=""):
        cur.execute("INSERT INTO persons VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)", (pid, name, "", "", "", "", None, None, None, notes, "mock", "mock", 3))
    def fact(fid, pid, ftype, cit_ids_sources):
        cur.execute("INSERT INTO facts VALUES (?,?,?,?,?,?,?)", (fid, pid, ftype, None, None, "mock " + str(fid), None))
        for cid, src in cit_ids_sources:
            cur.execute("INSERT INTO citations VALUES (?,?,?,?)", (cid, fid, src, "mock cit " + str(cid)))
    def rel(rid, a, b, t):
        cur.execute("INSERT INTO relationships VALUES (?,?,?,?,?,?)", (rid, a, b, t, "mock", "confirmed"))
    def link(lid, per, pid):
        cur.execute("INSERT INTO personas VALUES (?,?,?,?,?,?,?)", (per, 622, None, "mock", "{}", "harness", "2026-12-02"))
        cur.execute("INSERT INTO person_persona_links VALUES (?,?,?,?,?,?,?)", (lid, per, pid, "accepted", None, "backfill", None))
    for sid in [622, 1250, 1270, 1271, 1273, 1274, 1275, 853, 857, 1280]:
        cur.execute("INSERT INTO sources VALUES (?,?,NULL,'mock')", (sid, "Source " + str(sid)))
    for pid in [9335, 11249, 11878, 10420, 10423, 11250, 10334, 10542, 10374, 9352, 9353, 3591, 9000, 2492, 10365, 10335]:
        person(pid, "Counterpart " + str(pid))
    person(9336, "James Clark", notes="WikiTree: https://www.wikitree.com/wiki/Clark-93419 (Clark-93419)")
    person(10421, "James H Clark", notes="Buried at Indian Mission Cemetery, Millsboro. Son of Boen/Bowen Clark & Ann Clark. WikiTree: Clark-93419")
    person(9334, "Lydia E Norwood", notes=NOTES_9334)
    person(9350, "Levin Clark", notes=NOTES_9350)
    # 9336 facts; citation 999001 carries source_id NULL on surviving fact 8710 (NULL-source shape)
    fact(8710, 9336, "Name", [(8704, 622), (999001, None)])
    fact(8711, 9336, "Birth", [(8705, 622), (32077, 1271)])
    fact(8712, 9336, "Death", [(8706, 622), (32078, 1271)])
    fact(12397, 9336, "Marriage", [(16107, 1250), (32079, 1270)])
    # 10421 facts
    fact(9715, 10421, "Name", [(9709, 622)])
    fact(9716, 10421, "Birth", [(9710, 622), (33767, 1271)])
    fact(9717, 10421, "Death", [(9711, 622), (33768, 1270)])
    fact(12451, 10421, "Marriage", [(16161, 1250), (33772, 1270)])
    fact(25987, 10421, "Burial", [(33769, 1274)])
    fact(25988, 10421, "Census", [(33770, 1280), (33771, 857)])
    # 9334 facts (gated by fingerprint; never change)
    fact(8704, 9334, "Name", [(8698, 622)])
    fact(8705, 9334, "Birth", [(8699, 622), (32067, 1271), (37812, 853)])
    fact(8706, 9334, "Death", [(8700, 622), (32068, 1273)])
    fact(25218, 9334, "Census", [(32069, 1275), (32070, 853)])
    fact(25219, 9334, "Marriage", [(32071, 1270)])
    # All 37 relationship rows touching the four gated profiles
    rel(725, 9334, 9336, "spouse")
    rel(730, 9335, 9336, "child_of")
    rel(731, 9335, 9334, "child_of")
    rel(1434, 9334, 10542, "child_of")
    rel(1435, 9334, 10374, "child_of")
    rel(1473, 10421, 10423, "spouse")
    rel(733, 10421, 9335, "child_of")
    rel(734, 10421, 10420, "child_of")
    rel(25295, 11249, 10421, "parent_of")
    rel(25296, 11250, 10421, "parent_of")
    rel(25297, 9336, 11249, "parent_of")
    rel(25299, 10421, 10334, "parent_of")
    rel(29436, 9336, 11878, "spouse")
    rel(29437, 11878, 9336, "spouse")
    rel(29438, 9350, 11878, "spouse")
    rel(29439, 11878, 9350, "spouse")
    rel(29506, 10421, 11878, "spouse")
    rel(29507, 11878, 10421, "spouse")
    rel(31158, 9334, 9336, "parent_of")
    rel(31159, 9334, 9335, "parent_of")
    rel(31161, 9335, 10421, "parent_of")
    rel(31163, 10420, 10421, "parent_of")
    rel(31305, 10374, 9334, "parent_of")
    rel(3435, 9352, 9350, "child_of")
    rel(3437, 9353, 9350, "child_of")
    rel(3439, 3591, 9350, "child_of")
    rel(3441, 9000, 9350, "child_of")
    rel(3443, 9336, 9350, "child_of")
    rel(3445, 2492, 9350, "child_of")
    rel(3447, 9350, 10365, "spouse")
    rel(3615, 9350, 10334, "child_of")
    rel(3616, 9350, 10335, "child_of")
    rel(31738, 9350, 9353, "parent_of")
    rel(31739, 9350, 3591, "parent_of")
    rel(31740, 9350, 9000, "parent_of")
    rel(31741, 9350, 2492, "parent_of")
    rel(31798, 10335, 9350, "parent_of")
    link(17621, 17621, 9336)
    link(19494, 19494, 10421)
    con.commit()
    con.close()

def rearm(db, spec):
    con = sqlite3.connect(str(db))
    cur = con.cursor()
    base = {t: cur.execute("SELECT COUNT(*) FROM " + t).fetchone()[0] for t in TABLES}
    mspec = json.loads(json.dumps(spec))
    mspec["baseline"] = base
    post = dict(base)
    post["facts"] = base["facts"] - len(spec["facts_delete"])
    post["citations"] = base["citations"] - sum(len(fd["citations"]) for fd in spec["facts_delete"])
    post["relationships"] = base["relationships"] - len(spec["relationships_delete"])
    mspec["post"] = post
    for pid_s in mspec["fingerprints"]:
        mspec["fingerprints"][pid_s] = fingerprint(cur, int(pid_s))
    con.close()
    return mspec

def stage(tmp, spec_obj):
    sdir = tmp / "fixes" / "clark-9336-disentangle"
    sdir.mkdir(parents=True)
    shutil.copyfile(str(HERE / "apply_clark_9336_disentangle.py"), str(sdir / "apply_clark_9336_disentangle.py"))
    (sdir / "clark_9336_disentangle_package.json").write_text(json.dumps(spec_obj))
    return sdir

def run_apply(script_dir, db):
    env = dict(os.environ)
    env["CLARK9336_DB"] = str(db)
    return subprocess.run([sys.executable, str(script_dir / "apply_clark_9336_disentangle.py")], capture_output=True, text=True, env=env)

def table_counts(db):
    con = sqlite3.connect(str(db))
    got = {t: con.execute("SELECT COUNT(*) FROM " + t).fetchone()[0] for t in TABLES}
    con.close()
    return got

def main():
    spec = json.loads((HERE / "clark_9336_disentangle_package.json").read_text())
    tmp = Path(tempfile.mkdtemp(prefix="clark9336-harness-"))
    db = tmp / "mock.db"
    build_mock(db)
    mspec = rearm(db, spec)
    sdir = stage(tmp, mspec)
    r = run_apply(sdir, db)
    print(r.stdout)
    check("apply exits 0 on mock", r.returncode == 0 and "APPLIED" in r.stdout)
    con = sqlite3.connect(str(db))
    cur = con.cursor()
    got = {t: cur.execute("SELECT COUNT(*) FROM " + t).fetchone()[0] for t in TABLES}
    check("post counts match re-armed spec", got == mspec["post"])
    del_rels = [rd["id"] for rd in spec["relationships_delete"]]
    check("deleted relationship rows gone, no Cassius Mosley rows remain", cur.execute("SELECT COUNT(*) FROM relationships WHERE id IN (" + ",".join(str(x) for x in del_rels) + ")").fetchone()[0] == 0 and cur.execute("SELECT COUNT(*) FROM relationships WHERE (person_a_id=11878 AND person_b_id IN (9336, 10421, 9350)) OR (person_b_id=11878 AND person_a_id IN (9336, 10421, 9350))").fetchone()[0] == 0)
    rows_ok = True
    for pid_s, ids in spec["row_gates_after"].items():
        got_rows = sorted(x[0] for x in cur.execute("SELECT id FROM relationships WHERE person_a_id=? OR person_b_id=?", (int(pid_s), int(pid_s))))
        if got_rows != sorted(ids):
            rows_ok = False
    check("post row sets match gates for 9336, 10421, 9334, 9350", rows_ok)
    check("deleted facts and citations gone; NULL-source citation survives on fact 8710", cur.execute("SELECT COUNT(*) FROM facts WHERE fact_id IN (12397, 12451)").fetchone()[0] == 0 and cur.execute("SELECT COUNT(*) FROM citations WHERE citation_id IN (16107, 32079, 16161, 33772)").fetchone()[0] == 0 and cur.execute("SELECT COUNT(*) FROM citations WHERE citation_id=999001 AND fact_id=8710 AND source_id IS NULL").fetchone()[0] == 1)
    facts_ok = True
    for pid_s, ids in spec["facts_after"].items():
        got_facts = sorted(x[0] for x in cur.execute("SELECT fact_id FROM facts WHERE person_id=?", (int(pid_s),)))
        if got_facts != sorted(ids):
            facts_ok = False
    check("post fact sets match spec (9336: 3 facts, 10421: 5 facts)", facts_ok)
    n9336 = cur.execute("SELECT notes FROM persons WHERE person_id=9336").fetchone()[0] or ""
    n10421 = cur.execute("SELECT notes FROM persons WHERE person_id=10421").fetchone()[0] or ""
    n9334 = cur.execute("SELECT notes FROM persons WHERE person_id=9334").fetchone()[0]
    n9350 = cur.execute("SELECT notes FROM persons WHERE person_id=9350").fetchone()[0]
    check("notes appended to 9336 and 10421; 9334 and 9350 notes unchanged", spec["notes_append"][0]["marker"] in n9336 and spec["notes_append"][1]["marker"] in n10421 and n9334 == NOTES_9334 and (n9350 or "") == NOTES_9350)
    check("persona links untouched", cur.execute("SELECT COUNT(*) FROM person_persona_links WHERE person_id=9336").fetchone()[0] == 1 and cur.execute("SELECT COUNT(*) FROM person_persona_links WHERE person_id=10421").fetchone()[0] == 1)
    reg_path = sdir / "clark_9336_disentangle_register.json"
    reg = json.loads(reg_path.read_text()) if reg_path.exists() else {}
    check("register records 7 relationships with reasons, 2 facts, 4 citations", len(reg.get("relationships_deleted", [])) == 7 and all(x.get("reason") for x in reg["relationships_deleted"]) and len(reg.get("facts_deleted", [])) == 2 and len(reg.get("citations_deleted", [])) == 4 and len(reg.get("notes_appended", [])) == 2)
    con.close()
    r2 = run_apply(sdir, db)
    check("second run is idempotent (ALREADY APPLIED, exit 0)", r2.returncode == 0 and "ALREADY APPLIED" in r2.stdout)
    # Negative test 1: corrupt a fingerprint; apply must abort and change nothing.
    tmp2 = Path(tempfile.mkdtemp(prefix="clark9336-harness-neg-"))
    db2 = tmp2 / "mock.db"
    build_mock(db2)
    bad = rearm(db2, spec)
    bad["fingerprints"]["9336"] = "0" * 64
    sdir2 = stage(tmp2, bad)
    before = table_counts(db2)
    r3 = run_apply(sdir2, db2)
    after = table_counts(db2)
    check("fingerprint mismatch aborts with no writes", r3.returncode == 1 and "ABORT" in r3.stdout and before == after)
    # Negative test 2: remove one gated-but-kept row (25297) before the run; the row gate must abort with no writes.
    tmp3 = Path(tempfile.mkdtemp(prefix="clark9336-harness-neg2-"))
    db3 = tmp3 / "mock.db"
    build_mock(db3)
    con = sqlite3.connect(str(db3))
    con.execute("DELETE FROM relationships WHERE id=25297")
    con.commit()
    con.close()
    sdir3 = stage(tmp3, rearm(db3, spec))
    before = table_counts(db3)
    r4 = run_apply(sdir3, db3)
    after = table_counts(db3)
    con = sqlite3.connect(str(db3))
    fact_still_there = con.execute("SELECT COUNT(*) FROM facts WHERE fact_id=12397").fetchone()[0] == 1
    con.close()
    check("row gate tamper aborts with no writes", r4.returncode == 1 and "ABORT" in r4.stdout and before == after and fact_still_there)
    failed = [n for n, ok in CHECKS if not ok]
    print("HARNESS COMPLETE: " + str(len(CHECKS) - len(failed)) + "/" + str(len(CHECKS)) + " checks passed", flush=True)
    return 1 if failed else 0

if __name__ == "__main__":
    sys.exit(main())
