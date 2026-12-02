import json, os, shutil, sqlite3, sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
SPEC_PATH = HERE / "choir_name_only_package.json"
REGISTER_PATH = HERE / "choir_name_only_register.json"
TABLES = ["persons", "facts", "citations", "relationships", "sources", "person_photos", "person_obituaries", "personas", "person_persona_links"]

def db_path():
    env = os.environ.get("CHOIR_NAME_ONLY_DB")
    if env:
        return Path(env)
    return HERE.parents[1] / "preservation_output" / "genealogy_preservation.db"

def counts(cur):
    return {t: cur.execute("SELECT COUNT(*) FROM " + t).fetchone()[0] for t in TABLES}

def rowdict(cur, sql, args):
    cur.execute(sql, args)
    cols = [d[0] for d in cur.description]
    r = cur.fetchone()
    return dict(zip(cols, r)) if r else None

def main():
    spec = json.loads(SPEC_PATH.read_text())
    db = db_path()
    if not db.exists():
        print("ABORT: DB not found at " + str(db))
        return 1
    con = sqlite3.connect(str(db))
    con.isolation_level = None
    cur = con.cursor()
    pre = counts(cur)
    titles = [s["title"] for s in spec["new_sources"]]
    names = [p["name"] for p in spec["profiles"]]
    titles_present = cur.execute("SELECT COUNT(*) FROM sources WHERE title IN (" + ",".join("?" * len(titles)) + ")", titles).fetchone()[0]
    names_present = cur.execute("SELECT COUNT(*) FROM persons WHERE name IN (" + ",".join("?" * len(names)) + ")", names).fetchone()[0]
    if pre == spec["post"] and titles_present == len(titles) and names_present == len(names):
        print("ALREADY APPLIED: post-state counts match, both caption sources and all 16 name-only profiles exist. Nothing done.")
        return 0
    if pre != spec["baseline"]:
        print("ABORT: baseline mismatch. got " + json.dumps(pre) + " expected " + json.dumps(spec["baseline"]))
        return 1
    if names_present:
        found = [r[0] for r in cur.execute("SELECT name FROM persons WHERE name IN (" + ",".join("?" * len(names)) + ") ORDER BY name", names).fetchall()]
        print("ABORT: name gate: " + str(names_present) + " of the 16 captioned names already exist as profiles " + str(found) + ", but counts are at baseline. Inconsistent state; nothing done.")
        return 1
    if titles_present:
        found = [r[0] for r in cur.execute("SELECT title FROM sources WHERE title IN (" + ",".join("?" * len(titles)) + ") ORDER BY title", titles).fetchall()]
        print("ABORT: source gate: caption source title(s) already exist " + str(found) + ", but counts are at baseline. Inconsistent state; nothing done.")
        return 1
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    backup = db.with_name(db.name + ".backup-" + stamp)
    shutil.copyfile(str(db), str(backup))
    print("backup: " + str(backup))
    applied_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    register = {"package": spec["package"], "applied_at": applied_at, "backup": str(backup), "pre_counts": pre,
                "new_sources": [], "new_persons": [], "new_facts": [], "new_citations": [], "new_personas": [], "new_persona_links": []}
    defaults = spec["new_person_defaults"]
    np = spec["new_persona"]
    try:
        cur.execute("BEGIN IMMEDIATE")
        # Gates re-checked inside the transaction: neither caption source
        # title nor any of the 16 captioned names may already exist
        # (persons.name is UNIQUE in the live schema).
        for s in spec["new_sources"]:
            if cur.execute("SELECT 1 FROM sources WHERE title=?", (s["title"],)).fetchone():
                raise RuntimeError("source gate failed inside transaction: title already exists: " + repr(s["title"]))
        for p in spec["profiles"]:
            holders = [r[0] for r in cur.execute("SELECT person_id FROM persons WHERE name=?", (p["name"],)).fetchall()]
            if holders:
                raise RuntimeError("name gate failed inside transaction: persons.name already held by profile(s) " + str(holders) + " for name " + repr(p["name"]))
        # Create the two caption sources, capturing their ids.
        src_ids = {}
        for s in spec["new_sources"]:
            cur.execute("INSERT INTO sources (title, url, dataset) VALUES (?,?,?)", (s["title"], s["url"], s["dataset"]))
            src_ids[s["key"]] = cur.lastrowid
            register["new_sources"].append(rowdict(cur, "SELECT * FROM sources WHERE source_id=?", (src_ids[s["key"]],)))
        # Create the 16 name-only profiles, each with one Name fact, one
        # citation to its photo's caption source, one persona, one link.
        created = {}
        for p in spec["profiles"]:
            cur.execute("INSERT INTO persons (name, first_name, middle_name, maiden_name, married_last_name, suffix, birth_info, death_info, notes, dataset_source, source_page, evidence_level) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                        (p["name"], p["first_name"], p["middle_name"], p["maiden_name"], p["married_last_name"], p["suffix"],
                         defaults["birth_info"], defaults["death_info"], p["notes"], defaults["dataset_source"], defaults["source_page"], defaults["evidence_level"]))
            pid = cur.lastrowid
            cur.execute("INSERT INTO facts (person_id, fact_type, date_string, place_string, value_string, place_id) VALUES (?,?,?,?,?,NULL)",
                        (pid, "Name", None, None, p["name_fact_value"]))
            fid = cur.lastrowid
            cur.execute("INSERT INTO citations (fact_id, source_id, evidence_text) VALUES (?,?,?)", (fid, src_ids[p["photo"]], p["evidence_text"]))
            cid = cur.lastrowid
            recorded = {"cluster_citation_ids": [cid], "evidence_text": p["evidence_text"], "name_from": "record"}
            cur.execute("INSERT INTO personas (source_id, citation_id, name_as_recorded, recorded_text, created_by, created_at) VALUES (?,?,?,?,?,?)",
                        (src_ids[p["photo"]], cid, p["name_as_recorded"], json.dumps(recorded, sort_keys=True), np["created_by"], applied_at))
            persona_id = cur.lastrowid
            cur.execute("INSERT INTO person_persona_links (persona_id, person_id, status, rationale, decided_in, decided_at) VALUES (?,?,?,?,?,?)",
                        (persona_id, pid, np["link_status"], np["link_rationale"], np["decided_in"], applied_at))
            link_id = cur.lastrowid
            created[p["name"]] = {"person_id": pid, "fact_id": fid, "citation_id": cid, "persona_id": persona_id, "link_id": link_id}
            register["new_persons"].append(rowdict(cur, "SELECT * FROM persons WHERE person_id=?", (pid,)))
            register["new_facts"].append(rowdict(cur, "SELECT * FROM facts WHERE fact_id=?", (fid,)))
            register["new_citations"].append(rowdict(cur, "SELECT * FROM citations WHERE citation_id=?", (cid,)))
            register["new_personas"].append(rowdict(cur, "SELECT * FROM personas WHERE persona_id=?", (persona_id,)))
            register["new_persona_links"].append(rowdict(cur, "SELECT * FROM person_persona_links WHERE link_id=?", (link_id,)))
        # Post gates, still inside the transaction.
        post = counts(cur)
        if post != spec["post"]:
            raise RuntimeError("post counts mismatch: got " + json.dumps(post) + " expected " + json.dumps(spec["post"]))
        for s in spec["new_sources"]:
            srow = rowdict(cur, "SELECT * FROM sources WHERE source_id=?", (src_ids[s["key"]],))
            if not srow or srow["title"] != s["title"] or srow["url"] != s["url"] or srow["dataset"] != s["dataset"]:
                raise RuntimeError("new source gate failed for " + s["key"])
        for p in spec["profiles"]:
            c = created[p["name"]]
            pid = c["person_id"]
            prow = rowdict(cur, "SELECT * FROM persons WHERE person_id=?", (pid,))
            if (not prow or prow["name"] != p["name"] or prow["first_name"] != p["first_name"] or prow["middle_name"] != p["middle_name"]
                    or prow["maiden_name"] != p["maiden_name"] or prow["married_last_name"] != p["married_last_name"] or prow["suffix"] != p["suffix"]
                    or prow["birth_info"] != defaults["birth_info"] or prow["death_info"] != defaults["death_info"] or prow["notes"] != p["notes"]
                    or prow["dataset_source"] != defaults["dataset_source"] or prow["source_page"] != defaults["source_page"]
                    or prow["evidence_level"] != defaults["evidence_level"]):
                raise RuntimeError("new person gate failed for " + repr(p["name"]))
            facts_on = cur.execute("SELECT fact_id FROM facts WHERE person_id=?", (pid,)).fetchall()
            if [r[0] for r in facts_on] != [c["fact_id"]]:
                raise RuntimeError("new profile fact set mismatch for " + repr(p["name"]) + ": " + str(facts_on))
            frow = rowdict(cur, "SELECT * FROM facts WHERE fact_id=?", (c["fact_id"],))
            if not frow or frow["fact_type"] != "Name" or frow["value_string"] != p["name_fact_value"] or frow["date_string"] is not None or frow["place_string"] is not None:
                raise RuntimeError("new Name fact gate failed for " + repr(p["name"]))
            cits = [dict(zip([d[0] for d in cur.description], r)) for r in cur.execute("SELECT * FROM citations WHERE fact_id=?", (c["fact_id"],)).fetchall()]
            if len(cits) != 1 or cits[0]["citation_id"] != c["citation_id"] or cits[0]["source_id"] != src_ids[p["photo"]] or cits[0]["evidence_text"] != p["evidence_text"]:
                raise RuntimeError("new citation gate failed for " + repr(p["name"]))
            per = rowdict(cur, "SELECT * FROM personas WHERE persona_id=?", (c["persona_id"],))
            if not per or per["source_id"] != src_ids[p["photo"]] or per["citation_id"] != c["citation_id"] or per["name_as_recorded"] != p["name_as_recorded"] or per["created_by"] != np["created_by"]:
                raise RuntimeError("new persona gate failed for " + repr(p["name"]))
            if json.loads(per["recorded_text"]) != {"cluster_citation_ids": [c["citation_id"]], "evidence_text": p["evidence_text"], "name_from": "record"}:
                raise RuntimeError("new persona recorded_text gate failed for " + repr(p["name"]))
            lrow = rowdict(cur, "SELECT * FROM person_persona_links WHERE link_id=?", (c["link_id"],))
            if not lrow or lrow["persona_id"] != c["persona_id"] or lrow["person_id"] != pid or lrow["status"] != np["link_status"] or lrow["rationale"] != np["link_rationale"] or lrow["decided_in"] != np["decided_in"]:
                raise RuntimeError("new persona link gate failed for " + repr(p["name"]))
            n_rel = cur.execute("SELECT COUNT(*) FROM relationships WHERE person_a_id=? OR person_b_id=?", (pid, pid)).fetchone()[0]
            if n_rel != 0:
                raise RuntimeError("new profile must carry no relationships: " + repr(p["name"]) + " has " + str(n_rel))
        register["post_counts"] = post
        register["created_ids"] = created
        cur.execute("COMMIT")
    except Exception as e:
        cur.execute("ROLLBACK")
        print("ABORT: " + str(e) + " (transaction rolled back; DB unchanged apart from the backup file)")
        return 1
    REGISTER_PATH.write_text(json.dumps(register, indent=1, sort_keys=True))
    ids = [created[p["name"]]["person_id"] for p in spec["profiles"]]
    print("APPLIED. new person_ids: " + str(ids) + ". post counts: " + json.dumps(post))
    print("register: " + str(REGISTER_PATH))
    return 0

if __name__ == "__main__":
    sys.exit(main())
