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
    "CREATE TABLE personas (persona_id INTEGER PRIMARY KEY, source_id INTEGER, citation_id INTEGER, name_as_recorded TEXT, recorded_text TEXT, created_by TEXT, created_at TEXT)",
    "CREATE TABLE person_persona_links (link_id INTEGER PRIMARY KEY, persona_id INTEGER, person_id INTEGER, status TEXT, rationale TEXT, decided_in TEXT, decided_at TEXT, UNIQUE(persona_id, person_id))",
    "CREATE TABLE unified_photo_catalog (photo_id INTEGER PRIMARY KEY, primary_person_id INTEGER)",
    "CREATE TABLE photo_catalog (photo_id INTEGER PRIMARY KEY, primary_person_id INTEGER)",
]
TABLES = ["persons", "facts", "citations", "relationships", "sources", "person_photos", "person_obituaries", "personas", "person_persona_links"]
NOTES_1039 = "Moor/Nanticoke lineage record - Harmon cluster | Verified via FindAGrave: mock memorial | Merged duplicate #1045: mock"
NOTES_9667 = "[Suffix 'Sr' realigned from surname field]"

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
        cur.execute("INSERT INTO relationships VALUES (?,?,?,?,?,?)", (rid, a, b, t, "mock rel " + str(rid), "confirmed"))
    for src in [63, 119, 622, 662, 682, 835, 843, 854, 856, 860, 1025, 1270, 1271, 1278]:
        cur.execute("INSERT INTO sources VALUES (?,?,NULL,'mock')", (src, "Mock source " + str(src)))
    person(8, "John Wesley")
    person(12, "John Wesley Cott")
    person(5921, "Isaac W. Harmon")
    person(10214, "Sarah Jane Sockum")
    person(11872, "Lillie White")
    # Profile 1039: 19 facts, only relationship rows are cross_dataset_match 208/209
    person(1039, "John Wesley Harmon", married="Harmon", notes=NOTES_1039)
    fact(1229, 1039, "Name", [(1229, 119)])
    fact(1230, 1039, "Birth", [(1230, 119), (18464, 1271)])
    fact(1231, 1039, "Death", [(1231, 119), (18465, 1270)])
    fact(1235, 1039, "Name", [(1235, 119)])
    fact(11847, 1039, "Birth", [(15557, 1025), (999001, None)])
    fact(11849, 1039, "Birth", [(15559, 1025)])
    fact(12719, 1039, "Document Mention", [(11521, 682)])
    fact(12720, 1039, "Document Mention", [(11522, 682)])
    fact(13578, 1039, "Document Mention", [(12380, 63)])
    fact(13579, 1039, "Document Mention", [(12381, 63)])
    fact(15156, 1039, "Document Mention", [(13958, 835)])
    fact(15157, 1039, "Document Mention", [(13959, 835)])
    fact(15431, 1039, "Document Mention", [(14233, 843)])
    fact(15432, 1039, "Document Mention", [(14234, 843)])
    fact(15517, 1039, "Document Mention", [(14319, 662)])
    fact(15518, 1039, "Document Mention", [(14320, 662)])
    fact(17332, 1039, "Burial", [(18466, 1025)])
    fact(17333, 1039, "Census", [(18467, 1278), (18468, 860)])
    fact(17334, 1039, "Marriage", [(18469, 1270)])
    rel(208, 8, 1039, "cross_dataset_match")
    rel(209, 12, 1039, "cross_dataset_match")
    # Profile 9667: 10 facts, rows 1027/1028 kept, spouse pair 29468/29469 deleted
    person(9667, "John Wesley Harmon Sr", maiden="Harmon", married="Harmon", notes=NOTES_9667)
    fact(9012, 9667, "Name", [(9006, 622)])
    fact(9013, 9667, "Birth", [(9007, 622), (32580, 1271)])
    fact(9014, 9667, "Death", [(9008, 622), (32581, 1270)])
    fact(12419, 9667, "Marriage", [(16129, 622), (32584, 1270)])
    fact(12735, 9667, "Document Mention", [(11537, 682)])
    fact(13584, 9667, "Document Mention", [(12386, 63)])
    fact(15183, 9667, "Document Mention", [(13985, 835)])
    fact(15442, 9667, "Document Mention", [(14244, 843)])
    fact(15537, 9667, "Document Mention", [(14339, 662)])
    fact(25448, 9667, "Census", [(32582, 854), (32583, 856)])
    rel(1027, 9667, 5921, "child_of")
    rel(1028, 9667, 10214, "child_of")
    rel(29468, 9667, 11872, "spouse")
    rel(29469, 11872, 9667, "spouse")
    con.commit()
    con.close()

def run_apply(script_dir, db):
    env = dict(os.environ)
    env["HARMON_1039_DB"] = str(db)
    return subprocess.run([sys.executable, str(script_dir / "apply_harmon_1039_cleanup.py")], capture_output=True, text=True, env=env)

def rowdict(cur, sql, args):
    cur.execute(sql, args)
    cols = [d[0] for d in cur.description]
    r = cur.fetchone()
    return dict(zip(cols, r)) if r else None

def main():
    spec = json.loads((HERE / "harmon_1039_cleanup_package.json").read_text())
    tmp = Path(tempfile.mkdtemp(prefix="harmon1039-harness-"))
    sdir = tmp / "fixes" / "harmon-1039-cleanup"
    sdir.mkdir(parents=True)
    shutil.copyfile(str(HERE / "apply_harmon_1039_cleanup.py"), str(sdir / "apply_harmon_1039_cleanup.py"))
    db = tmp / "mock.db"
    build_mock(db)
    con = sqlite3.connect(str(db))
    cur = con.cursor()
    base = {t: cur.execute("SELECT COUNT(*) FROM " + t).fetchone()[0] for t in TABLES}
    rows_before = {rid: rowdict(cur, "SELECT * FROM relationships WHERE id=?", (rid,)) for rid in (208, 209)}
    mspec = json.loads(json.dumps(spec))
    mspec["baseline"] = base
    post = dict(base)
    post["facts"] = base["facts"] - sum(len(p["facts_delete"]) for p in spec["profiles"])
    post["citations"] = base["citations"] - sum(len(p["citations_delete"]) for p in spec["profiles"])
    post["relationships"] = base["relationships"] - sum(len(p["relationships_delete"]) for p in spec["profiles"])
    mspec["post"] = post
    for p in mspec["profiles"]:
        p["fingerprint"] = fingerprint(cur, p["person_id"])
    (sdir / "harmon_1039_cleanup_package.json").write_text(json.dumps(mspec))
    con.close()
    r = run_apply(sdir, db)
    print(r.stdout)
    if r.stderr:
        print("STDERR: " + r.stderr)
    check("apply exits 0 on mock", r.returncode == 0 and "APPLIED" in r.stdout)
    con = sqlite3.connect(str(db))
    cur = con.cursor()
    got = {t: cur.execute("SELECT COUNT(*) FROM " + t).fetchone()[0] for t in TABLES}
    check("post counts match re-armed spec", got == post)
    f9667 = sorted(x[0] for x in cur.execute("SELECT fact_id FROM facts WHERE person_id=9667"))
    check("9667 keeps exactly its 4 own facts", f9667 == [9012, 9013, 9014, 25448])
    rel9667 = sorted(x[0] for x in cur.execute("SELECT id FROM relationships WHERE person_a_id=9667 OR person_b_id=9667"))
    check("9667 keeps exactly rows 1027/1028 (Lillie White spouse pair gone)", rel9667 == [1027, 1028])
    f1039 = sorted(x[0] for x in cur.execute("SELECT fact_id FROM facts WHERE person_id=1039"))
    check("1039 keeps exactly 13 facts (duplicates gone, originals kept)", f1039 == sorted(spec["profiles"][0]["facts_after"]))
    rows_after = {rid: rowdict(cur, "SELECT * FROM relationships WHERE id=?", (rid,)) for rid in (208, 209)}
    check("1039 cross_dataset_match rows 208/209 present and byte-identical", rows_after == rows_before)
    all_deleted_facts = [fid for p in spec["profiles"] for fid in p["facts_delete"]]
    all_deleted_cits = [cid for p in spec["profiles"] for cid in p["citations_delete"]]
    check("all 12 deleted facts and 13 deleted citations are absent", cur.execute("SELECT COUNT(*) FROM facts WHERE fact_id IN (" + ",".join(str(x) for x in all_deleted_facts) + ")").fetchone()[0] == 0 and cur.execute("SELECT COUNT(*) FROM citations WHERE citation_id IN (" + ",".join(str(x) for x in all_deleted_cits) + ")").fetchone()[0] == 0)
    check("NULL-source citation on kept fact 11847 survives", cur.execute("SELECT COUNT(*) FROM citations WHERE citation_id=999001 AND fact_id=11847 AND source_id IS NULL").fetchone()[0] == 1)
    n1039 = cur.execute("SELECT notes FROM persons WHERE person_id=1039").fetchone()[0]
    n9667 = cur.execute("SELECT notes FROM persons WHERE person_id=9667").fetchone()[0]
    check("notes appended exactly once, after existing text", n1039 == NOTES_1039 + spec["profiles"][0]["note"] and n9667 == NOTES_9667 + spec["profiles"][1]["note"])
    reg_path = sdir / "harmon_1039_cleanup_register.json"
    reg = json.loads(reg_path.read_text()) if reg_path.exists() else {"profiles": [], "untouched_rows": []}
    check("register records 12 facts, 13 citations, 2 relationships, 4 untouched rows", sum(len(x["facts_deleted"]) for x in reg["profiles"]) == 12 and sum(len(x["citations_deleted"]) for x in reg["profiles"]) == 13 and sum(len(x["relationships_deleted"]) for x in reg["profiles"]) == 2 and len(reg["untouched_rows"]) == 4)
    con.close()
    r2 = run_apply(sdir, db)
    check("second run is idempotent (ALREADY APPLIED, exit 0)", r2.returncode == 0 and "ALREADY APPLIED" in r2.stdout)
    # Negative test: corrupt a fingerprint in a fresh mock and spec copy; apply must abort and change nothing.
    tmp2 = Path(tempfile.mkdtemp(prefix="harmon1039-harness-neg-"))
    sdir2 = tmp2 / "fixes" / "harmon-1039-cleanup"
    sdir2.mkdir(parents=True)
    shutil.copyfile(str(HERE / "apply_harmon_1039_cleanup.py"), str(sdir2 / "apply_harmon_1039_cleanup.py"))
    db2 = tmp2 / "mock.db"
    build_mock(db2)
    bad = json.loads((sdir / "harmon_1039_cleanup_package.json").read_text())
    bad["profiles"][0]["fingerprint"] = "0" * 64
    (sdir2 / "harmon_1039_cleanup_package.json").write_text(json.dumps(bad))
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
