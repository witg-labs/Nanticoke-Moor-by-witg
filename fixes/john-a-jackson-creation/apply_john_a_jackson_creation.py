import hashlib, json, os, shutil, sqlite3, sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
SPEC_PATH = HERE / "john_a_jackson_creation_package.json"
REGISTER_PATH = HERE / "john_a_jackson_creation_register.json"
TABLES = ["persons", "facts", "citations", "relationships", "sources", "person_photos", "person_obituaries", "personas", "person_persona_links"]

def db_path():
    env = os.environ.get("JOHN_A_JACKSON_DB")
    if env:
        return Path(env)
    return HERE.parents[1] / "preservation_output" / "genealogy_preservation.db"

def fingerprint(cur, pid):
    h = hashlib.sha256()
    facts = cur.execute("SELECT fact_id, fact_type, date_string, place_string, value_string FROM facts WHERE person_id=? ORDER BY fact_id", (pid,)).fetchall()
    for f in facts:
        h.update(("|F" + str(f[0]) + "|" + str(f[1]) + "|" + str(f[2]) + "|" + str(f[3]) + "|" + str(f[4])).encode("utf-8", "replace"))
        for c in cur.execute("SELECT citation_id, source_id, evidence_text FROM citations WHERE fact_id=? ORDER BY citation_id", (f[0],)).fetchall():
            h.update(("|C" + str(c[0]) + "|" + str(c[1]) + "|" + str(c[2])).encode("utf-8", "replace"))
    return h.hexdigest()

def counts(cur):
    return {t: cur.execute("SELECT COUNT(*) FROM " + t).fetchone()[0] for t in TABLES}

def rowdict(cur, sql, args):
    cur.execute(sql, args)
    cols = [d[0] for d in cur.description]
    r = cur.fetchone()
    return dict(zip(cols, r)) if r else None

def rowsdict(cur, sql, args):
    cur.execute(sql, args)
    cols = [d[0] for d in cur.description]
    return [dict(zip(cols, r)) for r in cur.fetchall()]

def check_bystanders(cur, spec):
    for pid_s, g in spec["bystanders"].items():
        pid = int(pid_s)
        row = rowdict(cur, "SELECT * FROM persons WHERE person_id=?", (pid,))
        if not row:
            raise RuntimeError("bystander missing: profile " + str(pid))
        if row.get("name") != g["name"]:
            raise RuntimeError("bystander gate failed on " + str(pid) + ": name is " + repr(row.get("name")) + ", expected " + repr(g["name"]))
        if (row.get("birth_info") or "") != g["birth_info"]:
            raise RuntimeError("bystander gate failed on " + str(pid) + ": birth_info is " + repr(row.get("birth_info")) + ", expected " + repr(g["birth_info"]))
        if g["death_info_contains"] not in (row.get("death_info") or ""):
            raise RuntimeError("bystander gate failed on " + str(pid) + ": death_info " + repr(row.get("death_info")) + " does not contain " + repr(g["death_info_contains"]))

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
    eg = spec["exists_gate"]
    exists = cur.execute("SELECT COUNT(*) FROM persons WHERE name=? AND birth_info LIKE ?", (eg["name"], "%" + eg["birth_info_contains"] + "%")).fetchone()[0]
    if pre == spec["post"] and exists >= 1:
        print("ALREADY APPLIED: post-state counts match and the John A. Jackson (1869) profile exists. Nothing done.")
        return 0
    if pre != spec["baseline"]:
        print("ABORT: baseline mismatch. got " + json.dumps(pre) + " expected " + json.dumps(spec["baseline"]))
        return 1
    if exists >= 1:
        print("ABORT: a person named " + repr(eg["name"]) + " with birth_info containing " + repr(eg["birth_info_contains"]) + " already exists, but counts are at baseline. Inconsistent state; nothing done.")
        return 1
    # Exists gate, second assertion: the creation target must not already
    # exist under the plain recorded name either. Profile 418 holds the
    # plain name "John A. Jackson" but its birth_info is "1816", so it does
    # not trip this guard; a plain-named person whose birth_info contains
    # "1869" would be the same man already profiled.
    plain_name = spec["new_persona"]["name_as_recorded"]
    if plain_name != eg["name"]:
        plain_holders = [r[0] for r in cur.execute("SELECT person_id FROM persons WHERE name=? AND birth_info LIKE ?", (plain_name, "%" + eg["birth_info_contains"] + "%")).fetchall()]
        if plain_holders:
            print("ABORT: a person named " + repr(plain_name) + " with birth_info containing " + repr(eg["birth_info_contains"]) + " already exists (profile(s) " + str(plain_holders) + "); the creation target already exists under the plain name, but counts are at baseline. Nothing done.")
            return 1
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    backup = db.with_name(db.name + ".backup-" + stamp)
    shutil.copyfile(str(db), str(backup))
    print("backup: " + str(backup))
    applied_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    register = {"package": spec["package"], "applied_at": applied_at, "backup": str(backup), "pre_counts": pre,
                "detached_facts": [], "notes_appended": {}, "spotted_followups": spec["spotted_followups"]}
    try:
        cur.execute("BEGIN IMMEDIATE")
        # Fingerprint gates on the two parent profiles.
        for pid_s, fp in spec["fingerprints"].items():
            pid = int(pid_s)
            if not cur.execute("SELECT 1 FROM persons WHERE person_id=?", (pid,)).fetchone():
                raise RuntimeError("person missing: " + str(pid))
            if fingerprint(cur, pid) != fp:
                raise RuntimeError("fingerprint mismatch on profile " + str(pid))
        check_bystanders(cur, spec)
        # Source-text gate: citation 658 carries the jacksnja.htm text this
        # package copies verbatim onto the new profile's citations.
        g = spec["source_citation_gate"]
        cit = rowdict(cur, "SELECT * FROM citations WHERE citation_id=?", (g["citation_id"],))
        if not cit:
            raise RuntimeError("source citation gate failed: citation " + str(g["citation_id"]) + " missing")
        if cit["fact_id"] != g["fact_id"]:
            raise RuntimeError("source citation gate failed: citation " + str(g["citation_id"]) + " sits on fact " + str(cit["fact_id"]) + ", expected " + str(g["fact_id"]))
        if cit["source_id"] != g["source_id"]:
            raise RuntimeError("source citation gate failed: citation " + str(g["citation_id"]) + " source_id is " + str(cit["source_id"]) + ", expected " + str(g["source_id"]))
        host_fact = rowdict(cur, "SELECT * FROM facts WHERE fact_id=?", (g["fact_id"],))
        if not host_fact or host_fact["person_id"] != g["person_id"]:
            raise RuntimeError("source citation gate failed: fact " + str(g["fact_id"]) + " is not on person " + str(g["person_id"]))
        jacksnja_text = cit.get("evidence_text")
        if not jacksnja_text or not str(jacksnja_text).strip():
            raise RuntimeError("source citation gate failed: citation " + str(g["citation_id"]) + " evidence_text is empty")
        for needle in g["must_contain"]:
            if needle not in jacksnja_text:
                raise RuntimeError("source citation gate failed: citation " + str(g["citation_id"]) + " evidence_text does not contain " + repr(needle))
        register["source_citation"] = {"citation_id": g["citation_id"], "fact_id": g["fact_id"], "source_id": g["source_id"], "evidence_text": jacksnja_text}
        # Exact-name collision gate: persons.name is UNIQUE in the live
        # schema, and profile 418 already holds "John A. Jackson". Abort
        # cleanly here rather than crash on the INSERT.
        newp = spec["new_person"]
        holders = [r[0] for r in cur.execute("SELECT person_id FROM persons WHERE name=?", (newp["name"],)).fetchall()]
        if holders:
            raise RuntimeError("name collision: persons.name UNIQUE already held by profile(s) " + str(holders) + " for name " + repr(newp["name"]) + "; this package cannot create a second profile with that exact name. Ruling required (archive convention: disambiguate with life years, e.g. 'John A. Jackson (1869-1939)'). No writes made.")
        # Detach gates: record each fenced fact and its citations in full.
        pre_fact_counts = {}
        for d in spec["facts_detach"]:
            f = rowdict(cur, "SELECT * FROM facts WHERE fact_id=?", (d["fact_id"],))
            if not f or f["person_id"] != d["person_id"]:
                raise RuntimeError("detach gate failed on fact " + str(d["fact_id"]))
            cits = rowsdict(cur, "SELECT * FROM citations WHERE fact_id=? ORDER BY citation_id", (d["fact_id"],))
            if sorted(c["citation_id"] for c in cits) != sorted(d["citation_ids"]):
                raise RuntimeError("detach citation set mismatch on fact " + str(d["fact_id"]) + ": carries " + str(sorted(c["citation_id"] for c in cits)) + ", spec says " + str(sorted(d["citation_ids"])))
            register["detached_facts"].append({"fact": f, "citations": cits})
            pre_fact_counts[d["person_id"]] = cur.execute("SELECT COUNT(*) FROM facts WHERE person_id=?", (d["person_id"],)).fetchone()[0]
        # Mutations.
        for d in spec["facts_detach"]:
            cur.execute("DELETE FROM citations WHERE fact_id=?", (d["fact_id"],))
            cur.execute("DELETE FROM facts WHERE fact_id=?", (d["fact_id"],))
        cur.execute("INSERT INTO persons (name, first_name, middle_name, maiden_name, married_last_name, suffix, birth_info, death_info, notes, dataset_source, source_page, evidence_level) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                    (newp["name"], newp["first_name"], newp["middle_name"], newp["maiden_name"], newp["married_last_name"], newp["suffix"], newp["birth_info"], newp["death_info"], newp["notes"], newp["dataset_source"], newp["source_page"], newp["evidence_level"]))
        new_id = cur.lastrowid
        register["new_person_id"] = new_id
        register["new_person"] = rowdict(cur, "SELECT * FROM persons WHERE person_id=?", (new_id,))
        new_fact_ids, new_cit_ids, name_cit_id = [], [], None
        register["new_facts"] = []
        register["new_citations"] = []
        for nf in spec["new_facts"]:
            cur.execute("INSERT INTO facts (person_id, fact_type, date_string, place_string, value_string, place_id) VALUES (?,?,?,?,?,NULL)",
                        (new_id, nf["fact_type"], nf["date_string"], nf["place_string"], nf["value_string"]))
            fid = cur.lastrowid
            cur.execute("INSERT INTO citations (fact_id, source_id, evidence_text) VALUES (?,?,?)", (fid, spec["citation_source_id"], jacksnja_text))
            cid = cur.lastrowid
            new_fact_ids.append(fid)
            new_cit_ids.append(cid)
            if nf["fact_type"] == "Name":
                name_cit_id = cid
            register["new_facts"].append(rowdict(cur, "SELECT * FROM facts WHERE fact_id=?", (fid,)))
            register["new_citations"].append(rowdict(cur, "SELECT * FROM citations WHERE citation_id=?", (cid,)))
        if name_cit_id is None:
            raise RuntimeError("spec carries no Name fact for the new profile")
        np = spec["new_persona"]
        recorded = {"cluster_citation_ids": sorted(new_cit_ids), "evidence_text": jacksnja_text, "name_from": "record"}
        cur.execute("INSERT INTO personas (source_id, citation_id, name_as_recorded, recorded_text, created_by, created_at) VALUES (?,?,?,?,?,?)",
                    (np["source_id"], name_cit_id, np["name_as_recorded"], json.dumps(recorded, sort_keys=True), np["created_by"], applied_at))
        persona_id = cur.lastrowid
        register["new_persona"] = rowdict(cur, "SELECT * FROM personas WHERE persona_id=?", (persona_id,))
        cur.execute("INSERT INTO person_persona_links (persona_id, person_id, status, rationale, decided_in, decided_at) VALUES (?,?,?,?,?,?)",
                    (persona_id, new_id, np["link_status"], np["link_rationale"], np["decided_in"], applied_at))
        link_id = cur.lastrowid
        register["new_persona_link"] = rowdict(cur, "SELECT * FROM person_persona_links WHERE link_id=?", (link_id,))
        register["new_relationships"] = []
        for nr in spec["new_relationships"]:
            cur.execute("INSERT INTO relationships (person_a_id, person_b_id, relationship_type, evidence_text, certainty) VALUES (?,?,?,?,?)",
                        (new_id, nr["parent_id"], nr["relationship_type"], nr["evidence_text"], nr["certainty"]))
            register["new_relationships"].append(rowdict(cur, "SELECT * FROM relationships WHERE id=?", (cur.lastrowid,)))
        for pid_s, na in spec["notes_append"].items():
            pid = int(pid_s)
            before = cur.execute("SELECT notes FROM persons WHERE person_id=?", (pid,)).fetchone()[0] or ""
            after = before
            if na["marker"] not in before:
                after = (before + na["text"]) if before.strip() else na["text"].lstrip()
                cur.execute("UPDATE persons SET notes=? WHERE person_id=?", (after, pid))
            register["notes_appended"][pid_s] = {"before": before, "after": after}
        # Post gates, still inside the transaction.
        post = counts(cur)
        if post != spec["post"]:
            raise RuntimeError("post counts mismatch: got " + json.dumps(post) + " expected " + json.dumps(spec["post"]))
        for d in spec["facts_detach"]:
            if cur.execute("SELECT 1 FROM facts WHERE fact_id=?", (d["fact_id"],)).fetchone():
                raise RuntimeError("detached fact still present: " + str(d["fact_id"]))
            for cid in d["citation_ids"]:
                if cur.execute("SELECT 1 FROM citations WHERE citation_id=?", (cid,)).fetchone():
                    raise RuntimeError("detached citation still present: " + str(cid))
            now_n = cur.execute("SELECT COUNT(*) FROM facts WHERE person_id=?", (d["person_id"],)).fetchone()[0]
            detached_here = sum(1 for x in spec["facts_detach"] if x["person_id"] == d["person_id"])
            if now_n != pre_fact_counts[d["person_id"]] - detached_here:
                raise RuntimeError("fact count after detach wrong on profile " + str(d["person_id"]))
        got_facts = sorted(r[0] for r in cur.execute("SELECT fact_id FROM facts WHERE person_id=?", (new_id,)))
        if got_facts != sorted(new_fact_ids):
            raise RuntimeError("new profile fact set mismatch: " + str(got_facts))
        for fid in new_fact_ids:
            cits = rowsdict(cur, "SELECT * FROM citations WHERE fact_id=?", (fid,))
            if len(cits) != 1 or cits[0]["source_id"] != spec["citation_source_id"] or cits[0]["evidence_text"] != jacksnja_text:
                raise RuntimeError("new fact citation gate failed on fact " + str(fid))
        rels = rowsdict(cur, "SELECT * FROM relationships WHERE person_a_id=? OR person_b_id=?", (new_id, new_id))
        if len(rels) != len(spec["new_relationships"]):
            raise RuntimeError("new profile relationship count mismatch: " + str(len(rels)))
        for nr in spec["new_relationships"]:
            hit = [r for r in rels if r["person_a_id"] == new_id and r["person_b_id"] == nr["parent_id"] and r["relationship_type"] == nr["relationship_type"]]
            if len(hit) != 1:
                raise RuntimeError("new profile child_of row missing for parent " + str(nr["parent_id"]))
        prow = rowdict(cur, "SELECT * FROM personas WHERE persona_id=?", (persona_id,))
        if not prow or prow["source_id"] != np["source_id"] or prow["citation_id"] != name_cit_id or prow["name_as_recorded"] != np["name_as_recorded"]:
            raise RuntimeError("new persona gate failed")
        if json.loads(prow["recorded_text"]) != recorded:
            raise RuntimeError("new persona recorded_text gate failed")
        lrow = rowdict(cur, "SELECT * FROM person_persona_links WHERE link_id=?", (link_id,))
        if not lrow or lrow["persona_id"] != persona_id or lrow["person_id"] != new_id or lrow["status"] != np["link_status"]:
            raise RuntimeError("new persona link gate failed")
        for pid_s, na in spec["notes_append"].items():
            notes_now = cur.execute("SELECT notes FROM persons WHERE person_id=?", (int(pid_s),)).fetchone()[0] or ""
            if na["marker"] not in notes_now:
                raise RuntimeError("package note missing on profile " + pid_s)
        check_bystanders(cur, spec)
        register["post_counts"] = post
        cur.execute("COMMIT")
    except Exception as e:
        cur.execute("ROLLBACK")
        print("ABORT: " + str(e) + " (transaction rolled back; DB unchanged apart from the backup file)")
        return 1
    REGISTER_PATH.write_text(json.dumps(register, indent=1, sort_keys=True))
    print("APPLIED. new person_id: " + str(register["new_person_id"]) + ". post counts: " + json.dumps(post))
    print("register: " + str(REGISTER_PATH))
    return 0

if __name__ == "__main__":
    sys.exit(main())
