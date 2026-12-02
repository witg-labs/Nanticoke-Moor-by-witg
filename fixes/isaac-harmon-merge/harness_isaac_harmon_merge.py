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

def build_mock(db):
    con = sqlite3.connect(str(db))
    cur = con.cursor()
    for s in SCHEMA:
        cur.execute(s)
    def person(pid, name, middle="", maiden="", married="", notes=""):
        cur.execute("INSERT INTO persons VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)", (pid, name, "", middle, maiden, married, None, None, None, notes, "mock", "mock", 3))
    def fact(fid, pid, ftype, cit_ids_sources):
        cur.execute("INSERT INTO facts VALUES (?,?,?,?,?,?,?)", (fid, pid, ftype, None, None, "mock " + str(fid), None))
        for cid, src in cit_ids_sources:
            cur.execute("INSERT INTO citations VALUES (?,?,?,?)", (cid, fid, src, "mock cit " + str(cid)))
    def rel(rid, a, b, t):
        cur.execute("INSERT INTO relationships VALUES (?,?,?,?,?,?)", (rid, a, b, t, "mock", "confirmed"))
    def link(lid, per, pid):
        cur.execute("INSERT INTO personas VALUES (?,?,?,?,?,?,?)", (per, 622, None, "mock", "{}", "harness", "2026-12-02"))
        cur.execute("INSERT INTO person_persona_links VALUES (?,?,?,?,?,?,?)", (lid, per, pid, "accepted", None, "backfill", None))
    def photo(rowid, pid, photo_id, primary):
        cur.execute("INSERT INTO person_photos VALUES (?,?,?,?,?)", (rowid, pid, photo_id, 1.0, primary))
    for pid in [10214, 9667, 5977, 5964, 10254, 10251, 9669, 10253, 10252, 9270, 9668, 5920, 5963, 5971, 5973, 5978, 5979, 5808, 12034, 12035, 790]:
        person(pid, "Counterpart " + str(pid))
    for src in [622, 1270, 351, 855]:
        cur.execute("INSERT INTO sources VALUES (?, 'mock', NULL, 'mock')", (src,))
    # Survivor 5921 Isaac W. Harmon
    person(5921, "Isaac W. Harmon", middle="W.", married="Harmon", notes="Ingested from HarmonIsaacW&SarahSockum.htm | WikiTree: https://www.wikitree.com/wiki/Harmon-10342 (Harmon-10342) | FindAGrave: no match [Harmon lineage package 2026-11-28] Parent links to Ephraim Charles Harmon (5808) and Eunice Carmean added per GMike Harmon's lineage post (2026-11-28).")
    for fid in [5151, 5152, 5153, 5154, 5155, 13842, 14060, 14381, 15084, 15319, 15530, 21967, 21968]:
        fact(fid, 5921, "MockType", [(fid + 500000, 622)])
    rel(1026, 5921, 10214, "spouse")
    rel(1027, 9667, 5921, "child_of")
    rel(1029, 5977, 5921, "child_of")
    rel(1033, 5964, 5921, "child_of")
    rel(1035, 5839, 5921, "child_of")
    rel(1037, 10254, 5921, "child_of")
    rel(1039, 10251, 5921, "child_of")
    rel(1043, 9669, 5921, "child_of")
    rel(1045, 10253, 5921, "child_of")
    rel(1047, 10252, 5921, "child_of")
    rel(1049, 9270, 5921, "child_of")
    rel(1051, 9668, 5921, "child_of")
    rel(30748, 5920, 5921, "spouse")
    rel(30749, 5921, 5920, "spouse")
    rel(30764, 5963, 5921, "child_of")
    rel(30765, 5921, 5963, "parent_of")
    rel(30767, 5921, 5964, "parent_of")
    rel(30768, 5971, 5921, "child_of")
    rel(30769, 5921, 5971, "parent_of")
    rel(30770, 5973, 5921, "child_of")
    rel(30771, 5921, 5973, "parent_of")
    rel(30773, 5921, 5977, "parent_of")
    rel(30774, 5978, 5921, "child_of")
    rel(30775, 5921, 5978, "parent_of")
    rel(30776, 5979, 5921, "child_of")
    rel(30777, 5921, 5979, "parent_of")
    rel(32234, 5921, 5808, "child_of")
    rel(32235, 5921, 12034, "child_of")
    for lid in range(11654, 11664):
        link(lid, lid, 5921)
    photo(204980, 5921, 1185, 1)
    photo(205295, 5921, 1197, 0)
    photo(205921, 5921, 1221, 0)
    photo(205979, 5921, 1211, 0)
    photo(206005, 5921, 1188, 0)
    cur.execute("INSERT INTO unified_photo_catalog VALUES (1185, 5921)")
    cur.execute("INSERT INTO unified_photo_catalog VALUES (1188, 5921)")
    cur.execute("INSERT INTO photo_catalog VALUES (1185, 5921)")
    cur.execute("INSERT INTO photo_catalog VALUES (1188, 5921)")
    # Loser 5814 Isaac Wilson Willie Harmon: no relationships
    person(5814, "Isaac Wilson Willie Harmon", middle="Wilson Willie", married="Harmon", notes="Ingested from HarmanIsaacWillie.htm | WikiTree: https://www.wikitree.com/wiki/Harmon-10342 (Harmon-10342) | FindAGrave: no match")
    fact(5034, 5814, "Name", [(5028, 351)])
    fact(21843, 5814, "Census", [(25831, 855), (25832, 856), (999001, None)])
    fact(5035, 5814, "Birth", [(5029, 351), (25829, 1270)])
    fact(12177, 5814, "Death", [(15887, 1145), (25830, 1270)])
    fact(13840, 5814, "Document Mention", [(12642, 644)])
    fact(14058, 5814, "Document Mention", [(12860, 729)])
    fact(14378, 5814, "Document Mention", [(13180, 747)])
    fact(15082, 5814, "Document Mention", [(13884, 111)])
    fact(15317, 5814, "Document Mention", [(14119, 114)])
    fact(15528, 5814, "Document Mention", [(14330, 662)])
    fact(21844, 5814, "Marriage", [(25833, 1270)])
    for lid in range(11439, 11450):
        link(lid, lid, 5814)
    photo(206131, 5814, 1185, 1)
    photo(206478, 5814, 1197, 0)
    photo(207130, 5814, 1221, 0)
    photo(207195, 5814, 1211, 0)
    photo(207217, 5814, 1188, 0)
    # Gated unchanged 5839 Isaac Wilson Harmon (b. 1847), a distinct man
    person(5839, "Isaac Wilson Harmon", middle="Wilson", married="Harmon", notes="Ingested from HarmanIsaacWillie.htm | WikiTree: https://www.wikitree.com/wiki/Harmon-10342 (Harmon-10342) | Verified via FindAGrave: https://www.findagrave.com/memorial/66405904/isaac-harmon")
    for fid in [5054, 5055, 5056, 13841, 14059, 14379, 15083, 15318, 15529, 21855, 21856, 21857]:
        fact(fid, 5839, "MockType", [(fid + 700000, 622)])
    rel(1036, 5839, 10214, "child_of")
    rel(32236, 5839, 12035, "spouse")
    rel(32237, 790, 5839, "child_of")
    for lid in range(11473, 11485):
        link(lid, lid, 5839)
    con.commit()
    con.close()

def run_apply(script_dir, db):
    env = dict(os.environ)
    env["ISAAC_DB"] = str(db)
    return subprocess.run([sys.executable, str(script_dir / "apply_isaac_harmon_merge.py")], capture_output=True, text=True, env=env)

def main():
    spec = json.loads((HERE / "isaac_harmon_merge_package.json").read_text())
    m0 = spec["merges"][0]
    tmp = Path(tempfile.mkdtemp(prefix="isaac-harness-"))
    sdir = tmp / "fixes" / "isaac-harmon-merge"
    sdir.mkdir(parents=True)
    shutil.copyfile(str(HERE / "apply_isaac_harmon_merge.py"), str(sdir / "apply_isaac_harmon_merge.py"))
    db = tmp / "mock.db"
    build_mock(db)
    con = sqlite3.connect(str(db))
    cur = con.cursor()
    base = {t: cur.execute("SELECT COUNT(*) FROM " + t).fetchone()[0] for t in TABLES}
    mspec = json.loads(json.dumps(spec))
    mspec["baseline"] = base
    post = dict(base)
    post["persons"] = base["persons"] - len(spec["merges"])
    post["facts"] = base["facts"] - sum(len(m["facts_delete"]) for m in spec["merges"])
    post["citations"] = base["citations"] - sum(len(m["citations_delete"]) for m in spec["merges"])
    post["person_photos"] = base["person_photos"] - sum(len(m.get("person_photos_delete", [])) for m in spec["merges"])
    mspec["post"] = post
    for m in mspec["merges"]:
        m["survivor_fingerprint"] = fingerprint(cur, m["survivor"])
        m["loser_fingerprint"] = fingerprint(cur, m["loser"])
    for u in mspec.get("gated_unchanged", []):
        u["fingerprint"] = fingerprint(cur, u["person_id"])
    fp_5839_before = fingerprint(cur, 5839)
    (sdir / "isaac_harmon_merge_package.json").write_text(json.dumps(mspec))
    con.close()
    r = run_apply(sdir, db)
    print(r.stdout)
    if r.stderr:
        print(r.stderr)
    check("apply exits 0 on mock", r.returncode == 0 and "APPLIED" in r.stdout)
    con = sqlite3.connect(str(db))
    cur = con.cursor()
    got = {t: cur.execute("SELECT COUNT(*) FROM " + t).fetchone()[0] for t in TABLES}
    check("post counts match re-armed spec", got == post)
    check("loser 5814 deleted, gated 5839 still present", cur.execute("SELECT COUNT(*) FROM persons WHERE person_id=5814").fetchone()[0] == 0 and cur.execute("SELECT COUNT(*) FROM persons WHERE person_id=5839").fetchone()[0] == 1)
    f1 = sorted(x[0] for x in cur.execute("SELECT fact_id FROM facts WHERE person_id=5921"))
    check("survivor 5921 fact set incl. moved Name and Census facts", f1 == sorted(m0["survivor_facts_after"]))
    check("NULL-source citation carried with the moved Census fact", cur.execute("SELECT COUNT(*) FROM citations WHERE citation_id=999001 AND fact_id=21843 AND source_id IS NULL").fetchone()[0] == 1)
    check("survivor name and middle name set to the full form", cur.execute("SELECT name, middle_name FROM persons WHERE person_id=5921").fetchone() == ("Isaac Wilson Willie Harmon", "Wilson"))
    check("merge note appended to survivor notes", m0["note_marker"] in (cur.execute("SELECT notes FROM persons WHERE person_id=5921").fetchone()[0] or ""))
    check("persona links re-pointed (survivor 21, none left on loser)", cur.execute("SELECT COUNT(*) FROM person_persona_links WHERE person_id=5921").fetchone()[0] == 21 and cur.execute("SELECT COUNT(*) FROM person_persona_links WHERE person_id=5814").fetchone()[0] == 0)
    check("loser photo rows deleted, survivor's five kept, photos still catalogued to survivor", cur.execute("SELECT COUNT(*) FROM person_photos WHERE id IN (206131, 206478, 207130, 207195, 207217)").fetchone()[0] == 0 and cur.execute("SELECT COUNT(*) FROM person_photos WHERE person_id=5921").fetchone()[0] == 5 and cur.execute("SELECT COUNT(*) FROM unified_photo_catalog WHERE primary_person_id=5921").fetchone()[0] == 2)
    check("gated 5839 byte-identical: fingerprint, 12 facts, 4 relationship rows, 12 persona links", fingerprint(cur, 5839) == fp_5839_before and cur.execute("SELECT COUNT(*) FROM facts WHERE person_id=5839").fetchone()[0] == 12 and cur.execute("SELECT COUNT(*) FROM relationships WHERE person_a_id=5839 OR person_b_id=5839").fetchone()[0] == 4 and cur.execute("SELECT COUNT(*) FROM person_persona_links WHERE person_id=5839").fetchone()[0] == 12)
    reg_path = sdir / "isaac_harmon_merge_register.json"
    reg = json.loads(reg_path.read_text()) if reg_path.exists() else {"merges": [], "gated_unchanged": []}
    e0 = reg["merges"][0] if reg["merges"] else {}
    check("register records moved/deleted facts, citations, photo rows, re-pointed links, loser row", len(e0.get("facts_moved", [])) == 2 and len(e0.get("facts_deleted", [])) == 9 and len(e0.get("citations_deleted", [])) == 11 and len(e0.get("person_photos_deleted", [])) == 5 and len(e0.get("persona_links_repointed", [])) == 11 and e0.get("loser_person_row", {}).get("person_id") == 5814)
    check("register records the held 1889 death fact in full", any(f.get("fact_id") == 12177 for f in e0.get("facts_deleted", [])) and any(c.get("citation_id") == 15887 for c in e0.get("citations_deleted", [])))
    check("register records gated unchanged profile 5839", len(reg.get("gated_unchanged", [])) == 1 and reg["gated_unchanged"][0].get("person_id") == 5839)
    con.close()
    r2 = run_apply(sdir, db)
    check("second run is idempotent (ALREADY APPLIED, exit 0)", r2.returncode == 0 and "ALREADY APPLIED" in r2.stdout)
    # Negative test: corrupt a fingerprint in a fresh mock and spec copy; apply must abort and change nothing.
    tmp2 = Path(tempfile.mkdtemp(prefix="isaac-harness-neg-"))
    sdir2 = tmp2 / "fixes" / "isaac-harmon-merge"
    sdir2.mkdir(parents=True)
    shutil.copyfile(str(HERE / "apply_isaac_harmon_merge.py"), str(sdir2 / "apply_isaac_harmon_merge.py"))
    db2 = tmp2 / "mock.db"
    build_mock(db2)
    bad = json.loads((sdir / "isaac_harmon_merge_package.json").read_text())
    bad["merges"][0]["loser_fingerprint"] = "0" * 64
    (sdir2 / "isaac_harmon_merge_package.json").write_text(json.dumps(bad))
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
