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
DOSSIER = "Family Group Record: Enumerated in family dossier HarmonIsaacW&SarahSockum.htm"
GEDCOM = "GEDCOM Family tree linkage"

def build_mock(db):
    con = sqlite3.connect(str(db))
    cur = con.cursor()
    for s in SCHEMA:
        cur.execute(s)
    def person(pid, name, notes=""):
        cur.execute("INSERT INTO persons VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)", (pid, name, "", "", "", "", None, None, None, notes, "mock", "mock", 3))
    def fact(fid, pid, ftype, date, value, cits):
        cur.execute("INSERT INTO facts VALUES (?,?,?,?,?,?,?)", (fid, pid, ftype, date, None, value, None))
        for cid, src, text in cits:
            cur.execute("INSERT INTO citations VALUES (?,?,?,?)", (cid, fid, src, text))
    def rel(rid, a, b, t, ev):
        cur.execute("INSERT INTO relationships VALUES (?,?,?,?,?,?)", (rid, a, b, t, ev, "confirmed"))
    def link(lid, per, pid, src):
        cur.execute("INSERT INTO personas VALUES (?,?,?,?,?,?,?)", (per, src, None, "mock", "{}", "harness", "2026-12-02"))
        cur.execute("INSERT INTO person_persona_links VALUES (?,?,?,?,?,?,?)", (lid, per, pid, "accepted", None, "backfill", None))
    for sid in [15, 111, 360, 569, 622, 644, 751, 843, 857, 860, 862, 1148, 1270, 1271, 1280, 1281]:
        cur.execute("INSERT INTO sources VALUES (?,?,NULL,'mock')", (sid, "Source " + str(sid)))
    for pid in [5921, 5963, 5964, 5971, 5973, 5977, 5978, 5979, 5839, 9270, 9666, 9667, 9668, 9669, 10251, 10252, 10253, 10254]:
        person(pid, "Counterpart " + str(pid))
    # Profile A: 5920 Sarah Jane Sockum Harmon (1923-2011), carrying the cross-attached layer
    person(5920, "Sarah Jane Sockum Harmon", notes="Ingested from HarmonIsaacW&SarahSockum.htm | Buried at Harmony Cemetery (Verified via FindAGrave https://www.findagrave.com/memorial/41176418/sarah-c-harmon)")
    fact(5148, 5920, "Name", None, "Sarah Jane Sockum Harmon", [(5142, 360, None), (999001, None, "mock NULL-source citation")])
    fact(5149, 5920, "Birth", "5 Jun 1923", None, [(5143, 360, None), (26028, 1270, "mock birth registration")])
    fact(5150, 5920, "Death", "12 Apr 2011 (aged 87)", None, [(5144, 360, None), (26029, 1270, "mock death registration")])
    fact(12182, 5920, "Burial", "1 Aug 1931", "buried 1 Aug 1931 in Bethel Cemetery", [(15892, 1148, "Memorial assertion: Sarah Jane Sockum Harmon documented in FindAGrave Memorial #41176418.")])
    fact(14431, 5920, "Document Mention", None, "Documented in primary record: Obits- Mosley", [(13233, 751, "...Mrs. Sarah Harmon of Bridgeton, N.J....")])
    fact(15435, 5920, "Document Mention", None, "Documented in primary record: Mitsawokett", [(14237, 843, "mock mention")])
    fact(21964, 5920, "Census", "1930", "Enumerated in 1930 US Federal Census", [(26030, 860, "mock 1930 census"), (26031, 862, "mock 1950 census")])
    fact(21965, 5920, "Social Security Application", "1923", "Social Security Account Application (Form SS-5) on file for Sarah Jane Sockum Harmon", [(26032, 1281, "mock NUMIDENT")])
    fact(21966, 5920, "Marriage", None, "Marriage record documented for Sarah Jane Sockum Harmon", [(26033, 1270, "mock marriage record")])
    # Profile B: 10214 Sarah Jane Sockum (1837-1908), the rightful owner of the family layer
    person(10214, "Sarah Jane Sockum", notes="")
    fact(9563, 10214, "Name", None, "Sarah Jane Sockum", [(9557, 622, None)])
    fact(9564, 10214, "Birth", "1837 Sussex Co, Delaware", None, [(9558, 622, None), (33537, 1271, "mock birth registration")])
    fact(9565, 10214, "Death", "19 February 1908 Millsboro, Delaware, USA", None, [(9559, 622, None), (33538, 1270, "mock death registration")])
    fact(13844, 10214, "Document Mention", None, "Documented in primary record: Rebecca Jackson", [(12646, 644, "...Levin T. HARMON , the son of Isaac Harmon and Sarah Sockum...")])
    fact(14548, 10214, "Document Mention", None, "Documented in primary record: Main Page", [(13350, 569, "mock mention")])
    fact(15087, 10214, "Document Mention", None, "Documented in primary record: Sockum", [(13889, 111, "mock mention")])
    fact(15705, 10214, "Racial Classification", "1850", "Enumerated as 'M' (Mulatto), age 13", [(14507, 15, "1850 Census: Sockum, Sarah")])
    fact(25894, 10214, "Census", "1840", "Enumerated in 1840 US Federal Census", [(33539, 1280, "mock 1840 census"), (33540, 857, "mock 1900 census")])
    fact(25895, 10214, "Marriage", None, "Marriage record documented for Sarah Jane Sockum", [(33541, 1270, "mock marriage record")])
    # 5920's 16 relationship rows (the cross-attached dossier layer)
    rel(30748, 5920, 5921, "spouse", DOSSIER)
    rel(30749, 5921, 5920, "spouse", DOSSIER)
    rel(30750, 5963, 5920, "child_of", DOSSIER)
    rel(30751, 5920, 5963, "parent_of", DOSSIER)
    rel(30752, 5964, 5920, "child_of", DOSSIER)
    rel(30753, 5920, 5964, "parent_of", DOSSIER)
    rel(30754, 5971, 5920, "child_of", DOSSIER)
    rel(30755, 5920, 5971, "parent_of", DOSSIER)
    rel(30756, 5973, 5920, "child_of", DOSSIER)
    rel(30757, 5920, 5973, "parent_of", DOSSIER)
    rel(30758, 5977, 5920, "child_of", DOSSIER)
    rel(30759, 5920, 5977, "parent_of", DOSSIER)
    rel(30760, 5978, 5920, "child_of", DOSSIER)
    rel(30761, 5920, 5978, "parent_of", DOSSIER)
    rel(30762, 5979, 5920, "child_of", DOSSIER)
    rel(30763, 5920, 5979, "parent_of", DOSSIER)
    # 10214's 13 relationship rows (her own stored layer)
    rel(516, 10214, 9666, "child_of", GEDCOM)
    rel(1026, 5921, 10214, "spouse", "GEDCOM Family @F94@ marriage")
    rel(1028, 9667, 10214, "child_of", GEDCOM)
    rel(1030, 5977, 10214, "child_of", GEDCOM)
    rel(1034, 5964, 10214, "child_of", GEDCOM)
    rel(1036, 5839, 10214, "child_of", GEDCOM)
    rel(1038, 10254, 10214, "child_of", GEDCOM)
    rel(1040, 10251, 10214, "child_of", GEDCOM)
    rel(1044, 9669, 10214, "child_of", GEDCOM)
    rel(1046, 10253, 10214, "child_of", GEDCOM)
    rel(1048, 10252, 10214, "child_of", GEDCOM)
    rel(1050, 9270, 10214, "child_of", GEDCOM)
    rel(1052, 9668, 10214, "child_of", GEDCOM)
    # Persona links: 8 on 5920, 9 on 10214
    for lid, src in [(11646, 360), (11647, 751), (11648, 843), (11649, 860), (11650, 862), (11651, 1148), (11652, 1270), (11653, 1281)]:
        link(lid, lid, 5920, src)
    for lid, src in [(19175, 15), (19176, 111), (19177, 569), (19178, 622), (19179, 644), (19180, 857), (19181, 1270), (19182, 1271), (19183, 1280)]:
        link(lid, lid, 10214, src)
    con.commit()
    con.close()

def run_apply(script_dir, db):
    env = dict(os.environ)
    env["SOCKUM_DB"] = str(db)
    return subprocess.run([sys.executable, str(script_dir / "apply_sockum_disentangle.py")], capture_output=True, text=True, env=env)

def main():
    spec = json.loads((HERE / "sockum_disentangle_package.json").read_text())
    shipped_md5 = hashlib.md5((HERE / "sockum_disentangle_package.json").read_bytes()).hexdigest()
    tmp = Path(tempfile.mkdtemp(prefix="sockum-harness-"))
    sdir = tmp / "fixes" / "sockum-disentangle"
    sdir.mkdir(parents=True)
    shutil.copyfile(str(HERE / "apply_sockum_disentangle.py"), str(sdir / "apply_sockum_disentangle.py"))
    db = tmp / "mock.db"
    build_mock(db)
    con = sqlite3.connect(str(db))
    cur = con.cursor()
    base = {t: cur.execute("SELECT COUNT(*) FROM " + t).fetchone()[0] for t in TABLES}
    mspec = json.loads(json.dumps(spec))
    mspec["baseline"] = base
    post = dict(base)
    post["facts"] = base["facts"] - len(spec["facts_delete"])
    post["citations"] = base["citations"] - len(spec["citations_delete"])
    post["relationships"] = base["relationships"] - len(spec["relationships_delete"])
    mspec["post"] = post
    mspec["fingerprints"] = {str(spec["profile_a"]): fingerprint(cur, spec["profile_a"]), str(spec["profile_b"]): fingerprint(cur, spec["profile_b"])}
    (sdir / "sockum_disentangle_package.json").write_text(json.dumps(mspec))
    con.close()
    r = run_apply(sdir, db)
    print(r.stdout)
    check("apply exits 0 on mock", r.returncode == 0 and "APPLIED" in r.stdout)
    con = sqlite3.connect(str(db))
    cur = con.cursor()
    got = {t: cur.execute("SELECT COUNT(*) FROM " + t).fetchone()[0] for t in TABLES}
    check("post counts match re-armed spec", got == post)
    check("profile 5920 has zero relationship rows after", cur.execute("SELECT COUNT(*) FROM relationships WHERE person_a_id=5920 OR person_b_id=5920").fetchone()[0] == 0)
    check("profile 10214 has 23 relationship rows after", cur.execute("SELECT COUNT(*) FROM relationships WHERE person_a_id=10214 OR person_b_id=10214").fetchone()[0] == 23)
    check("deleted duplicate rows are gone", cur.execute("SELECT COUNT(*) FROM relationships WHERE id IN (30748, 30749, 30752, 30753, 30758, 30759)").fetchone()[0] == 0)
    check("re-pointed rows now join the children to 10214", cur.execute("SELECT COUNT(*) FROM relationships WHERE id IN (30750, 30751, 30754, 30755, 30756, 30757, 30760, 30761, 30762, 30763) AND (person_a_id=10214 OR person_b_id=10214)").fetchone()[0] == 10)
    check("10214's pre-existing links (spouse 1026, Levin 1034, Eunice 1030) untouched", cur.execute("SELECT COUNT(*) FROM relationships WHERE (id=1026 AND person_a_id=5921 AND person_b_id=10214) OR (id=1034 AND person_a_id=5964 AND person_b_id=10214) OR (id=1030 AND person_a_id=5977 AND person_b_id=10214)").fetchone()[0] == 3)
    f_a = sorted(x[0] for x in cur.execute("SELECT fact_id FROM facts WHERE person_id=5920"))
    check("profile 5920 fact set after detach, NULL-source citation carried on surviving fact", f_a == sorted(spec["facts_after_a"]) and cur.execute("SELECT COUNT(*) FROM citations WHERE citation_id=999001 AND fact_id=5148 AND source_id IS NULL").fetchone()[0] == 1)
    check("detached facts and their citations deleted", cur.execute("SELECT COUNT(*) FROM facts WHERE fact_id IN (12182, 14431)").fetchone()[0] == 0 and cur.execute("SELECT COUNT(*) FROM citations WHERE citation_id IN (15892, 13233)").fetchone()[0] == 0)
    n_a = cur.execute("SELECT notes FROM persons WHERE person_id=5920").fetchone()[0] or ""
    n_b = cur.execute("SELECT notes FROM persons WHERE person_id=10214").fetchone()[0] or ""
    check("disentangle notes appended exactly once on both profiles", n_a.count("[Sockum disentangle package 2026-12-02") == 1 and n_b.count("[Sockum disentangle package 2026-12-02") == 1)
    check("persona links untouched on both profiles", cur.execute("SELECT COUNT(*) FROM person_persona_links WHERE person_id=5920").fetchone()[0] == 8 and cur.execute("SELECT COUNT(*) FROM person_persona_links WHERE person_id=10214").fetchone()[0] == 9)
    reg_path = sdir / "sockum_disentangle_register.json"
    reg = json.loads(reg_path.read_text()) if reg_path.exists() else {"disentangle": {}}
    d = reg.get("disentangle", {})
    check("register records all deleted/re-pointed rows and detached facts", len(d.get("relationships_deleted", [])) == 6 and len(d.get("relationships_repointed", [])) == 10 and len(d.get("facts_deleted", [])) == 2 and len(d.get("citations_deleted", [])) == 2 and all("before" in x and "after" in x for x in d.get("relationships_repointed", [])))
    con.close()
    r2 = run_apply(sdir, db)
    check("second run is idempotent (ALREADY APPLIED, exit 0)", r2.returncode == 0 and "ALREADY APPLIED" in r2.stdout)
    con = sqlite3.connect(str(db))
    n_a2 = con.execute("SELECT notes FROM persons WHERE person_id=5920").fetchone()[0] or ""
    con.close()
    check("notes not duplicated by the second run", n_a2.count("[Sockum disentangle package 2026-12-02") == 1)
    check("shipped package JSON untouched by the harness", hashlib.md5((HERE / "sockum_disentangle_package.json").read_bytes()).hexdigest() == shipped_md5)
    # Negative test: corrupt a fingerprint in a fresh mock and spec copy; apply must abort and change nothing.
    tmp2 = Path(tempfile.mkdtemp(prefix="sockum-harness-neg-"))
    sdir2 = tmp2 / "fixes" / "sockum-disentangle"
    sdir2.mkdir(parents=True)
    shutil.copyfile(str(HERE / "apply_sockum_disentangle.py"), str(sdir2 / "apply_sockum_disentangle.py"))
    db2 = tmp2 / "mock.db"
    build_mock(db2)
    bad = json.loads((sdir / "sockum_disentangle_package.json").read_text())
    bad["fingerprints"][str(spec["profile_a"])] = "0" * 64
    (sdir2 / "sockum_disentangle_package.json").write_text(json.dumps(bad))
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
