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

BRIEFED_BASELINE = {"persons": 3845, "facts": 25904, "citations": 35488, "relationships": 3917, "sources": 2718, "person_photos": 3209, "person_obituaries": 122, "personas": 23476, "person_persona_links": 23476}
# Operations arithmetic: facts 25904 - 4 detached + 7 created = 25907;
# citations 35488 - 7 detached + 9 created = 35490; relationships 3917 - 4
# deleted = 3913; sources 2718 + 1 = 2719.
OPERATIONS_POST = {"persons": 3845, "facts": 25907, "citations": 35490, "relationships": 3913, "sources": 2719, "person_photos": 3209, "person_obituaries": 122, "personas": 23476, "person_persona_links": 23476}

LINK = "GEDCOM Family tree linkage"
PARENT = "Davis Family Tree GEDCOM parent-child record"
RELS = [
    (1121, 8382, 8606, "child_of", LINK, "confirmed"),
    (1122, 8382, 9071, "child_of", LINK, "confirmed"),
    (1828, 8381, 9109, "child_of", LINK, "confirmed"),
    (1864, 8381, 8382, "spouse", "GEDCOM Family @F202@ marriage 5 Dec 1885 Delaware, USA", "confirmed"),
    (1865, 8372, 8381, "child_of", LINK, "confirmed"),
    (1866, 8372, 8382, "child_of", LINK, "confirmed"),
    (1867, 8373, 8381, "child_of", LINK, "confirmed"),
    (1868, 8373, 8382, "child_of", LINK, "confirmed"),
    (1870, 8640, 8382, "child_of", LINK, "confirmed"),
    (1871, 9097, 8381, "child_of", LINK, "confirmed"),
    (1872, 9097, 8382, "child_of", LINK, "confirmed"),
    (1873, 8383, 8381, "child_of", LINK, "confirmed"),
    (1874, 8383, 8382, "child_of", LINK, "confirmed"),
    (1875, 8363, 8381, "child_of", LINK, "confirmed"),
    (1876, 8363, 8382, "child_of", LINK, "confirmed"),
    (1877, 8362, 8381, "child_of", LINK, "confirmed"),
    (1878, 8362, 8382, "child_of", LINK, "confirmed"),
    (1879, 8294, 8381, "child_of", LINK, "confirmed"),
    (1880, 8294, 8382, "child_of", LINK, "confirmed"),
    (1883, 9768, 8381, "child_of", LINK, "confirmed"),
    (1884, 9768, 8382, "child_of", LINK, "confirmed"),
    (1885, 9509, 8381, "child_of", LINK, "confirmed"),
    (1886, 9509, 8382, "child_of", LINK, "confirmed"),
    (1887, 8371, 8381, "child_of", LINK, "confirmed"),
    (1888, 8371, 8382, "child_of", LINK, "confirmed"),
    (2398, 8380, 10203, "spouse", "GEDCOM Family @F268@ marriage", "confirmed"),
    (3254, 8378, 8382, "spouse", "GEDCOM Family @F380@ marriage", "confirmed"),
    (3255, 8380, 8378, "child_of", LINK, "confirmed"),
    (3256, 8380, 8382, "child_of", LINK, "confirmed"),
    (3257, 8379, 8378, "child_of", LINK, "confirmed"),
    (3258, 8379, 8382, "child_of", LINK, "confirmed"),
    (3259, 10193, 8378, "child_of", LINK, "confirmed"),
    (3260, 10193, 8382, "child_of", LINK, "confirmed"),
    (4236, 8374, 8382, "child_of", LINK, "confirmed"),
    (4237, 8261, 8382, "child_of", LINK, "confirmed"),
    (4239, 8384, 8382, "child_of", LINK, "confirmed"),
    (4240, 8385, 8382, "child_of", LINK, "confirmed"),
    (4242, 8355, 8382, "child_of", LINK, "confirmed"),
    (31401, 8381, 8372, "parent_of", PARENT, "confirmed"),
    (31402, 8381, 8640, "parent_of", PARENT, "confirmed"),
    (31403, 8381, 8261, "parent_of", PARENT, "confirmed"),
    (31404, 8381, 8362, "parent_of", PARENT, "confirmed"),
    (31405, 8381, 11870, "parent_of", PARENT, "confirmed"),
    (31406, 8381, 9768, "parent_of", PARENT, "confirmed"),
    (31407, 8381, 8371, "parent_of", PARENT, "confirmed"),
    (31685, 8378, 8380, "parent_of", PARENT, "confirmed"),
    (31686, 8378, 8379, "parent_of", PARENT, "confirmed"),
    (31687, 8378, 10193, "parent_of", PARENT, "confirmed"),
]

SPEC = json.loads((HERE / "thompson_8382_disentangle.json").read_text())

def build_mock(db, name_collision=False, with_flag=False):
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
    for sid in [622, 856, 862, 1270, 1281, 2737, 2738, 9001, 9002, 9003]:
        cur.execute("INSERT INTO sources VALUES (?, 'mock source', NULL, 'mock')", (sid,))
    # Gated profiles: person rows taken from the shipped spec's gates, which
    # were parsed mechanically from the arming audit output.
    person_from_gate(8382, SPEC["subject_person_gate"])
    for pid_s, gate in SPEC["bystander_person_gates"].items():
        person_from_gate(int(pid_s), gate)
    # Bare relationship endpoints.
    for pid, nm in [(9109, "Robert Thompson"), (10203, "Mary Elizabeth Dickerson" if name_collision else "Elizabeth Conaway"),
                    (11870, "Frank Thompson"), (8372, "Louise Thompson"), (8373, "Maggie Thompson"),
                    (8640, "Elizabeth Thompson"), (9097, "Samuel L. Thompson"), (8383, "Gertrude M Thompson"),
                    (8363, "Maud Thompson"), (8362, "Elias H Thompson"), (8294, "Frank W Thompson"),
                    (9768, "Joseph R. Thompson Sr"), (9509, "Joseph B. S. Thompson"), (8371, "Helena J Thompson"),
                    (8374, "Eliza E Thompson"), (8261, "Gertrude Thompson"), (8384, "Margurite Thompson"),
                    (8385, "Leroy Harris Thompson"), (8355, "Walter Thompson")]:
        bare(pid, nm)
    # 8382: the exact audited fact layer (reproduces the shipped fingerprint).
    fact(7884, 8382, "Name", None, None, "Mary C Thompson", [(7878, 622, None)])
    fact(7885, 8382, "Birth", "abt 1872 Pennsylvania", None, None, [(7879, 622, None), (30658, 1270, "Civil & Vital Birth Registration; Official vital return recording Mary C Thompson, born abt 1872 Pennsylvania.")])
    fact(7886, 8382, "Death", "20 May 1960 Chester, Delaware, Pennsylvania, USA", None, None, [(7880, 622, None), (30659, 1270, "Bureau of Vital Statistics, Certificate and Return of Death; Official vital registration recording Mary C Thompson, deceased 20 May 1960 Chester, Delaware, Pennsylvania, USA.")])
    fact(24586, 8382, "Census", "1880", "Delaware / Delmarva Peninsula", "Enumerated in 1880 US Federal Census", [(30660, 856, "1880 United States Federal Census Schedule; Population schedule enumeration record for Mary C Thompson in Delmarva."), (30661, 862, "1950 United States Federal Census Schedule; Population schedule enumeration record for Mary C Thompson in Delmarva.")])
    fact(24587, 8382, "Social Security Application", "1872", "United States", "Social Security Account Application (Form SS-5) on file for Mary C Thompson", [(30662, 1281, "Social Security Administration Numerical Identification (NUMIDENT) Files; Form SS-5 Application for Account Number filed for Mary C Thompson.")])
    fact(24588, 8382, "Marriage", None, "Delaware", "Marriage record documented for Mary C Thompson", [(30663, 1270, "Delaware County Marriage Records, Bonds and Licenses; Marriage record on file for Mary C Thompson.")])
    if with_flag:
        cur.execute("INSERT INTO fact_quality_flags VALUES (?,?,?,?)", (24587, "generic_unverified", "mock flag riding on a detached fact", "2026-11-30"))
    # 8381: post-correction layer; his census facts carry first citations from
    # the known mock sources 9001/9002/9003 so the apply's source resolution
    # can be asserted exactly.
    fact(7881, 8381, "Name", None, None, "William James Thompson", [(7875, 622, None)])
    fact(7882, 8381, "Birth", "August 1863 Delaware, United States", None, None, [(7876, 622, None), (30653, 1270, "Civil & Vital Birth Registration; Official vital return recording James W Thompson, born August 1863 Delaware, United States."), (35489, 857, "1900 US Federal Census, Dagsboro Hundred (west part), Sussex, Delaware, ED 90, sheet 6A, household 126: William J Thompson, head, born Aug 1863, Delaware, married 13 years; wife Mary E; children Louise, Maggie, Eliza E, Samuel J, Gertrude M, Elias H (FamilySearch ark M31T-8FC).")])
    fact(24585, 8381, "Marriage", "5 Dec 1885", "Delaware", "Marriage bond for the marriage of William J Thompson and Elizabeth Dickerson", [(30657, 1270, "Delaware County Marriage Records, Bonds and Licenses; Marriage record on file for James W Thompson."), (35490, 2738, "Delaware marriage bond, Marriage Records Vol. 38, p. 251: Wm. J. Thompson and John H. Greenly bound to the State of Delaware, 5 Dec 1885, for the intended marriage of Wm. J. Thompson and Elizabeth Dickerson; signed by mark, witnessed by R. S. Wheatley.")])
    fact(28415, 8381, "Name", None, None, "William J Thompson", [(35491, 2737, "Name as recorded on his Delaware death certificate (File No. 613) and on his 1885 marriage bond (Wm. J. Thompson).")])
    fact(28416, 8381, "Death", "11 Jan 1944", "Millsboro, Sussex, Delaware, United States", None, [(35492, 2737, "Delaware Certificate of Death, File No. 613 (Registered No. 9): William J Thompson, died 11 Jan 1944, 9:00 AM, at Millsboro, Dagsboro Hundred, Sussex County; widowed; birth date not known, age about 84; birthplace Delaware; retired farmer; father Robert R Thompson (birthplace Delaware); mother's maiden name not known; informant Elias Thompson, Millsboro; buried 15 Jan 1944, Old Field. Cause: organic heart disease, arteriosclerosis.")])
    fact(28417, 8381, "Census", "1900", "Dagsboro Hundred, Sussex, Delaware, United States", "Enumerated in 1900 US Federal Census, Dagsboro Hundred, Sussex, Delaware", [(35493, 9001, "mock 1900 census citation on 8381")])
    fact(28418, 8381, "Census", "1910", "Representative District 6, Sussex, Delaware, United States", "Enumerated in 1910 US Federal Census, Representative District 6, Sussex, Delaware", [(35494, 9002, "mock 1910 census citation on 8381")])
    fact(28419, 8381, "Census", "1920", "Dagsboro Hundred, Sussex, Delaware, United States", "Enumerated in 1920 US Federal Census, Dagsboro Hundred, Sussex, Delaware", [(35495, 9003, "mock 1920 census citation on 8381")])
    # Gated bystanders: one Name fact each (their live fact layers were not
    # printed by the audit, so their fingerprints are re-armed from this mock;
    # the shipped spec keeps the live values). 8606 also carries a NULL-source
    # citation (citations.source_id is nullable; 22 live rows are NULL) and
    # 8378 carries a quality flag to exercise the fingerprint's Q section.
    fact(837801, 8378, "Name", None, None, "Robert James Conaway", [(8378011, 622, None)])
    cur.execute("INSERT INTO fact_quality_flags VALUES (?,?,?,?)", (837801, "import_artifact", "mock flag on a gated bystander fact", "2026-11-30"))
    fact(838001, 8380, "Name", None, None, "William Thomas Conaway", [(8380011, 622, None)])
    fact(837901, 8379, "Name", None, None, "Sarah Luvenia Conaway", [(8379011, 622, None)])
    fact(1019301, 10193, "Name", None, None, "Annie Conaway", [(10193011, 622, None)])
    fact(860601, 8606, "Name", None, None, "Richard Dickerson", [(8606011, 622, None), (990002, None, "mock null-source citation")])
    fact(907101, 9071, "Name", None, None, "Minnie Dickerson", [(9071011, 622, None)])
    # Bystander 8572: the live "Mary Elizabeth Thompson" (b. 5 Jul 1883, d. 3
    # Aug 1965, wife of John Thompson), a different, younger woman. The first
    # live run of this package aborted pre-write at the name-collision gate
    # because the original target name was hers. She is seeded in every mock:
    # under the re-armed name ("Mary Elizabeth Dickerson", Jequan's ruling of
    # 2026-12-03) she must neither trip the gate nor be touched.
    cur.execute("INSERT INTO persons VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (8572, "Mary Elizabeth Thompson", "Mary", "Elizabeth", "", "Thompson", None,
                 "5 July 1883 Sussex County, Delaware, United States of America",
                 "3 August 1965 United States of America", "", "davis_family_gedcom",
                 "Davis Family Tree.ged", 3))
    fact(857201, 8572, "Name", None, None, "Mary Elizabeth Thompson", [(8572011, 622, None)])
    fact(857202, 8572, "Birth", "5 July 1883 Sussex County, Delaware, United States of America", None, None, [(8572021, 622, None)])
    fact(857203, 8572, "Death", "3 August 1965 United States of America", None, None, [(8572031, 622, None)])
    for r in RELS:
        cur.execute("INSERT INTO relationships VALUES (?,?,?,?,?,?)", r)
    # 8382's five accepted persona links (audit dump 5).
    for lid, src in [(16197, 622), (16198, 856), (16199, 862), (16200, 1270), (16201, 1281)]:
        cur.execute("INSERT INTO personas VALUES (?,?,?,?,?,?,?)", (lid, src, None, "Mary C Thompson", "{}", "backfill", "2026-11-30"))
        cur.execute("INSERT INTO person_persona_links VALUES (?,?,?,?,?,?,?)", (lid, lid, 8382, "accepted", None, "backfill", None))
    con.commit()
    con.close()

def run_apply(script_dir, db):
    env = dict(os.environ)
    env["THOMPSON8382_DB"] = str(db)
    return subprocess.run([sys.executable, str(script_dir / "apply_thompson_8382_disentangle.py")], capture_output=True, text=True, env=env)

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
    post["relationships"] = base["relationships"] - len(spec["relationships_delete"])
    post["sources"] = base["sources"] + len(spec["new_sources"])
    mspec["post"] = post
    for pid_s in mspec["fingerprints"]:
        mspec["fingerprints"][pid_s] = fingerprint(cur, int(pid_s))
    con.close()
    return mspec, base, post

def stage(tmp, spec_obj):
    sdir = tmp / "fixes" / "thompson-8382-disentangle"
    sdir.mkdir(parents=True)
    shutil.copyfile(str(HERE / "apply_thompson_8382_disentangle.py"), str(sdir / "apply_thompson_8382_disentangle.py"))
    (sdir / "thompson_8382_disentangle.json").write_text(json.dumps(spec_obj))
    return sdir

def counts_of(db):
    con = sqlite3.connect(str(db))
    got = {t: con.execute("SELECT COUNT(*) FROM " + t).fetchone()[0] for t in TABLES}
    con.close()
    return got

def main():
    spec = SPEC
    check("shipped spec baseline matches the briefed live counts", spec["baseline"] == BRIEFED_BASELINE)
    check("shipped spec post-state matches the operations arithmetic (facts 25907, citations 35490, relationships 3913, sources 2719)", spec["post"] == OPERATIONS_POST)
    check("shipped spec arms the briefed sets (8382: 23 pre rows, 19 post rows; 4 relationship deletions; 4 fact detaches; 7 new facts)",
          len(spec["row_gates"]["8382"]) == 23 and len(spec["row_gates_post"]["8382"]) == 19
          and [d["id"] for d in spec["relationships_delete"]] == [3254, 3256, 3258, 3260]
          and [d["fact_id"] for d in spec["facts_detach"]] == [7885, 7886, 24587, 24586]
          and len(spec["new_facts"]) == 7)
    tmp = Path(tempfile.mkdtemp(prefix="thompson8382-harness-"))
    db = tmp / "mock.db"
    build_mock(db)
    con = sqlite3.connect(str(db))
    cur = con.cursor()
    check("mock 8382 fingerprint equals the shipped (live-armed) fingerprint", fingerprint(cur, 8382) == spec["fingerprints"]["8382"])
    fp_8572_before = fingerprint(cur, 8572)
    row_8572_before = cur.execute("SELECT name, first_name, middle_name, maiden_name, married_last_name, birth_info, death_info FROM persons WHERE person_id=8572").fetchone()
    rels_before = cur.execute("SELECT id, person_a_id, person_b_id, relationship_type, evidence_text, certainty FROM relationships ORDER BY id").fetchall()
    con.close()
    mspec, base, post = rearm(spec, db)
    sdir = stage(tmp, mspec)
    r = run_apply(sdir, db)
    print(r.stdout)
    check("apply exits 0 on mock", r.returncode == 0 and "APPLIED" in r.stdout)
    con = sqlite3.connect(str(db))
    cur = con.cursor()
    got = {t: cur.execute("SELECT COUNT(*) FROM " + t).fetchone()[0] for t in TABLES}
    check("post counts match re-armed spec", got == post)
    srow = cur.execute("SELECT name, first_name, middle_name, maiden_name, married_last_name, suffix, birth_info, death_info, dataset_source, source_page, evidence_level, notes FROM persons WHERE person_id=8382").fetchone()
    check("8382 renamed exactly (Mary Elizabeth Dickerson; maiden Dickerson; married name Thompson kept in married_last_name only; birth abt 1871 Delaware; death 23 Apr 1934 Millsboro...; untouched fields unchanged; disentangle note is the notes)",
          srow[0] == "Mary Elizabeth Dickerson" and srow[1] == "Mary" and srow[2] == "Elizabeth" and srow[3] == "Dickerson" and srow[4] == "Thompson" and srow[5] is None
          and srow[6] == "abt 1871 Delaware" and srow[7] == "23 Apr 1934 Millsboro, Sussex, Delaware"
          and srow[8] == "davis_family_gedcom" and srow[9] == "Davis Family Tree.ged" and srow[10] == 3
          and (srow[11] or "").startswith("[Thompson 8382 disentangle package 2026-12-03") and "Mary Lizzie Conaway" in srow[11] and "late 1936" in srow[11] and "Jane, 10" in srow[11] and "Concord, Delaware" in srow[11])
    src = cur.execute("SELECT source_id, title, url, dataset FROM sources WHERE title=?", (spec["new_sources"][0]["title"],)).fetchone()
    check("new death-certificate source created with the armed title/url and dataset social_security_administration",
          src is not None and src[2] == spec["new_sources"][0]["url"] and src[3] == "social_security_administration")
    dc_id = src[0]
    f7884 = cur.execute("SELECT value_string FROM facts WHERE fact_id=7884").fetchone()
    c7884 = cur.execute("SELECT citation_id, source_id, evidence_text FROM citations WHERE fact_id=7884 ORDER BY citation_id").fetchall()
    check("fact 7884 (Name) value corrected; citation 7878 kept plus the death-certificate citation",
          f7884[0] == "Mary Elizabeth Dickerson" and c7884[0][0] == 7878 and len(c7884) == 2 and c7884[1][1] == dc_id
          and c7884[1][2] == spec["fact_edits"][0]["add_citations"][0]["evidence_text"])
    f24588 = cur.execute("SELECT date_string, place_string, value_string FROM facts WHERE fact_id=24588").fetchone()
    c24588 = cur.execute("SELECT citation_id, source_id, evidence_text FROM citations WHERE fact_id=24588 ORDER BY citation_id").fetchall()
    check("fact 24588 (Marriage) dated 5 Dec 1885 with the armed value; citation 30663 kept plus the bond citation (source 2738)",
          f24588 == ("5 Dec 1885", "Delaware", "Marriage of Mary Elizabeth Dickerson (bride recorded as Elizabeth Dickerson) to William James Thompson, bond dated 5 Dec 1885")
          and c24588[0][0] == 30663 and len(c24588) == 2 and c24588[1][1] == 2738
          and c24588[1][2] == spec["fact_edits"][1]["add_citations"][0]["evidence_text"])
    check("detached facts 7885/7886/24587/24586 and citations 7879/7880/30658/30659/30660/30661/30662 are gone",
          cur.execute("SELECT COUNT(*) FROM facts WHERE fact_id IN (7885, 7886, 24587, 24586)").fetchone()[0] == 0
          and cur.execute("SELECT COUNT(*) FROM citations WHERE citation_id IN (7879, 7880, 30658, 30659, 30660, 30661, 30662)").fetchone()[0] == 0)
    nf = {n["key"]: n for n in spec["new_facts"]}
    def new_fact(key):
        n = nf[key]
        return cur.execute("SELECT fact_id FROM facts WHERE person_id=8382 AND fact_type=? AND date_string IS ? AND place_string IS ? AND value_string IS ?",
                           (n["fact_type"], n["date_string"], n["place_string"], n["value_string"])).fetchone()
    def cit_of(fid):
        return cur.execute("SELECT source_id, evidence_text FROM citations WHERE fact_id=?", (fid,)).fetchall()
    v = new_fact("name_variant")
    check("new Name fact 'Mary E. Thompson' cited to the death-certificate source with the armed text",
          v is not None and cit_of(v[0]) == [(dc_id, nf["name_variant"]["citations"][0]["evidence_text"])])
    b = new_fact("birth")
    check("new Birth fact (abt 1871 Delaware) cited to the death-certificate source with the armed text",
          b is not None and cit_of(b[0]) == [(dc_id, nf["birth"]["citations"][0]["evidence_text"])])
    d = new_fact("death")
    check("new Death fact (23 Apr 1934, Millsboro, Sussex, Delaware) cited to the death-certificate source with the armed text",
          d is not None and cit_of(d[0]) == [(dc_id, nf["death"]["citations"][0]["evidence_text"])])
    c80 = new_fact("census_1880")
    check("new Census 1880 fact (Dickerson household, Broad Creek) cited to source 856 with the armed text",
          c80 is not None and cit_of(c80[0]) == [(856, nf["census_1880"]["citations"][0]["evidence_text"])])
    cens_ok = True
    for key, srcid in [("census_1900", 9001), ("census_1910", 9002), ("census_1920", 9003)]:
        f = new_fact(key)
        if f is None or cit_of(f[0]) != [(srcid, nf[key]["citations"][0]["evidence_text"])]:
            cens_ok = False
    check("new Census 1900/1910/1920 facts pick up exactly the sources of 8381's facts 28417/28418/28419 first citations (mock 9001/9002/9003)", cens_ok)
    rels_after = cur.execute("SELECT id, person_a_id, person_b_id, relationship_type, evidence_text, certainty FROM relationships ORDER BY id").fetchall()
    removed = [row for row in rels_before if row not in rels_after]
    check("relationship table diff is exactly the four Conaway deletions (3254, 3256, 3258, 3260), nothing else changed or added",
          sorted(row[0] for row in removed) == [3254, 3256, 3258, 3260] and len(rels_after) == len(rels_before) - 4)
    def relset(pid):
        return sorted(x[0] for x in cur.execute("SELECT id FROM relationships WHERE person_a_id=? OR person_b_id=?", (pid, pid)))
    check("post relationship sets exact on 8382 (19), 8378, 8380, 8379, 10193; 8381's 19 rows untouched",
          relset(8382) == sorted(spec["row_gates_post"]["8382"]) and relset(8378) == sorted(spec["row_gates_post"]["8378"])
          and relset(8380) == sorted(spec["row_gates_post"]["8380"]) and relset(8379) == sorted(spec["row_gates_post"]["8379"])
          and relset(10193) == sorted(spec["row_gates_post"]["10193"]) and relset(8381) == sorted(spec["row_gates"]["8381"]))
    check("Conaway children keep father rows 3255/3257/3259 and parent_of rows 31685/31686/31687",
          cur.execute("SELECT COUNT(*) FROM relationships WHERE id IN (3255, 3257, 3259, 31685, 31686, 31687)").fetchone()[0] == 6)
    by_ok = True
    for pid_s, fp in mspec["fingerprints"].items():
        if int(pid_s) == 8382:
            continue
        if fingerprint(cur, int(pid_s)) != fp:
            by_ok = False
    check("all seven gate fingerprints unchanged post-apply (8381 wholly unchanged; Conaway family, parents)", by_ok)
    brow = cur.execute("SELECT name, birth_info, death_info FROM persons WHERE person_id=9071").fetchone()
    check("bystander person rows unchanged (9071 spot check incl. its impossible 'abt 1784' birth_info, a recorded follow-up)",
          brow == ("Minnie Dickerson", "abt 1784", "unknown"))
    check("bystander 8572 ('Mary Elizabeth Thompson', the live collision profile) neither blocks the apply nor is touched: row and fingerprint unchanged, her 3 facts intact",
          cur.execute("SELECT name, first_name, middle_name, maiden_name, married_last_name, birth_info, death_info FROM persons WHERE person_id=8572").fetchone() == row_8572_before
          and fingerprint(cur, 8572) == fp_8572_before
          and cur.execute("SELECT COUNT(*) FROM facts WHERE person_id=8572").fetchone()[0] == 3)
    links = sorted(x[0] for x in cur.execute("SELECT link_id FROM person_persona_links WHERE person_id=8382"))
    check("8382's five persona links unchanged", links == [16197, 16198, 16199, 16200, 16201])
    check("NULL-source filler citation survives on mock fact 860601", cur.execute("SELECT COUNT(*) FROM citations WHERE citation_id=990002 AND fact_id=860601 AND source_id IS NULL").fetchone()[0] == 1)
    reg_path = sdir / "thompson_8382_disentangle_register.json"
    reg = json.loads(reg_path.read_text()) if reg_path.exists() else {}
    det = reg.get("detached_facts", [])
    drel = reg.get("detached_relationships", [])
    check("register records 4 detached facts with 7 citations and reasons, 4 detached relationships in full, 1 new source, 7 new facts, 2 added citations, resolved census sources",
          sorted(x["fact"]["fact_id"] for x in det) == [7885, 7886, 24586, 24587]
          and sorted(c["citation_id"] for x in det for c in x["citations"]) == [7879, 7880, 30658, 30659, 30660, 30661, 30662]
          and all(x.get("reason") for x in det)
          and sorted(x["relationship"]["id"] for x in drel) == [3254, 3256, 3258, 3260]
          and all(x["relationship"]["evidence_text"] for x in drel)
          and len(reg.get("new_sources", [])) == 1
          and sorted(n["key"] for n in reg.get("new_facts", [])) == ["birth", "census_1880", "census_1900", "census_1910", "census_1920", "death", "name_variant"]
          and len(reg.get("added_citations", [])) == 2
          and reg.get("resolved_census_sources") == {"28417": 9001, "28418": 9002, "28419": 9003}
          and reg.get("post_counts") == post)
    con.close()
    r2 = run_apply(sdir, db)
    check("second run is idempotent (ALREADY APPLIED, exit 0)", r2.returncode == 0 and "ALREADY APPLIED" in r2.stdout)
    # Flags variant: a quality flag riding on detached fact 24587 must be
    # recorded in the register and deleted with the fact.
    tmpf = Path(tempfile.mkdtemp(prefix="thompson8382-harness-flag-"))
    dbf = tmpf / "mock.db"
    build_mock(dbf, with_flag=True)
    mspecf, basef, postf = rearm(spec, dbf)
    sdirf = stage(tmpf, mspecf)
    rf = run_apply(sdirf, dbf)
    regf = {}
    regf_path = sdirf / "thompson_8382_disentangle_register.json"
    if regf_path.exists():
        regf = json.loads(regf_path.read_text())
    detf = [x for x in regf.get("detached_facts", []) if x["fact"]["fact_id"] == 24587]
    conf = sqlite3.connect(str(dbf))
    flag_left = conf.execute("SELECT COUNT(*) FROM fact_quality_flags WHERE fact_id=24587").fetchone()[0]
    conf.close()
    check("flag on detached fact 24587 is recorded in the register and deleted with the fact",
          rf.returncode == 0 and len(detf) == 1 and len(detf[0].get("quality_flags", [])) == 1
          and detf[0]["quality_flags"][0]["flag"] == "generic_unverified" and flag_left == 0)
    # Negative test 1: corrupt the subject fingerprint; apply must abort and change nothing.
    tmp2 = Path(tempfile.mkdtemp(prefix="thompson8382-harness-neg-"))
    db2 = tmp2 / "mock.db"
    build_mock(db2)
    bad = json.loads(json.dumps(mspec))
    bad["fingerprints"]["8382"] = "0" * 64
    sdir2 = stage(tmp2, bad)
    before = counts_of(db2)
    r3 = run_apply(sdir2, db2)
    after = counts_of(db2)
    check("fingerprint mismatch aborts with no writes", r3.returncode == 1 and "ABORT" in r3.stdout and before == after)
    # Negative test 2: a person already named "Mary Elizabeth Dickerson" (the re-armed target name) at baseline counts; apply must abort at the name-collision gate with no writes.
    tmp3 = Path(tempfile.mkdtemp(prefix="thompson8382-harness-neg2-"))
    db3 = tmp3 / "mock.db"
    build_mock(db3, name_collision=True)
    sdir3 = stage(tmp3, mspec)
    before3 = counts_of(db3)
    r4 = run_apply(sdir3, db3)
    after3 = counts_of(db3)
    check("pre-existing 'Mary Elizabeth Dickerson' aborts at the name-collision gate with no writes", r4.returncode == 1 and "name collision" in r4.stdout and before3 == after3)
    failed = [n for n, ok in CHECKS if not ok]
    print("HARNESS COMPLETE: " + str(len(CHECKS) - len(failed)) + "/" + str(len(CHECKS)) + " checks passed", flush=True)
    return 1 if failed else 0

if __name__ == "__main__":
    sys.exit(main())
