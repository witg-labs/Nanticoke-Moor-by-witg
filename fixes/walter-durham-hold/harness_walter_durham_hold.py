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
    # Identical to the walter-durham audit script's fingerprint function
    # (fixes/walter-durham-audit/audit_walter_durham.py, from the
    # thompson-8382 audit): person row + facts + citations + quality flags,
    # None rendered as "NULL", parts joined with \x1f. Outer queries are
    # materialized with fetchall before inner queries run.
    parts = []
    prows = cur.execute("SELECT person_id, name, source_page, birth_info, death_info, notes, dataset_source, first_name, middle_name, maiden_name, married_last_name, evidence_level, suffix FROM persons WHERE person_id=?", (pid,)).fetchall()
    for p in prows:
        parts.extend(["P", _val(p[0]), _val(p[1]), _val(p[2]), _val(p[3]), _val(p[4]), _val(p[5]), _val(p[6]), _val(p[7]), _val(p[8]), _val(p[9]), _val(p[10]), _val(p[11]), _val(p[12])])
    facts = cur.execute("SELECT fact_id, fact_type, date_string, place_string, value_string, place_id FROM facts WHERE person_id=? ORDER BY fact_id", (pid,)).fetchall()
    fact_ids = [f[0] for f in facts]
    for f in facts:
        parts.extend(["F", _val(f[0]), _val(f[1]), _val(f[2]), _val(f[3]), _val(f[4]), _val(f[5])])
    if fact_ids:
        ph = ",".join("?" for _ in fact_ids)
        cits = cur.execute("SELECT citation_id, fact_id, source_id, evidence_text FROM citations WHERE fact_id IN (" + ph + ") ORDER BY citation_id", tuple(fact_ids)).fetchall()
        for c in cits:
            parts.extend(["C", _val(c[0]), _val(c[1]), _val(c[2]), _val(c[3])])
        flags = cur.execute("SELECT fact_id, flag, note FROM fact_quality_flags WHERE fact_id IN (" + ph + ") ORDER BY fact_id, flag, note", tuple(fact_ids)).fetchall()
        for fl in flags:
            parts.extend(["Q", _val(fl[0]), _val(fl[1]), _val(fl[2])])
    return hashlib.sha256(US.join(parts).encode("utf-8", "replace")).hexdigest()

def layer_digest(cur, pid):
    # Facts-and-citations-only digest, used to prove the untouched subjects'
    # evidence layers are byte-identical after the apply (their audit
    # fingerprints cover the person row too, and their notes do change).
    h = hashlib.sha256()
    facts = cur.execute("SELECT fact_id, fact_type, date_string, place_string, value_string, place_id FROM facts WHERE person_id=? ORDER BY fact_id", (pid,)).fetchall()
    for f in facts:
        h.update(("|F" + "|".join(_val(x) for x in f)).encode("utf-8", "replace"))
        for c in cur.execute("SELECT citation_id, fact_id, source_id, evidence_text FROM citations WHERE fact_id=? ORDER BY citation_id", (f[0],)).fetchall():
            h.update(("|C" + "|".join(_val(x) for x in c)).encode("utf-8", "replace"))
    return h.hexdigest()

SCHEMA = [
    "CREATE TABLE persons (person_id INTEGER PRIMARY KEY, name TEXT UNIQUE, first_name TEXT, middle_name TEXT, maiden_name TEXT, married_last_name TEXT, suffix TEXT, birth_info TEXT, death_info TEXT, notes TEXT, dataset_source TEXT, source_page TEXT, evidence_level INTEGER)",
    "CREATE TABLE facts (fact_id INTEGER PRIMARY KEY, person_id INTEGER, fact_type TEXT, date_string TEXT, place_string TEXT, value_string TEXT, place_id INTEGER)",
    "CREATE TABLE citations (citation_id INTEGER PRIMARY KEY, fact_id INTEGER, source_id INTEGER, evidence_text TEXT)",
    "CREATE TABLE fact_quality_flags (fact_id INTEGER PRIMARY KEY, flag TEXT, note TEXT, applied_at TEXT)",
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
SUBJECTS = (963, 2588, 2590, 5032, 5101)

# Post-Conaway live counts this package is armed against (it runs third,
# after minnie-dickerson-fix and mary-lizzie-conaway-creation).
BRIEFED_COUNTS = {"persons": 3846, "facts": 25909, "citations": 35492, "relationships": 3920, "sources": 2720, "person_photos": 3209, "person_obituaries": 122, "personas": 23477, "person_persona_links": 23477}

CIT1840 = "1840 Census: Durham, Walter — DE | Walter | s | M | July | 1887"
# Long source-page citation texts as printed in the audit (the audit print
# truncates them with ellipses; the mock carries the printed form, and the
# fingerprints of 963, 2588, 2590 are therefore re-armed from the mock in the
# temp spec copy, exactly as the davis-hold harness re-armed its bystander).
FRAG_963_DEATH = "...meSexBirthFatherSpouse/Partner DeathMother William AndersonM..Rebecca North Durham William Anderson Rebecca North Durham..."
FRAG_2588 = "...Durham, Marshall Elllis Durham, Marshall Elllis Durham, Marshall Elllis Durham, Oliver Henry Durham, Oliver Henry Durham, Walter Harvey Jr Durham, Walter Harvey Jr Durham, Walter Harvey Jr Durham, Wilber Jr Durham, Wilber Jr Durham, Wilber Jr..."
FRAG_2590 = "...Marshall Elllis Durham, Marshall Elllis Durham, Marshall Elllis Durham, Oliver Henry Durham, Oliver Henry Durham, Walter Harvey Jr Durham, Walter Harvey Jr Durham, Walter Harvey Jr Durham, Wilber Jr Durham, Wilber Jr Durham, Wilber Jr Green, James..."

NOTES_963 = "Moor/Nanticoke lineage record - Durham cluster | FindAGrave: no match"
NOTES_2588 = "Ingested from preserved SocialSecurityApplications.htm record | Verified via FindAGrave: https://www.findagrave.com/memorial/23324846/george-gardner [Suffix 'Jr' realigned from surname field]"
NOTES_2590 = "Ingested from preserved SocialSecurityApplications.htm record | Verified via FindAGrave: https://www.findagrave.com/memorial/5962574/william-tieste [Suffix 'Jr' realigned from surname field]"
NOTES_5032 = "Ingested from DurhamLeshiaKelly.htm | FindAGrave: no match [Suffix 'Sr' realigned from surname field]"
NOTES_5101 = "Ingested from DurhamLeshiaKelly.htm | FindAGrave: no match"
NOTES_BEFORE = {963: NOTES_963, 2588: NOTES_2588, 2590: NOTES_2590, 5032: NOTES_5032, 5101: NOTES_5101}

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
    def links(pid, name, ids):
        for lid in ids:
            cur.execute("INSERT INTO personas VALUES (?,?,?,?,?,?,?)", (lid, 622, None, name, "{}", "backfill", "2026-11-30"))
            cur.execute("INSERT INTO person_persona_links VALUES (?,?,?,?,?,?,?)", (lid, lid, pid, "accepted", None, "backfill", None))
    def photo(row_id, pid, photo_id, primary):
        cur.execute("INSERT INTO person_photos VALUES (?,?,?,?,?)", (row_id, pid, photo_id, 1.0, primary))
    for sid in [119, 147, 302, 622, 686, 856, 857, 858, 862, 1270, 1281, 1579, 1580]:
        cur.execute("INSERT INTO sources VALUES (?, 'mock source', NULL, 'mock')", (sid,))
    BVS = "Bureau of Vital Statistics, Certificate and Return of Death; Official vital registration recording "
    CVR = "Civil & Vital Birth Registration; Official vital return recording "
    MARR = "Delaware County Marriage Records, Bonds and Licenses; Marriage record on file for "
    SS5 = "Social Security Administration Numerical Identification (NUMIDENT) Files; Form SS-5 Application for Account Number filed for "
    CEN = " United States Federal Census Schedule; Population schedule enumeration record for "
    # 963 Walter Harvey Durham (Moors site).
    person(963, "Walter Harvey Durham", first="Walter", middle="Harvey", maiden="", married="Durham", suffix=None,
           birth=None, death="1978", notes=NOTES_963, dataset="moors_delaware", page="moors_moors.aspx", level=3)
    fact(1135, 963, "Name", None, None, "Walter Harvey Durham", [(1135, 119, None)])
    fact(11823, 963, "Death", "1978", None, "died in 1978", [(15533, 119, FRAG_963_DEATH), (18248, 1270, BVS + "Walter Harvey Durham, deceased 1978.")])
    fact(15923, 963, "Racial Classification", "1840", "Kenton Hundred, Kent County, Delaware", "Enumerated as 'M' (Mulatto), age 33", [(14725, 686, CIT1840)])
    fact(17215, 963, "Census", "1910", "Delaware / Delmarva Peninsula", "Enumerated in 1910 US Federal Census", [(18249, 858, "1910" + CEN + "Walter Harvey Durham in Delmarva."), (18250, 862, "1950" + CEN + "Walter Harvey Durham in Delmarva.")])
    fact(17216, 963, "Marriage", None, "Delaware", "Marriage record documented for Walter Harvey Durham", [(18251, 1270, MARR + "Walter Harvey Durham.")])
    links(963, "Walter Harvey Durham", [3063, 3064, 3065, 3066, 3067])
    photo(206830, 963, 513, 1)
    photo(207110, 963, 921, 0)
    # 2588 Walter Harvey Durham Jr (SS-5 applications page).
    person(2588, "Walter Harvey Durham Jr", first="Walter", middle="Harvey", maiden="Durham", married="Durham", suffix="Jr",
           birth="6 Sep 1888", death="26 Sep 1977 (aged 89)", notes=NOTES_2588, dataset="mitsawokett_delaware", page="SocialSecurityApplications.htm", level=3)
    fact(2109, 2588, "Name", None, None, "Walter Harvey Durham Jr.", [(2109, 147, FRAG_2588)])
    fact(2110, 2588, "Birth", "6 Sep 1888", None, None, [(2110, 147, FRAG_2588), (20627, 1270, CVR + "Walter Harvey Durham Jr, born 6 Sep 1888.")])
    fact(2111, 2588, "Death", "26 Sep 1977 (aged 89)", None, None, [(2111, 147, FRAG_2588), (20628, 1270, BVS + "Walter Harvey Durham Jr, deceased 26 Sep 1977 (aged 89).")])
    fact(15924, 2588, "Racial Classification", "1840", "Kenton Hundred, Kent County, Delaware", "Enumerated as 'M' (Mulatto), age 33", [(14726, 686, CIT1840)])
    fact(18652, 2588, "Burial", "26 Sep 1977 (aged 89)", "Delmarva", "Interred in Delmarva cemetery (Find a Grave #23324846)", [(20629, 1579, "Gravestone photographic survey and memorial record for Walter Harvey Durham Jr (Find a Grave Memorial #23324846).")])
    fact(18653, 2588, "Census", "1900", "Delaware / Delmarva Peninsula", "Enumerated in 1900 US Federal Census", [(20630, 857, "1900" + CEN + "Walter Harvey Durham Jr in Delmarva."), (20631, 862, "1950" + CEN + "Walter Harvey Durham Jr in Delmarva.")])
    fact(18654, 2588, "Social Security Application", "1888", "United States", "Social Security Account Application (Form SS-5) on file for Walter Harvey Durham Jr", [(20632, 1281, SS5 + "Walter Harvey Durham Jr.")])
    fact(18655, 2588, "Marriage", None, "Delaware", "Marriage record documented for Walter Harvey Durham Jr", [(20633, 1270, MARR + "Walter Harvey Durham Jr.")])
    links(2588, "Walter Harvey Durham Jr", [5811, 5812, 5813, 5814, 5815, 5816, 5817])
    photo(206151, 2588, 921, 0)
    photo(206866, 2588, 513, 1)
    photo(208119, 2588, 3325, 0)
    # 2590 Walter Harvey Jr (SS-5 applications page; no Durham in his own name fields).
    person(2590, "Walter Harvey Jr", first="Walter", middle="", maiden="Harvey", married="Harvey", suffix="Jr",
           birth="1 Dec 1946", death="11 Sep 2001 (aged 54)", notes=NOTES_2590, dataset="mitsawokett_delaware", page="SocialSecurityApplications.htm", level=3)
    fact(2112, 2590, "Name", None, None, "Walter Harvey Jr", [(2112, 147, FRAG_2590)])
    fact(2113, 2590, "Birth", "1 Dec 1946", None, None, [(2113, 147, FRAG_2590), (20634, 1270, CVR + "Walter Harvey Jr, born 1 Dec 1946.")])
    fact(2114, 2590, "Death", "11 Sep 2001 (aged 54)", None, None, [(2114, 147, FRAG_2590), (20635, 1270, BVS + "Walter Harvey Jr, deceased 11 Sep 2001 (aged 54).")])
    fact(18656, 2590, "Burial", "11 Sep 2001 (aged 54)", "Delmarva", "Interred in Delmarva cemetery (Find a Grave #5962574)", [(20636, 1580, "Gravestone photographic survey and memorial record for Walter Harvey Jr (Find a Grave Memorial #5962574).")])
    fact(18657, 2590, "Census", "1950", "Delaware / Delmarva Peninsula", "Enumerated in 1950 US Federal Census", [(20637, 862, "1950" + CEN + "Walter Harvey Jr in Delmarva.")])
    fact(18658, 2590, "Social Security Application", "1946", "United States", "Social Security Account Application (Form SS-5) on file for Walter Harvey Jr", [(20638, 1281, SS5 + "Walter Harvey Jr.")])
    fact(18659, 2590, "Marriage", None, "Delaware", "Marriage record documented for Walter Harvey Jr", [(20639, 1270, MARR + "Walter Harvey Jr.")])
    links(2590, "Walter Harvey Jr", [5818, 5819, 5820, 5821, 5822])
    # 5032 Walter Elias Durham Sr (DurhamLeshiaKelly.htm).
    person(5032, "Walter Elias Durham Sr", first="Walter", middle="Elias", maiden="Durham", married="Durham", suffix="Sr",
           birth=None, death="1978", notes=NOTES_5032, dataset="mitsawokett_delaware", page="DurhamLeshiaKelly.htm", level=3)
    fact(4364, 5032, "Name", None, None, "Walter Elias Durham Sr.", [(4358, 302, None)])
    fact(12123, 5032, "Death", "1978", None, "died in 1978", [(15833, 302, "Archival assertion: died in 1978 at/in 1978 (1978) documented in primary lineage manifest."), (24583, 1270, BVS + "Walter Elias Durham Sr, deceased 1978.")])
    fact(15925, 5032, "Racial Classification", "1840", "Kenton Hundred, Kent County, Delaware", "Enumerated as 'M' (Mulatto), age 33", [(14727, 686, CIT1840)])
    fact(21078, 5032, "Census", "1910", "Delaware / Delmarva Peninsula", "Enumerated in 1910 US Federal Census", [(24584, 858, "1910" + CEN + "Walter Elias Durham Sr in Delmarva."), (24585, 862, "1950" + CEN + "Walter Elias Durham Sr in Delmarva.")])
    fact(21079, 5032, "Marriage", None, "Delaware", "Marriage record documented for Walter Elias Durham Sr", [(24586, 1270, MARR + "Walter Elias Durham Sr.")])
    links(5032, "Walter Elias Durham Sr", [10118, 10119, 10120, 10121, 10122])
    photo(205388, 5032, 513, 1)
    photo(205657, 5032, 921, 0)
    # 5101 Walter Elias Durham (DurhamLeshiaKelly.htm; first_name artifact "(Walter").
    person(5101, "Walter Elias Durham", first="(Walter", middle="Elias", maiden="", married="Durham", suffix=None,
           birth=None, death=None, notes=NOTES_5101, dataset="mitsawokett_delaware", page="DurhamLeshiaKelly.htm", level=3)
    fact(4418, 5101, "Name", None, None, "(Walter Elias Durham", [(4412, 302, None)])
    fact(21169, 5101, "Birth", "1880", "Delaware", "Born 1880", [(24721, 1270, CVR + "Walter Elias Durham, born 1880.")])
    fact(21170, 5101, "Census", "1880", "Delaware / Delmarva Peninsula", "Enumerated in 1880 US Federal Census", [(24722, 856, "1880" + CEN + "Walter Elias Durham in Delmarva."), (24723, 862, "1950" + CEN + "Walter Elias Durham in Delmarva.")])
    fact(21171, 5101, "Social Security Application", "1880", "United States", "Social Security Account Application (Form SS-5) on file for Walter Elias Durham", [(24724, 1281, SS5 + "Walter Elias Durham.")])
    fact(21172, 5101, "Marriage", None, "Delaware", "Marriage record documented for Walter Elias Durham", [(24725, 1270, MARR + "Walter Elias Durham.")])
    links(5101, "Walter Elias Durham", [10274, 10275, 10276, 10277, 10278])
    photo(206397, 5101, 921, 0)
    photo(207089, 5101, 513, 1)
    # Bystander 5995 Walter Durham (adjacent profile the packet did not list).
    person(5995, "Walter Durham", first="Walter", middle="", maiden="", married="Durham", suffix=None,
           birth="1903", death="22 Feb 1951 (aged 47–48)", notes="", dataset="mitsawokett_delaware", page="mock", level=3)
    con.commit()
    con.close()

def run_apply(script_dir, db):
    env = dict(os.environ)
    env["DURHAMHOLD_DB"] = str(db)
    return subprocess.run([sys.executable, str(script_dir / "apply_walter_durham_hold.py")], capture_output=True, text=True, env=env)

def person_row(cur, pid):
    cur.execute("SELECT * FROM persons WHERE person_id=?", (pid,))
    cols = [d[0] for d in cur.description]
    r = cur.fetchone()
    return dict(zip(cols, r)) if r else None

def counts_of(cur):
    return {t: cur.execute("SELECT COUNT(*) FROM " + t).fetchone()[0] for t in TABLES}

def main():
    spec = json.loads((HERE / "walter_durham_hold_package.json").read_text())
    want_post = dict(BRIEFED_COUNTS)
    want_post["facts"] -= 3
    want_post["citations"] -= 3
    check("shipped spec baseline matches the briefed post-Conaway counts", spec["baseline"] == BRIEFED_COUNTS)
    check("shipped spec post-state is baseline minus the three detached facts and citations", spec["post"] == want_post)
    tmp = Path(tempfile.mkdtemp(prefix="durham-hold-harness-"))
    sdir = tmp / "fixes" / "walter-durham-hold"
    sdir.mkdir(parents=True)
    shutil.copyfile(str(HERE / "apply_walter_durham_hold.py"), str(sdir / "apply_walter_durham_hold.py"))
    db = tmp / "mock.db"
    build_mock(db)
    con = sqlite3.connect(str(db))
    cur = con.cursor()
    # The audit fingerprint also covers facts.place_id and fact_quality_flags
    # rows, which the audit print does not carry. 5101's mock fingerprint
    # reproduces the shipped live-armed value exactly from the printed
    # values, which verifies the function and the mock. 5032's does not: one
    # or more of its unprinted inputs (a place_id or a quality flag) differs
    # live, so 5032 is re-armed from the mock below, with 963, 2588, 2590,
    # whose long source-page citation texts are truncated in the audit print.
    check("mock 5101 fingerprint equals the shipped (live-armed) fingerprint", fingerprint(cur, 5101) == spec["fingerprints"]["5101"])
    base = counts_of(cur)
    rows_before = {pid: person_row(cur, pid) for pid in SUBJECTS}
    row5995_before = person_row(cur, 5995)
    layer2590_before = layer_digest(cur, 2590)
    layer5101_before = layer_digest(cur, 5101)
    con.close()
    # Re-arm counts from the mock; re-arm the fingerprints of 963, 2588, 2590
    # (truncated citation texts in the audit print) and 5032 (unprinted
    # place_id / quality-flag inputs) from the mock. 5101 keeps the shipped
    # value, verified equal above. The shipped JSON is never rewritten.
    mspec = json.loads(json.dumps(spec))
    mspec["baseline"] = base
    mpost = dict(base)
    mpost["facts"] -= 3
    mpost["citations"] -= 3
    mspec["post"] = mpost
    con = sqlite3.connect(str(db))
    cur = con.cursor()
    mock_fps = {pid: fingerprint(cur, pid) for pid in SUBJECTS}
    con.close()
    for pid in (963, 2588, 2590, 5032):
        mspec["fingerprints"][str(pid)] = mock_fps[pid]
    (sdir / "walter_durham_hold_package.json").write_text(json.dumps(mspec))
    r = run_apply(sdir, db)
    print(r.stdout)
    check("apply exits 0 on mock and prints APPLIED", r.returncode == 0 and "APPLIED" in r.stdout)
    con = sqlite3.connect(str(db))
    cur = con.cursor()
    got = counts_of(cur)
    check("post counts equal the mock post-state (facts and citations down three)", got == mpost)
    notes_spec = {n["person_id"]: n["note"] for n in spec["notes"]}
    notes_ok = all(cur.execute("SELECT notes FROM persons WHERE person_id=?", (pid,)).fetchone()[0] == NOTES_BEFORE[pid] + notes_spec[pid] for pid in SUBJECTS)
    check("cluster hold notes appended exactly on all five subjects", notes_ok)
    strip = lambda d: {k: v for k, v in d.items() if k != "notes"}
    check("person rows otherwise unchanged on all five subjects", all(strip(person_row(cur, pid)) == strip(rows_before[pid]) for pid in SUBJECTS))
    facts_left = {pid: sorted(x[0] for x in cur.execute("SELECT fact_id FROM facts WHERE person_id=?", (pid,))) for pid in SUBJECTS}
    check("detached 1840 facts gone; remaining fact sets exact per subject",
          facts_left[963] == [1135, 11823, 17215, 17216] and facts_left[2588] == [2109, 2110, 2111, 18652, 18653, 18654, 18655]
          and facts_left[2590] == [2112, 2113, 2114, 18656, 18657, 18658, 18659] and facts_left[5032] == [4364, 12123, 21078, 21079]
          and facts_left[5101] == [4418, 21169, 21170, 21171, 21172]
          and cur.execute("SELECT COUNT(*) FROM citations WHERE citation_id IN (14725, 14726, 14727)").fetchone()[0] == 0)
    shapes_ok = True
    for pid in SUBJECTS:
        g = spec["subject_shapes"][str(pid)]
        got_links = sorted(x[0] for x in cur.execute("SELECT link_id FROM person_persona_links WHERE person_id=?", (pid,)))
        got_photos = cur.execute("SELECT id, photo_id, is_primary FROM person_photos WHERE person_id=? ORDER BY id", (pid,)).fetchall()
        want_photos = sorted((p["row_id"], p["photo_id"], p["is_primary"]) for p in g["photos"])
        got_rels = cur.execute("SELECT COUNT(*) FROM relationships WHERE person_a_id=? OR person_b_id=?", (pid, pid)).fetchone()[0]
        if got_links != sorted(g["persona_links"]) or [tuple(x) for x in got_photos] != want_photos or got_rels != 0:
            shapes_ok = False
    check("persona links, photo rows unchanged and zero relationship rows on all five subjects", shapes_ok)
    r5995 = person_row(cur, 5995)
    check("bystander 5995 gated fields unchanged", all(r5995[f] == row5995_before[f] for f in ("name", "birth_info", "death_info", "dataset_source")))
    check("untouched subjects' fact/citation layers unchanged (2590, 5101)", layer_digest(cur, 2590) == layer2590_before and layer_digest(cur, 5101) == layer5101_before)
    reg_path = sdir / "walter_durham_hold_register.json"
    reg = json.loads(reg_path.read_text()) if reg_path.exists() else {}
    na = reg.get("notes_appended", {})
    det = {d["fact_id"]: d for d in reg.get("detached", [])}
    det_ok = True
    for d in spec["detaches"]:
        e = det.get(d["fact_id"])
        if not e or e["person_id"] != d["person_id"] or e["reason"] != d["reason"]:
            det_ok = False
            continue
        f = e["fact"]
        if f["fact_type"] != d["fact"]["fact_type"] or f["date_string"] != d["fact"]["date_string"] or f["place_string"] != d["fact"]["place_string"] or f["value_string"] != d["fact"]["value_string"]:
            det_ok = False
        cs = e["citations"]
        if len(cs) != 1 or cs[0]["citation_id"] != d["citations"][0]["citation_id"] or cs[0]["source_id"] != 686 or cs[0]["evidence_text"] != d["citations"][0]["evidence_text"]:
            det_ok = False
    check("register records all five note appends and the three detached facts with full rows and reasons",
          all(na.get(str(pid), {}).get("before") == NOTES_BEFORE[pid] and na.get(str(pid), {}).get("after") == NOTES_BEFORE[pid] + notes_spec[pid] for pid in SUBJECTS)
          and det_ok and reg.get("pre_counts") == base and reg.get("post_counts") == mpost
          and reg.get("fingerprints_pre", {}).get("5101") == spec["fingerprints"]["5101"]
          and set(reg.get("fingerprints_pre", {}).keys()) == {"963", "2588", "2590", "5032", "5101"}
          and set(reg.get("fingerprints_post", {}).keys()) == {"963", "2588", "2590", "5032", "5101"})
    con.close()
    r2 = run_apply(sdir, db)
    check("second run is idempotent (ALREADY APPLIED, exit 0)", r2.returncode == 0 and "ALREADY APPLIED" in r2.stdout)
    # Negative test 1: tamper the armed 5032 fingerprint; apply must abort and change nothing.
    tmp2 = Path(tempfile.mkdtemp(prefix="durham-hold-harness-neg-"))
    sdir2 = tmp2 / "fixes" / "walter-durham-hold"
    sdir2.mkdir(parents=True)
    shutil.copyfile(str(HERE / "apply_walter_durham_hold.py"), str(sdir2 / "apply_walter_durham_hold.py"))
    db2 = tmp2 / "mock.db"
    build_mock(db2)
    bad = json.loads((sdir / "walter_durham_hold_package.json").read_text())
    bad["fingerprints"]["5032"] = "0" * 64
    (sdir2 / "walter_durham_hold_package.json").write_text(json.dumps(bad))
    con = sqlite3.connect(str(db2))
    before2 = counts_of(con.cursor())
    con.close()
    r3 = run_apply(sdir2, db2)
    con = sqlite3.connect(str(db2))
    cur = con.cursor()
    after2 = counts_of(cur)
    n5032 = cur.execute("SELECT notes FROM persons WHERE person_id=5032").fetchone()[0]
    f15925 = cur.execute("SELECT COUNT(*) FROM facts WHERE fact_id=15925").fetchone()[0]
    con.close()
    check("tampered 5032 fingerprint aborts with no writes", r3.returncode == 1 and "ABORT" in r3.stdout and before2 == after2 and n5032 == NOTES_5032 and f15925 == 1)
    # Negative test 2: hold marker already present on one profile at baseline
    # counts; apply must abort as inconsistent and change nothing.
    tmp3 = Path(tempfile.mkdtemp(prefix="durham-hold-harness-neg2-"))
    sdir3 = tmp3 / "fixes" / "walter-durham-hold"
    sdir3.mkdir(parents=True)
    shutil.copyfile(str(HERE / "apply_walter_durham_hold.py"), str(sdir3 / "apply_walter_durham_hold.py"))
    shutil.copyfile(str(sdir / "walter_durham_hold_package.json"), str(sdir3 / "walter_durham_hold_package.json"))
    db3 = tmp3 / "mock.db"
    build_mock(db3)
    con = sqlite3.connect(str(db3))
    con.execute("UPDATE persons SET notes=? WHERE person_id=2590", (NOTES_2590 + notes_spec[2590],))
    con.commit()
    before3 = counts_of(con.cursor())
    con.close()
    r4 = run_apply(sdir3, db3)
    con = sqlite3.connect(str(db3))
    cur = con.cursor()
    after3 = counts_of(cur)
    n963 = cur.execute("SELECT notes FROM persons WHERE person_id=963").fetchone()[0]
    f15923 = cur.execute("SELECT COUNT(*) FROM facts WHERE fact_id=15923").fetchone()[0]
    con.close()
    check("pre-present hold marker aborts as inconsistent with no writes", r4.returncode == 1 and "inconsistent state" in r4.stdout and before3 == after3 and n963 == NOTES_963 and f15923 == 1)
    failed = [n for n, ok in CHECKS if not ok]
    print("HARNESS COMPLETE: " + str(len(CHECKS) - len(failed)) + "/" + str(len(CHECKS)) + " checks passed", flush=True)
    return 1 if failed else 0

if __name__ == "__main__":
    sys.exit(main())
