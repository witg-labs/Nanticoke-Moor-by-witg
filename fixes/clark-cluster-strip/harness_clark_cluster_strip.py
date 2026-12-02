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

WIKITREE_NOTE = "WikiTree: https://www.wikitree.com/wiki/Clark-93421 (Clark-93421)"
DM = "Document Mention"
MITSAWOKETT = "Documented in primary record: Mitsawokett: A 17th Century Native American Community in Central Delaware"

def build_mock(db):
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
    def rel(rid, a, b, t, cert="confirmed"):
        cur.execute("INSERT INTO relationships VALUES (?,?,?,?,?,?)", (rid, a, b, t, "GEDCOM Family tree linkage", cert))
    def link(lid, per, pid, src):
        cur.execute("INSERT INTO personas VALUES (?,?,?,?,?,?,?)", (per, src, None, "mock", "{}", "harness", "2026-12-02"))
        cur.execute("INSERT INTO person_persona_links VALUES (?,?,?,?,?,?,?)", (lid, per, pid, "accepted", None, "backfill", None))
    for sid in [18, 112, 622, 662, 817, 835, 836, 1251, 1270, 1271]:
        cur.execute("INSERT INTO sources VALUES (?, 'mock source', NULL, 'mock')", (sid,))
    person(9350, "Levin Clark")
    person(10334, "William Russell Wyniaco Clark")
    # 9352 William Aydelott Clark
    person(9352, "William Aydelott Clark", "William", "Aydelott", "", "Clark", None, "30 Nov 1855", "1837 Knox Co IN", WIKITREE_NOTE, "davis_family_gedcom", "Davis Family Tree.ged")
    fact(8716, 9352, "Name", None, None, "William Aydelott Clark", [(8710, 622, None)])
    fact(8718, 9352, "Death", "1837 Knox Co IN", None, None, [(8712, 622, None), (32086, 1271, "Bureau of Vital Statistics, Certificate and Return of Death; Official vital registration recording William Aydelott Clark, deceased 1837 Knox Co IN.")])
    fact(12399, 9352, "Birth", "30 Nov 1855", None, "30 Nov 1855 None", [(16109, 1251, "WikiTree assertion: William Aydelott Clark documented in WikiTree lineage profile Clark-93421."), (32085, 1271, "Civil & Vital Birth Registration; Official vital return recording William Aydelott Clark, born 30 Nov 1855.")])
    fact(12848, 9352, DM, None, "Delmarva Peninsula", "Documented in primary record: Albeda Coker", [(11650, 18, "...Cassius MOSLEY and then to Calvin CLARK. Calvin was born in Millsboro, Sussex Co., DE on 22 October, 1887 , the son of William Clark and Flornece Drain. He b...")])
    fact(14919, 9352, DM, None, "Delmarva Peninsula", "Documented in primary record: Probate-Morgan", [(13721, 817, "...as his surety in the (unclear) sum of two hundred dollars. Warrant of appraisement issued to James W. Downs and William Clark. In this case Frances Morgan, t...")])
    fact(15181, 9352, DM, None, "Delmarva Peninsula", "Documented in primary record: taxlist1.htm", [(13983, 835, "...Little Creek Hundred 1778 Clear complete list Robert Butcher 12 Jacob Butcher 4 Selow Butcher 2 William Coursey 15 William Clark 4 John Cott 6 Willm Consalor...")])
    fact(15227, 9352, DM, None, "Delmarva Peninsula", "Documented in primary record: Tax Lists", [(14029, 836, "...County Rent Rolls , 1681 - 1688 dates are listed day/month/year John Barker...Crosstowne...200 acres...survy'd 1-10-87 William Clark.....800 acres....survy'd...")])
    fact(15270, 9352, DM, None, "Delmarva Peninsula", "Documented in primary record: David Wright", [(14072, 112, "...1889 - ) who married Winona J. Harmon Beth (died as an infant) Ward Wright (never married) Louise Wright who married William Clark They had the following chi...")])
    fact(15534, 9352, DM, None, "Delmarva Peninsula", MITSAWOKETT, [(14336, 662, "...Mitchell Harmon, Gardiner Draine, David P. Street, David R. Street, David Wright, George W. Clark, Elias C. Clark, William Clark, all of whom are residents o...")])
    fact(25223, 9352, "Marriage", None, "Delaware", "Marriage record documented for William Aydelott Clark", [(32087, 1270, "Delaware County Marriage Records, Bonds and Licenses; Marriage record on file for William Aydelott Clark.")])
    # 10336 William Vine Clark Jr (maiden_name artifact "Clark" in the mock, as on live)
    person(10336, "William Vine Clark Jr", "William", "Vine", "Clark", "Clark", "Jr", "30 Nov 1855", "1743 Sussex, Delaware, USA", WIKITREE_NOTE + " [Suffix 'Jr' realigned from surname field]", "davis_family_gedcom", "Davis Family Tree.ged")
    fact(9635, 10336, "Name", None, None, "William Vine Clark Jr.", [(9629, 622, None)])
    fact(9637, 10336, "Death", "1743 Sussex, Delaware, USA", None, None, [(9631, 622, None), (33654, 1271, "Bureau of Vital Statistics, Certificate and Return of Death; Official vital registration recording William Vine Clark Jr, deceased 1743 Sussex, Delaware, USA.")])
    fact(12445, 10336, "Birth", "30 Nov 1855", None, "30 Nov 1855 None", [(16155, 1251, "WikiTree assertion: William Vine Clark Jr documented in WikiTree lineage profile Clark-93421."), (33653, 1271, "Civil & Vital Birth Registration; Official vital return recording William Vine Clark Jr, born 30 Nov 1855.")])
    fact(12850, 10336, DM, None, "Delmarva Peninsula", "Documented in primary record: Albeda Coker", [(11652, 18, "...Cassius MOSLEY and then to Calvin CLARK. Calvin was born in Millsboro, Sussex Co., DE on 22 October, 1887 , the son of William Clark and Flornece Drain. He b...")])
    fact(14921, 10336, DM, None, "Delmarva Peninsula", "Documented in primary record: Probate-Morgan", [(13723, 817, "...as his surety in the (unclear) sum of two hundred dollars. Warrant of appraisement issued to James W. Downs and William Clark. In this case Frances Morgan, t...")])
    fact(15188, 10336, DM, None, "Delmarva Peninsula", "Documented in primary record: taxlist1.htm", [(13990, 835, "...Little Creek Hundred 1778 Clear complete list Robert Butcher 12 Jacob Butcher 4 Selow Butcher 2 William Coursey 15 William Clark 4 John Cott 6 Willm Consalor...")])
    fact(15237, 10336, DM, None, "Delmarva Peninsula", "Documented in primary record: Tax Lists", [(14039, 836, "...County Rent Rolls , 1681 - 1688 dates are listed day/month/year John Barker...Crosstowne...200 acres...survy'd 1-10-87 William Clark.....800 acres....survy'd...")])
    fact(15271, 10336, DM, None, "Delmarva Peninsula", "Documented in primary record: David Wright", [(14073, 112, "...1889 - ) who married Winona J. Harmon Beth (died as an infant) Ward Wright (never married) Louise Wright who married William Clark They had the following chi...")])
    fact(15543, 10336, DM, None, "Delmarva Peninsula", MITSAWOKETT, [(14345, 662, "...Mitchell Harmon, Gardiner Draine, David P. Street, David R. Street, David Wright, George W. Clark, Elias C. Clark, William Clark, all of whom are residents o...")])
    fact(25940, 10336, "Marriage", None, "Delaware", "Marriage record documented for William Vine Clark Jr", [(33655, 1270, "Delaware County Marriage Records, Bonds and Licenses; Marriage record on file for William Vine Clark Jr.")])
    # 10337 William CLARKE Esq
    person(10337, "William CLARKE Esq", "William", "CLARKE", "Clark", "CLARKE", None, "30 Nov 1855", "24 April 1705 Lewes Hundred, Sussex, Delaware, USA", WIKITREE_NOTE, "davis_family_gedcom", "Davis Family Tree.ged")
    fact(9638, 10337, "Name", None, None, "William CLARKE Esq.", [(9632, 622, None)])
    fact(9640, 10337, "Death", "24 April 1705 Lewes Hundred, Sussex, Delaware, USA", None, None, [(9634, 622, None), (33657, 1271, "Bureau of Vital Statistics, Certificate and Return of Death; Official vital registration recording William CLARKE Esq, deceased 24 April 1705 Lewes Hundred, Sus...")])
    fact(12446, 10337, "Birth", "30 Nov 1855", None, "30 Nov 1855 None", [(16156, 1251, "WikiTree assertion: William CLARKE Esq documented in WikiTree lineage profile Clark-93421."), (33656, 1271, "Civil & Vital Birth Registration; Official vital return recording William CLARKE Esq, born 30 Nov 1855.")])
    fact(14922, 10337, DM, None, "Delmarva Peninsula", "Documented in primary record: Probate-Morgan", [(13724, 817, "...as his surety in the (unclear) sum of two hundred dollars. Warrant of appraisement issued to James W. Downs and William Clark. In this case Frances Morgan, t...")])
    fact(15238, 10337, DM, None, "Delmarva Peninsula", "Documented in primary record: Tax Lists", [(14040, 836, "...County Rent Rolls , 1681 - 1688 dates are listed day/month/year John Barker...Crosstowne...200 acres...survy'd 1-10-87 William Clark.....800 acres....survy'd...")])
    fact(15544, 10337, DM, None, "Delmarva Peninsula", MITSAWOKETT, [(14346, 662, "...Mitchell Harmon, Gardiner Draine, David P. Street, David R. Street, David Wright, George W. Clark, Elias C. Clark, William Clark, all of whom are residents o...")])
    fact(25941, 10337, "Marriage", None, "Delaware", "Marriage record documented for William CLARKE Esq", [(33658, 1270, "Delaware County Marriage Records, Bonds and Licenses; Marriage record on file for William CLARKE Esq.")])
    # Relationships (all gated unchanged)
    rel(3435, 9352, 9350, "child_of")
    rel(3641, 10336, 10337, "child_of")
    rel(3647, 10334, 10336, "child_of")
    # Photos 776 and 1918 sit on all three profiles (spotted follow-up; untouched)
    for row_id, pid, photo_id, primary in [(204985, 9352, 776, 1), (205896, 9352, 1918, 0), (206624, 10336, 1918, 0), (207675, 10336, 776, 1), (205662, 10337, 776, 1), (207633, 10337, 1918, 0)]:
        cur.execute("INSERT INTO person_photos VALUES (?,?,?,?,?)", (row_id, pid, photo_id, 1.0, primary))
    for lid, src in [(17630, 18), (17631, 112), (17632, 622), (17633, 662), (17634, 817), (17635, 835), (17636, 836), (17637, 1251), (17638, 1270), (17639, 1271)]:
        link(lid, lid, 9352, src)
    for lid, src in [(19311, 18), (19312, 112), (19313, 622), (19314, 662), (19315, 817), (19316, 835), (19317, 836), (19318, 1251), (19319, 1270), (19320, 1271)]:
        link(lid, lid, 10336, src)
    for lid, src in [(19321, 622), (19322, 662), (19323, 817), (19324, 836), (19325, 1251), (19326, 1270), (19327, 1271)]:
        link(lid, lid, 10337, src)
    con.commit()
    con.close()

def run_apply(script_dir, db):
    env = dict(os.environ)
    env["CLARK_DB"] = str(db)
    return subprocess.run([sys.executable, str(script_dir / "apply_clark_cluster_strip.py")], capture_output=True, text=True, env=env)

def main():
    spec = json.loads((HERE / "clark_cluster_strip_package.json").read_text())
    tmp = Path(tempfile.mkdtemp(prefix="clark-harness-"))
    sdir = tmp / "fixes" / "clark-cluster-strip"
    sdir.mkdir(parents=True)
    shutil.copyfile(str(HERE / "apply_clark_cluster_strip.py"), str(sdir / "apply_clark_cluster_strip.py"))
    db = tmp / "mock.db"
    build_mock(db)
    con = sqlite3.connect(str(db))
    cur = con.cursor()
    base = {t: cur.execute("SELECT COUNT(*) FROM " + t).fetchone()[0] for t in TABLES}
    mspec = json.loads(json.dumps(spec))
    mspec["baseline"] = base
    post = dict(base)
    post["facts"] = base["facts"] - len(spec["facts_detach"])
    post["citations"] = base["citations"] - sum(len(d["citations"]) for d in spec["facts_detach"])
    mspec["post"] = post
    for pid_s in mspec["fingerprints"]:
        mspec["fingerprints"][pid_s] = fingerprint(cur, int(pid_s))
    (sdir / "clark_cluster_strip_package.json").write_text(json.dumps(mspec))
    links_before = {pid: sorted(x[0] for x in cur.execute("SELECT link_id FROM person_persona_links WHERE person_id=?", (pid,))) for pid in (9352, 10336, 10337)}
    con.close()
    r = run_apply(sdir, db)
    print(r.stdout)
    check("apply exits 0 on mock", r.returncode == 0 and "APPLIED" in r.stdout)
    con = sqlite3.connect(str(db))
    cur = con.cursor()
    got = {t: cur.execute("SELECT COUNT(*) FROM " + t).fetchone()[0] for t in TABLES}
    check("post counts match re-armed spec (facts -18, citations -21)", got == post and post["facts"] == base["facts"] - 18 and post["citations"] == base["citations"] - 21)
    facts_ok = all(sorted(x[0] for x in cur.execute("SELECT fact_id FROM facts WHERE person_id=?", (int(pid),))) == sorted(w["facts"]) for pid, w in spec["after"].items() if pid.isdigit())
    check("fact sets match spec after-state (3 facts per profile)", facts_ok)
    cit_ok = all(sorted(x[0] for x in cur.execute("SELECT citation_id FROM citations WHERE fact_id=?", (int(fid),))) == sorted(want) for fid, want in spec["after"]["fact_citations"].items())
    check("kept facts' citation sets exact", cit_ok)
    gone_f = cur.execute("SELECT COUNT(*) FROM facts WHERE fact_id IN (" + ",".join(str(d["fact_id"]) for d in spec["facts_detach"]) + ")").fetchone()[0]
    all_cits = [c for d in spec["facts_detach"] for c in d["citations"]]
    gone_c = cur.execute("SELECT COUNT(*) FROM citations WHERE citation_id IN (" + ",".join(str(c) for c in all_cits) + ")").fetchone()[0]
    check("all 18 detached facts and their 21 citations absent from DB", gone_f == 0 and gone_c == 0 and len(all_cits) == 21)
    check("NULL-evidence citation survives on kept fact 8716", cur.execute("SELECT COUNT(*) FROM citations WHERE citation_id=8710 AND fact_id=8716 AND evidence_text IS NULL").fetchone()[0] == 1)
    rows = {pid: cur.execute("SELECT name, birth_info, death_info FROM persons WHERE person_id=?", (pid,)).fetchone() for pid in (9352, 10336, 10337)}
    want_rows = {9352: ("William Aydelott Clark", "", "1837 Knox Co IN"), 10336: ("William Vine Clark Jr", "", "1743 Sussex, Delaware, USA"), 10337: ("William CLARKE Esq", "", "24 April 1705 Lewes Hundred, Sussex, Delaware, USA")}
    check("birth_info cleared on all three; names and death_info unchanged", all((rows[p][0], rows[p][1] or "", rows[p][2]) == want_rows[p] for p in want_rows))
    check("10336 maiden_name artifact untouched", cur.execute("SELECT maiden_name FROM persons WHERE person_id=10336").fetchone()[0] == "Clark")
    rels_ok = all(sorted(x[0] for x in cur.execute("SELECT id FROM relationships WHERE person_a_id=? OR person_b_id=?", (int(pid), int(pid)))) == sorted(w) for pid, w in spec["row_gates"].items())
    check("relationship rows untouched (3435, 3641, 3647 exact sets)", rels_ok and cur.execute("SELECT COUNT(*) FROM relationships").fetchone()[0] == 3)
    photos_ok = all(cur.execute("SELECT person_id, photo_id, is_primary FROM person_photos WHERE id=?", (p["row_id"],)).fetchone() == (p["person_id"], p["photo_id"], p["is_primary"]) for p in spec["photos_untouched"])
    check("all 6 person_photos rows untouched (photos 776/1918 still on all three)", photos_ok)
    links_after = {pid: sorted(x[0] for x in cur.execute("SELECT link_id FROM person_persona_links WHERE person_id=?", (pid,))) for pid in (9352, 10336, 10337)}
    check("persona links untouched (10/10/7, exact id sets)", links_after == links_before)
    notes_ok = all("[Clark cluster strip package 2026-12-02" in (cur.execute("SELECT notes FROM persons WHERE person_id=?", (pid,)).fetchone()[0] or "") and WIKITREE_NOTE in (cur.execute("SELECT notes FROM persons WHERE person_id=?", (pid,)).fetchone()[0] or "") for pid in (9352, 10336, 10337))
    check("strip note markers present on all three; WikiTree note retained", notes_ok)
    reg_path = sdir / "clark_cluster_strip_register.json"
    reg = json.loads(reg_path.read_text()) if reg_path.exists() else {}
    det = reg.get("facts_detached", [])
    det_ids = sorted(e["fact"]["fact_id"] for e in det)
    det_cits = sorted(c["citation_id"] for e in det for c in e["citations"])
    check("register records all 18 detached facts in full with citations and reason", det_ids == sorted(d["fact_id"] for d in spec["facts_detach"]) and det_cits == sorted(all_cits) and all(e.get("reason") for e in det))
    bic = reg.get("birth_info_changes", [])
    check("register records the 3 birth_info changes from '30 Nov 1855' to ''", sorted(e["person_id"] for e in bic) == [9352, 10336, 10337] and all(e["from"] == "30 Nov 1855" and e["to"] == "" for e in bic))
    check("register carries the 2 spotted follow-ups", len(reg.get("spotted_followups", [])) == 2)
    con.close()
    r2 = run_apply(sdir, db)
    check("second run is idempotent (ALREADY APPLIED, exit 0)", r2.returncode == 0 and "ALREADY APPLIED" in r2.stdout)
    # Negative test: corrupt a fingerprint in a fresh mock and spec copy; apply must abort and change nothing.
    tmp2 = Path(tempfile.mkdtemp(prefix="clark-harness-neg-"))
    sdir2 = tmp2 / "fixes" / "clark-cluster-strip"
    sdir2.mkdir(parents=True)
    shutil.copyfile(str(HERE / "apply_clark_cluster_strip.py"), str(sdir2 / "apply_clark_cluster_strip.py"))
    db2 = tmp2 / "mock.db"
    build_mock(db2)
    bad = json.loads((sdir / "clark_cluster_strip_package.json").read_text())
    bad["fingerprints"]["10336"] = "0" * 64
    (sdir2 / "clark_cluster_strip_package.json").write_text(json.dumps(bad))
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
