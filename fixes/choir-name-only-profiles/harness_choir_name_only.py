import hashlib, json, os, shutil, sqlite3, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
APPLY = "apply_choir_name_only.py"
SPEC = "choir_name_only_package.json"
REGISTER = "choir_name_only_register.json"
EXPECTED_NAMES = ["Julia Morris", "Gloria Morgan", "Edna Mae (Carney) Grigsby Carney", "Corrine (Sammons) Christiansen",
                  "Cordelia (Carney) Rockford", "Clarissa (Morgan) Mosley", "Naomi (Mosley) Ridgeway", "Victorine (Coker) Durham",
                  "Ruth Lee (Carney) Sowell", "Glendon Mosley", "Amiel Lee Durham Sr", "Beatrice (Clark) Ridgway",
                  "Betty (Carney) Seeney", "Liza/Eliza Morris", "Harry R. Snead", 'Harriet "Sissy" (Carney) Street']
EXPECTED_BASELINE = {"persons": 3828, "facts": 25906, "citations": 35494, "relationships": 3917, "sources": 2714,
                     "person_photos": 3209, "person_obituaries": 122, "personas": 23459, "person_persona_links": 23459}
EXPECTED_POST = {"persons": 3844, "facts": 25922, "citations": 35510, "relationships": 3917, "sources": 2716,
                 "person_photos": 3209, "person_obituaries": 122, "personas": 23475, "person_persona_links": 23475}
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

# Mock schema mirrors the live constraints: persons.name UNIQUE,
# UNIQUE(persona_id, person_id) on person_persona_links, and
# UNIQUE(person_a_id, person_b_id, relationship_type) on relationships
# (the constraint whose absence from an earlier mock let a package abort
# on the live DB; see the Agnes disentangle fixup, 2026-12-02).
SCHEMA = [
    "CREATE TABLE persons (person_id INTEGER PRIMARY KEY, name TEXT UNIQUE, source_page TEXT, birth_info TEXT, death_info TEXT, notes TEXT, dataset_source TEXT DEFAULT 'lynncjackson', first_name TEXT, middle_name TEXT, maiden_name TEXT, married_last_name TEXT, evidence_level INTEGER DEFAULT 1, suffix TEXT)",
    "CREATE TABLE facts (fact_id INTEGER PRIMARY KEY, person_id INTEGER, fact_type TEXT NOT NULL, date_string TEXT, place_string TEXT, value_string TEXT, place_id INTEGER)",
    "CREATE TABLE citations (citation_id INTEGER PRIMARY KEY, fact_id INTEGER, source_id INTEGER, evidence_text TEXT)",
    "CREATE TABLE relationships (id INTEGER PRIMARY KEY, person_a_id INTEGER, person_b_id INTEGER, relationship_type TEXT, evidence_text TEXT, certainty TEXT DEFAULT 'confirmed', UNIQUE (person_a_id, person_b_id, relationship_type))",
    "CREATE TABLE sources (source_id INTEGER PRIMARY KEY, title TEXT, url TEXT, dataset TEXT)",
    "CREATE TABLE person_photos (id INTEGER PRIMARY KEY, person_id INTEGER, photo_id INTEGER, confidence_score REAL, is_primary INTEGER NOT NULL DEFAULT 0)",
    "CREATE TABLE person_obituaries (id INTEGER PRIMARY KEY, person_id INTEGER, obituary_id INTEGER, role TEXT, confidence_score REAL)",
    "CREATE TABLE personas (persona_id INTEGER PRIMARY KEY, source_id INTEGER, citation_id INTEGER, name_as_recorded TEXT, recorded_text TEXT, created_by TEXT NOT NULL, created_at TEXT NOT NULL)",
    "CREATE TABLE persona_facts (persona_fact_id INTEGER PRIMARY KEY, persona_id INTEGER NOT NULL, fact_type TEXT NOT NULL, date_string TEXT, place_string TEXT, value_string TEXT, place_id INTEGER)",
    "CREATE TABLE person_persona_links (link_id INTEGER PRIMARY KEY, persona_id INTEGER NOT NULL, person_id INTEGER NOT NULL, status TEXT NOT NULL, rationale TEXT, decided_in TEXT, decided_at TEXT, UNIQUE (persona_id, person_id))",
    "CREATE TABLE unified_photo_catalog (photo_id INTEGER PRIMARY KEY, primary_person_id INTEGER)",
    "CREATE TABLE photo_catalog (photo_id INTEGER PRIMARY KEY, primary_person_id INTEGER)",
]
TABLES = ["persons", "facts", "citations", "relationships", "sources", "person_photos", "person_obituaries", "personas", "person_persona_links"]
DELTAS = {"persons": 16, "facts": 16, "citations": 16, "relationships": 0, "sources": 2, "person_photos": 0, "person_obituaries": 0, "personas": 16, "person_persona_links": 16}

def build_mock(db):
    con = sqlite3.connect(str(db))
    cur = con.cursor()
    for s in SCHEMA:
        cur.execute(s)
    # Filler sources whose titles must NOT collide with the new caption titles.
    cur.execute("INSERT INTO sources VALUES (?,?,?,?)", (67, "Record: jacksnja.htm", "jacksnja.htm", "lynncjackson"))
    cur.execute("INSERT INTO sources VALUES (?,?,?,?)", (623, "Mitsawokett obituaries", None, "mitsawokett"))
    # Filler persons: one carries a NULL-source citation (a live shape:
    # citations with source_id NULL exist in the real DB), one is a plain
    # bystander; a relationship row exercises the relationships table.
    cur.execute("INSERT INTO persons VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (5001, "Filler Person One", "mock.htm", "1900", "1970", "filler notes", "lynncjackson", "Filler", "", "", "One", 3, None))
    cur.execute("INSERT INTO persons VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (5002, "Filler Person Two", "mock.htm", None, None, "", "lynncjackson", "Filler", "", "", "Two", 3, None))
    cur.execute("INSERT INTO facts VALUES (?,?,?,?,?,?,?)", (9001, 5001, "Name", None, None, "Filler Person One", None))
    cur.execute("INSERT INTO citations VALUES (?,?,?,?)", (9001, 9001, 67, "Filler source text."))
    cur.execute("INSERT INTO facts VALUES (?,?,?,?,?,?,?)", (9002, 5001, "Birth", "1900", None, None, None))
    cur.execute("INSERT INTO citations VALUES (?,?,?,?)", (9002, 9002, None, "mock NULL-source citation (live shape: citations with source_id NULL)"))
    cur.execute("INSERT INTO relationships VALUES (?,?,?,?,?,?)", (9001, 5002, 5001, "child_of", "GEDCOM Family tree linkage", "confirmed"))
    cur.execute("INSERT INTO personas VALUES (?,?,?,?,?,?,?)", (9001, 67, 9001, "Filler Person One", "{}", "harness", "2026-12-02"))
    cur.execute("INSERT INTO person_persona_links VALUES (?,?,?,?,?,?,?)", (9001, 9001, 5001, "accepted", None, "backfill", None))
    con.commit()
    con.close()

def counts_of(db):
    con = sqlite3.connect(str(db))
    got = {t: con.execute("SELECT COUNT(*) FROM " + t).fetchone()[0] for t in TABLES}
    con.close()
    return got

def rearm(db):
    spec = json.loads((HERE / SPEC).read_text())
    base = counts_of(db)
    spec["baseline"] = base
    spec["post"] = {t: base[t] + DELTAS[t] for t in TABLES}
    return spec

def stage(tmp, spec):
    sdir = tmp / "fixes" / "choir-name-only-profiles"
    sdir.mkdir(parents=True)
    shutil.copyfile(str(HERE / APPLY), str(sdir / APPLY))
    (sdir / SPEC).write_text(json.dumps(spec))
    return sdir

def run_apply(sdir, db):
    env = dict(os.environ)
    env["CHOIR_NAME_ONLY_DB"] = str(db)
    return subprocess.run([sys.executable, str(sdir / APPLY)], capture_output=True, text=True, env=env)

def main():
    shipped = json.loads((HERE / SPEC).read_text())
    check("shipped spec arms the briefed baseline and post counts",
          shipped["baseline"] == EXPECTED_BASELINE and shipped["post"] == EXPECTED_POST)
    check("shipped spec carries exactly the 16 captioned names, in order",
          [p["name"] for p in shipped["profiles"]] == EXPECTED_NAMES)
    check("shipped spec: post minus baseline equals the creation deltas (16 persons/facts/citations/personas/links, 2 sources, 0 relationships)",
          all(shipped["post"][t] - shipped["baseline"][t] == DELTAS[t] for t in TABLES))
    check("shipped spec: both source titles carry the believed-Mitsawokett-unconfirmed wording and dataset mitsawokett_photos",
          len(shipped["new_sources"]) == 2 and all("believed Mitsawokett, unconfirmed" in s["title"] and s["dataset"] == "mitsawokett_photos"
          and "believed to be from the Mitsawokett research collection, per Jequan, unconfirmed" in s["url"] for s in shipped["new_sources"]))
    check("shipped spec: every citation evidence_text quotes the caption row and names its person as recorded",
          all(p["name_as_recorded"] in p["evidence_text"] and "believed to be from the Mitsawokett research collection, per Jequan, unconfirmed" in p["evidence_text"] for p in shipped["profiles"]))
    check("shipped spec: Snead armed as persons.name 'Harry R. Snead' with name_as_recorded 'Rev. Harry R. Snead'; Liza armed under the exact captioned form 'Liza/Eliza Morris'",
          any(p["name"] == "Harry R. Snead" and p["name_as_recorded"] == "Rev. Harry R. Snead" and p["name_fact_value"] == "Harry R. Snead" for p in shipped["profiles"])
          and any(p["name"] == "Liza/Eliza Morris" and p["name_fact_value"] == "Liza/Eliza Morris" and p["name_as_recorded"] == "Liza/Eliza Morris" for p in shipped["profiles"]))
    # ---- MAIN: full mechanics against a temp spec copy re-armed from the
    # mock. The shipped spec JSON on disk is never touched.
    tmp = Path(tempfile.mkdtemp(prefix="choir-harness-main-"))
    db = tmp / "mock.db"
    build_mock(db)
    specB = rearm(db)
    sdir = stage(tmp, specB)
    con = sqlite3.connect(str(db))
    filler_before = {pid: con.execute("SELECT * FROM persons WHERE person_id=?", (pid,)).fetchone() for pid in (5001, 5002)}
    fp_before = fingerprint(con.cursor(), 5001)
    con.close()
    r = run_apply(sdir, db)
    print(r.stdout)
    check("MAIN: apply exits 0 on mock", r.returncode == 0 and "APPLIED" in r.stdout)
    check("MAIN: post counts match re-armed spec", counts_of(db) == specB["post"])
    con = sqlite3.connect(str(db))
    cur = con.cursor()
    src_titles = {s["key"]: cur.execute("SELECT source_id FROM sources WHERE title=?", (s["title"],)).fetchone() for s in specB["new_sources"]}
    check("MAIN: both caption sources created with armed title, url, and dataset",
          all(src_titles[s["key"]] for s in specB["new_sources"])
          and all(cur.execute("SELECT url, dataset FROM sources WHERE source_id=?", (src_titles[s["key"]][0],)).fetchone() == (s["url"], s["dataset"]) for s in specB["new_sources"]))
    src_ids = {k: v[0] for k, v in src_titles.items()}
    defaults = specB["new_person_defaults"]
    np = specB["new_persona"]
    persons_ok, facts_ok, personas_ok = True, True, True
    new_ids = []
    for p in specB["profiles"]:
        row = cur.execute("SELECT * FROM persons WHERE name=?", (p["name"],)).fetchone()
        if not row:
            persons_ok = False
            continue
        cols = [d[0] for d in cur.description]
        d = dict(zip(cols, row))
        new_ids.append(d["person_id"])
        if not (d["first_name"] == p["first_name"] and d["middle_name"] == p["middle_name"] and d["maiden_name"] == p["maiden_name"]
                and d["married_last_name"] == p["married_last_name"] and d["suffix"] == p["suffix"] and d["birth_info"] == defaults["birth_info"]
                and d["death_info"] == defaults["death_info"] and d["notes"] == p["notes"] and d["dataset_source"] == defaults["dataset_source"]
                and d["source_page"] == defaults["source_page"] and d["evidence_level"] == defaults["evidence_level"]):
            persons_ok = False
        fs = cur.execute("SELECT fact_id, fact_type, date_string, place_string, value_string FROM facts WHERE person_id=?", (d["person_id"],)).fetchall()
        if len(fs) != 1 or fs[0][1] != "Name" or fs[0][2] is not None or fs[0][3] is not None or fs[0][4] != p["name_fact_value"]:
            facts_ok = False
            continue
        cs = cur.execute("SELECT citation_id, source_id, evidence_text FROM citations WHERE fact_id=?", (fs[0][0],)).fetchall()
        if len(cs) != 1 or cs[0][1] != src_ids[p["photo"]] or cs[0][2] != p["evidence_text"]:
            facts_ok = False
            continue
        per = cur.execute("SELECT * FROM personas WHERE citation_id=?", (cs[0][0],)).fetchone()
        if not per:
            personas_ok = False
            continue
        pcols = [d2[0] for d2 in cur.description]
        pd = dict(zip(pcols, per))
        rec = json.loads(pd["recorded_text"])
        link = cur.execute("SELECT * FROM person_persona_links WHERE persona_id=? AND person_id=?", (pd["persona_id"], d["person_id"])).fetchone()
        if not (pd["source_id"] == src_ids[p["photo"]] and pd["name_as_recorded"] == p["name_as_recorded"] and pd["created_by"] == np["created_by"]
                and rec == {"cluster_citation_ids": [cs[0][0]], "evidence_text": p["evidence_text"], "name_from": "record"}
                and link and link[3] == "accepted" and link[4] == np["link_rationale"] and link[5] == np["decided_in"]):
            personas_ok = False
    check("MAIN: all 16 person rows carry the armed fields (splits, level 1, empty dates, dataset_source, source_page, notes)", persons_ok and len(new_ids) == 16)
    check("MAIN: each new profile has exactly one Name fact with one citation to its photo's caption source carrying the armed caption quote", facts_ok)
    check("MAIN: each new profile has a persona and an accepted link with the cluster recorded_text", personas_ok)
    if new_ids:
        ph = ",".join("?" * len(new_ids))
        n_rel_new = cur.execute("SELECT COUNT(*) FROM relationships WHERE person_a_id IN (" + ph + ") OR person_b_id IN (" + ph + ")", new_ids + new_ids).fetchone()[0]
    else:
        n_rel_new = -1
    check("MAIN: no relationships touch any new profile and the relationships count is unchanged",
          n_rel_new == 0 and cur.execute("SELECT COUNT(*) FROM relationships").fetchone()[0] == specB["baseline"]["relationships"])
    filler_after = {pid: cur.execute("SELECT * FROM persons WHERE person_id=?", (pid,)).fetchone() for pid in (5001, 5002)}
    check("MAIN: filler profiles byte-identical, fingerprint unchanged, NULL-source citation shape survives",
          filler_before == filler_after and fingerprint(cur, 5001) == fp_before
          and cur.execute("SELECT COUNT(*) FROM citations WHERE citation_id=9002 AND source_id IS NULL").fetchone()[0] == 1)
    reg_path = sdir / REGISTER
    reg = json.loads(reg_path.read_text()) if reg_path.exists() else {}
    check("MAIN: register records both sources and all 16 created persons, facts, citations, personas, and links in full",
          len(reg.get("new_sources", [])) == 2 and len(reg.get("new_persons", [])) == 16 and len(reg.get("new_facts", [])) == 16
          and len(reg.get("new_citations", [])) == 16 and len(reg.get("new_personas", [])) == 16 and len(reg.get("new_persona_links", [])) == 16
          and sorted(x["name"] for x in reg.get("new_persons", [])) == sorted(EXPECTED_NAMES)
          and sorted(reg.get("created_ids", {}).keys()) == sorted(EXPECTED_NAMES))
    con.close()
    r2 = run_apply(sdir, db)
    check("MAIN: second run is idempotent (ALREADY APPLIED, exit 0)", r2.returncode == 0 and "ALREADY APPLIED" in r2.stdout)
    # Negative test: one of the 16 names already profiled. Insert a person
    # named 'Gloria Morgan' into a fresh mock, re-arm, and the apply must
    # abort at the name gate with no writes.
    tmpN = Path(tempfile.mkdtemp(prefix="choir-harness-neg1-"))
    dbN = tmpN / "mock.db"
    build_mock(dbN)
    con = sqlite3.connect(str(dbN))
    con.execute("INSERT INTO persons VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (6001, "Gloria Morgan", "mock.htm", None, None, "", "lynncjackson", "Gloria", "", "", "Morgan", 3, None))
    con.commit()
    con.close()
    specN = rearm(dbN)
    sdirN = stage(tmpN, specN)
    beforeN = counts_of(dbN)
    rN = run_apply(sdirN, dbN)
    check("negative: a pre-existing 'Gloria Morgan' profile aborts at the name gate with no writes",
          rN.returncode == 1 and "name gate" in rN.stdout and counts_of(dbN) == beforeN and not (sdirN / REGISTER).exists())
    # Negative test: a source already carrying the photo-1 caption title.
    # The apply must abort at the source gate with no writes.
    tmpS = Path(tempfile.mkdtemp(prefix="choir-harness-neg2-"))
    dbS = tmpS / "mock.db"
    build_mock(dbS)
    con = sqlite3.connect(str(dbS))
    con.execute("INSERT INTO sources VALUES (?,?,?,?)", (7001, shipped["new_sources"][0]["title"], None, "mitsawokett"))
    con.commit()
    con.close()
    specS = rearm(dbS)
    sdirS = stage(tmpS, specS)
    beforeS = counts_of(dbS)
    rS = run_apply(sdirS, dbS)
    check("negative: a pre-existing caption source title aborts at the source gate with no writes",
          rS.returncode == 1 and "source gate" in rS.stdout and counts_of(dbS) == beforeS and not (sdirS / REGISTER).exists())
    failed = [n for n, ok in CHECKS if not ok]
    print("HARNESS COMPLETE: " + str(len(CHECKS) - len(failed)) + "/" + str(len(CHECKS)) + " checks passed", flush=True)
    return 1 if failed else 0

if __name__ == "__main__":
    sys.exit(main())
