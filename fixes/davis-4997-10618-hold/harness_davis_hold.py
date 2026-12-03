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

BRIEFED_COUNTS = {"persons": 3845, "facts": 25901, "citations": 35485, "relationships": 3917, "sources": 2716, "person_photos": 3209, "person_obituaries": 122, "personas": 23476, "person_persona_links": 23476}

# 4997 evidence texts, exactly as printed in the 2026-12-02 cluster audit.
BIRTH_4997 = "Civil & Vital Birth Registration; Official vital return recording William Henry Davis, born abt 1768."
DEATH_4997 = "Bureau of Vital Statistics, Certificate and Return of Death; Official vital registration recording William Henry Davis, deceased unknown."
C1790_4997 = "1790 United States Federal Census Schedule; Population schedule enumeration record for William Henry Davis in Delmarva."
C1840_4997 = "1840 United States Federal Census Schedule; Population schedule enumeration record for William Henry Davis in Delmarva."
MARR_4997 = "Delaware County Marriage Records, Bonds and Licenses; Marriage record on file for William Henry Davis."
# 10618 evidence texts (GEDCOM name form), exactly as printed in the cluster audit.
BIRTH_10618 = "Civil & Vital Birth Registration; Official vital return recording William H Davis, born abt 1768."
DEATH_10618 = "Bureau of Vital Statistics, Certificate and Return of Death; Official vital registration recording William H Davis, deceased unknown."
C1790_10618 = "1790 United States Federal Census Schedule; Population schedule enumeration record for William H Davis in Delmarva."
C1840_10618 = "1840 United States Federal Census Schedule; Population schedule enumeration record for William H Davis in Delmarva."
MARR_10618 = "Delaware County Marriage Records, Bonds and Licenses; Marriage record on file for William H Davis."
# 10618's current notes: the disentangle note the 2026-12-02 disentangle package appended.
DISENTANGLE_NOTE = "[10618 disentangle package 2026-12-02: this profile carried the William H Davis layer twice over plus a third, distinctly named layer. The duplicate third triple (facts 9984, 9985, 9986) was detached to the package register and deleted. The William A Davis triple (facts 8591, 8592, 8593) was split out to a new profile, William A Davis. What remains here is the William H Davis layer: facts 8200, 8201, 8202, 26196, 26197, with all seven relationship rows and both photo attachments unchanged. The probable-duplicate question between this profile and 4997 (William Henry Davis) stays open pending a record. See the package register.]"
NOTES_4997 = "Ingested from DavisWilliamHenry.htm"
NOTES_12066 = "[Created by split package 2026-12-02 from profile 10618.] This profile carries the William A Davis layer split out of profile 10618 (William H Davis) per the 2026-12-02 ruling, because that layer carries a distinct name form (William A Davis) inside a profile that otherwise carries the William H Davis layer twice over. No relationship or photo was attributed to this layer, and none is asserted here. Whether William A Davis is a separate man or a mis-initialed rendering of William H Davis is unproven."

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
    def rel(rid, a, b, t, ev, cert="confirmed"):
        cur.execute("INSERT INTO relationships VALUES (?,?,?,?,?,?)", (rid, a, b, t, ev, cert))
    for sid in [286, 297, 622, 855, 857, 1270, 1271, 1275, 1280, 1281, 1843]:
        cur.execute("INSERT INTO sources VALUES (?, 'mock source', NULL, 'mock')", (sid,))
    # Relationship endpoints.
    person(10136, "Lillie Roma Wright")
    person(10815, "Charles Morris Charlie Davis")
    person(10620, "Annie C Davis")
    person(11132, "Nancy J Carmean")
    person(8891, "George F. Davis")
    person(8892, "Sarah J Davis")
    # 4997 William Henry Davis: exact audited live values (facts, citations, person row).
    person(4997, "William Henry Davis", first=".", middle="William Henry", maiden="", married="Davis", suffix=None,
           birth="abt 1768", death="unknown", notes=NOTES_4997, dataset="mitsawokett_delaware", page="DavisWilliamHenry.htm", level=3)
    fact(4282, 4997, "Name", None, None, "William Henry Davis", [(4276, 297, None)])
    fact(4283, 4997, "Birth", "abt 1768", None, None, [(4277, 297, None), (24517, 1271, BIRTH_4997)])
    fact(4284, 4997, "Death", "unknown", None, None, [(4278, 297, None), (24518, 1270, DEATH_4997)])
    fact(4331, 4997, "Name", None, None, ". William Henry Davis", [(4325, 297, None)])
    fact(4332, 4997, "Birth", "abt 1768", None, None, [(4326, 297, None)])
    fact(4333, 4997, "Death", "unknown", None, None, [(4327, 297, None)])
    fact(21036, 4997, "Census", "1790", "Delaware / Delmarva Peninsula", "Enumerated in 1790 US Federal Census", [(24519, 1275, C1790_4997), (24520, 1280, C1840_4997)])
    fact(21037, 4997, "Marriage", None, "Delaware", "Marriage record documented for William Henry Davis", [(24521, 1270, MARR_4997)])
    # 10618 William H Davis: exact current shape after the disentangle (5 facts, disentangle note in place).
    person(10618, "William H Davis", first="William", middle="H", maiden="Gusie", married="Davis", suffix=None,
           birth="abt 1768", death="unknown", notes=DISENTANGLE_NOTE, dataset="davis_family_gedcom", page="Davis Family Tree.ged", level=3)
    fact(8200, 10618, "Name", None, None, "William H. Davis", [(8194, 622, None)])
    fact(8201, 10618, "Birth", "abt 1768", None, None, [(8195, 622, None), (34236, 1271, BIRTH_10618)])
    fact(8202, 10618, "Death", "unknown", None, None, [(8196, 622, None), (34237, 1270, DEATH_10618)])
    fact(26196, 10618, "Census", "1790", "Delaware / Delmarva Peninsula", "Enumerated in 1790 US Federal Census", [(34238, 1275, C1790_10618), (34239, 1280, C1840_10618)])
    fact(26197, 10618, "Marriage", None, "Delaware", "Marriage record documented for William H Davis", [(34240, 1270, MARR_10618)])
    rel(3768, 10136, 10618, "spouse", "GEDCOM Family @F448@ marriage")
    rel(3923, 10618, 10815, "child_of", "GEDCOM Family tree linkage")
    rel(3957, 10620, 10618, "child_of", "GEDCOM Family tree linkage")
    rel(31856, 10618, 11132, "spouse", "Davis Family Tree GEDCOM family marriage record")
    rel(31857, 10618, 8891, "parent_of", "Davis Family Tree GEDCOM parent-child record")
    rel(31858, 10618, 8892, "parent_of", "Davis Family Tree GEDCOM parent-child record")
    rel(31859, 10618, 10620, "parent_of", "Davis Family Tree GEDCOM parent-child record")
    cur.execute("INSERT INTO person_photos VALUES (204879, 10618, 688, 1.0, 1)")
    cur.execute("INSERT INTO person_photos VALUES (206203, 10618, 690, 1.0, 0)")
    for lid, src, nm in [(20068, 622, "William H. Davis"), (20069, 1270, "William H Davis"), (20070, 1271, "William H Davis"), (20071, 1275, "William H Davis"), (20072, 1280, "William H Davis")]:
        cur.execute("INSERT INTO personas VALUES (?,?,?,?,?,?,?)", (lid, src, None, nm, "{}", "backfill", "2026-11-30"))
        cur.execute("INSERT INTO person_persona_links VALUES (?,?,?,?,?,?,?)", (lid, lid, 10618, "accepted", None, "backfill", None))
    # Bystander 4867 William Henry Davis Jr (1900-1973); fingerprint re-armed from the mock.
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
    # Bystander 12066 William A Davis (created by the disentangle; fact set gated).
    person(12066, "William A Davis", first="William", middle="A", maiden="", married="Davis", suffix=None,
           birth="abt 1768", death="unknown", notes=NOTES_12066, dataset="davis_family_gedcom", page="Davis Family Tree.ged", level=1)
    fact(8591, 12066, "Name", None, None, "William A Davis", [(8585, 622, None)])
    fact(8592, 12066, "Birth", "abt 1768", None, None, [(8586, 622, None), (37701, 1271, BIRTH_10618)])
    fact(8593, 12066, "Death", "unknown", None, None, [(8587, 622, None)])
    con.commit()
    con.close()

def run_apply(script_dir, db):
    env = dict(os.environ)
    env["DAVISHOLD_DB"] = str(db)
    return subprocess.run([sys.executable, str(script_dir / "apply_davis_hold.py")], capture_output=True, text=True, env=env)

def person_row(cur, pid):
    cur.execute("SELECT * FROM persons WHERE person_id=?", (pid,))
    cols = [d[0] for d in cur.description]
    r = cur.fetchone()
    return dict(zip(cols, r)) if r else None

def main():
    spec = json.loads((HERE / "davis_4997_10618_hold_package.json").read_text())
    check("shipped spec baseline matches the briefed live counts", spec["baseline"] == BRIEFED_COUNTS)
    check("shipped spec post-state equals the baseline (notes-only package)", spec["post"] == spec["baseline"])
    tmp = Path(tempfile.mkdtemp(prefix="davis-hold-harness-"))
    sdir = tmp / "fixes" / "davis-4997-10618-hold"
    sdir.mkdir(parents=True)
    shutil.copyfile(str(HERE / "apply_davis_hold.py"), str(sdir / "apply_davis_hold.py"))
    db = tmp / "mock.db"
    build_mock(db)
    con = sqlite3.connect(str(db))
    cur = con.cursor()
    check("mock 4997 fingerprint equals the shipped (live-armed) fingerprint", fingerprint(cur, 4997) == spec["fingerprints"]["4997"])
    fp10618_mock = fingerprint(cur, 10618)
    base = {t: cur.execute("SELECT COUNT(*) FROM " + t).fetchone()[0] for t in TABLES}
    row4997_before = person_row(cur, 4997)
    row10618_before = person_row(cur, 10618)
    con.close()
    # Re-arm counts and the 4867 bystander fingerprint from the mock; 4997's
    # shipped fingerprint stays as armed (verified equal above).
    mspec = json.loads(json.dumps(spec))
    mspec["baseline"] = base
    mspec["post"] = dict(base)
    con = sqlite3.connect(str(db))
    cur = con.cursor()
    mspec["fingerprints"]["4867"] = fingerprint(cur, 4867)
    fp4867_mock = mspec["fingerprints"]["4867"]
    con.close()
    (sdir / "davis_4997_10618_hold_package.json").write_text(json.dumps(mspec))
    r = run_apply(sdir, db)
    print(r.stdout)
    check("apply exits 0 on mock and prints 10618's current fingerprint", r.returncode == 0 and "APPLIED" in r.stdout and ("10618 current fingerprint: " + fp10618_mock) in r.stdout)
    con = sqlite3.connect(str(db))
    cur = con.cursor()
    got = {t: cur.execute("SELECT COUNT(*) FROM " + t).fetchone()[0] for t in TABLES}
    check("post counts equal the baseline counts", got == base)
    note4997 = spec["notes"][0]["note"]
    note10618 = spec["notes"][1]["note"]
    n4997 = cur.execute("SELECT notes FROM persons WHERE person_id=4997").fetchone()[0]
    n10618 = cur.execute("SELECT notes FROM persons WHERE person_id=10618").fetchone()[0]
    check("hold notes appended exactly (4997 names 10618, 10618 names 4997)", n4997 == NOTES_4997 + note4997 and n10618 == DISENTANGLE_NOTE + note10618 and "profile 10618 (William H Davis)" in n4997 and "profile 4997 (William Henry Davis)" in n10618)
    r4997 = person_row(cur, 4997)
    r10618 = person_row(cur, 10618)
    strip = lambda d: {k: v for k, v in d.items() if k != "notes"}
    check("person rows otherwise unchanged on both subjects (incl. 'Gusie' on 10618)", strip(r4997) == strip(row4997_before) and strip(r10618) == strip(row10618_before) and r10618["maiden_name"] == "Gusie")
    facts10618 = sorted(x[0] for x in cur.execute("SELECT fact_id FROM facts WHERE person_id=10618"))
    rels10618 = sorted(x[0] for x in cur.execute("SELECT id FROM relationships WHERE person_a_id=10618 OR person_b_id=10618"))
    photos10618 = cur.execute("SELECT id, person_id, photo_id, is_primary FROM person_photos WHERE person_id=10618 ORDER BY id").fetchall()
    links10618 = sorted(x[0] for x in cur.execute("SELECT link_id FROM person_persona_links WHERE person_id=10618"))
    check("10618 id sets unchanged (facts, relationships, photos, persona links)", facts10618 == [8200, 8201, 8202, 26196, 26197] and rels10618 == [3768, 3923, 3957, 31856, 31857, 31858, 31859] and photos10618 == [(204879, 10618, 688, 1), (206203, 10618, 690, 0)] and links10618 == [20068, 20069, 20070, 20071, 20072])
    facts12066 = sorted(x[0] for x in cur.execute("SELECT fact_id FROM facts WHERE person_id=12066"))
    check("bystanders unchanged (4867 fingerprint, 12066 fact set)", fingerprint(cur, 4867) == fp4867_mock and facts12066 == [8591, 8592, 8593] and fingerprint(cur, 4997) == spec["fingerprints"]["4997"])
    reg_path = sdir / "davis_4997_10618_hold_register.json"
    reg = json.loads(reg_path.read_text()) if reg_path.exists() else {}
    na = reg.get("notes_appended", {})
    check("register records both note appends, the 10618 fingerprint, and equal pre/post counts", na.get("4997", {}).get("before") == NOTES_4997 and na.get("4997", {}).get("after") == NOTES_4997 + note4997 and na.get("10618", {}).get("before") == DISENTANGLE_NOTE and na.get("10618", {}).get("after") == DISENTANGLE_NOTE + note10618 and reg.get("fingerprint_10618_current") == fp10618_mock and reg.get("pre_counts") == base and reg.get("post_counts") == base)
    con.close()
    r2 = run_apply(sdir, db)
    check("second run is idempotent (ALREADY APPLIED, exit 0)", r2.returncode == 0 and "ALREADY APPLIED" in r2.stdout)
    # Negative test: tamper the armed 4997 fingerprint; apply must abort and change nothing.
    tmp2 = Path(tempfile.mkdtemp(prefix="davis-hold-harness-neg-"))
    sdir2 = tmp2 / "fixes" / "davis-4997-10618-hold"
    sdir2.mkdir(parents=True)
    shutil.copyfile(str(HERE / "apply_davis_hold.py"), str(sdir2 / "apply_davis_hold.py"))
    db2 = tmp2 / "mock.db"
    build_mock(db2)
    bad = json.loads((sdir / "davis_4997_10618_hold_package.json").read_text())
    bad["fingerprints"]["4997"] = "0" * 64
    (sdir2 / "davis_4997_10618_hold_package.json").write_text(json.dumps(bad))
    con = sqlite3.connect(str(db2))
    before = {t: con.execute("SELECT COUNT(*) FROM " + t).fetchone()[0] for t in TABLES}
    nb4997 = con.execute("SELECT notes FROM persons WHERE person_id=4997").fetchone()[0]
    nb10618 = con.execute("SELECT notes FROM persons WHERE person_id=10618").fetchone()[0]
    con.close()
    r3 = run_apply(sdir2, db2)
    con = sqlite3.connect(str(db2))
    after = {t: con.execute("SELECT COUNT(*) FROM " + t).fetchone()[0] for t in TABLES}
    na4997 = con.execute("SELECT notes FROM persons WHERE person_id=4997").fetchone()[0]
    na10618 = con.execute("SELECT notes FROM persons WHERE person_id=10618").fetchone()[0]
    con.close()
    check("tampered 4997 fingerprint aborts with no writes", r3.returncode == 1 and "ABORT" in r3.stdout and before == after and nb4997 == na4997 and nb10618 == na10618)
    failed = [n for n, ok in CHECKS if not ok]
    print("HARNESS COMPLETE: " + str(len(CHECKS) - len(failed)) + "/" + str(len(CHECKS)) + " checks passed", flush=True)
    return 1 if failed else 0

if __name__ == "__main__":
    sys.exit(main())
