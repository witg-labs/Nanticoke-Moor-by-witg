import hashlib, json, os, shutil, sqlite3, sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
SPEC_PATH = HERE / "mary_lizzie_conaway_creation.json"
REGISTER_PATH = HERE / "mary_lizzie_conaway_creation_register.json"
TABLES = ["persons", "facts", "citations", "relationships", "sources", "person_photos", "person_obituaries", "personas", "person_persona_links"]
PERSON_FIELDS = ("name", "first_name", "middle_name", "maiden_name", "married_last_name", "suffix", "birth_info", "death_info", "dataset_source", "source_page", "evidence_level")
US = "\x1f"

def db_path():
    env = os.environ.get("MARY_LIZZIE_CONAWAY_DB")
    if env:
        return Path(env)
    return HERE.parents[1] / "preservation_output" / "genealogy_preservation.db"

def _val(s):
    return "NULL" if s is None else str(s)

def fingerprint(cur, pid):
    # The arming audit's algorithm (fixes/thompson-8382-audit/audit_8382.py),
    # verbatim in structure: person row, then facts, then all citations on
    # those facts ordered by citation_id, then fact_quality_flags rows; every
    # field rendered with None -> "NULL" and joined with the unit separator.
    # Outer queries are materialized with fetchall before any inner query.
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

def rel_ids_touching(cur, pid):
    return sorted(r[0] for r in cur.execute("SELECT id FROM relationships WHERE person_a_id=? OR person_b_id=?", (pid, pid)).fetchall())

def person_gate(cur, pid, gate, label):
    row = rowdict(cur, "SELECT * FROM persons WHERE person_id=?", (pid,))
    if not row:
        raise RuntimeError(label + " missing: profile " + str(pid))
    for field in PERSON_FIELDS + ("notes",):
        if row.get(field) != gate[field]:
            raise RuntimeError(label + " gate failed: " + field + " on " + str(pid) + " is " + repr(row.get(field)) + ", expected " + repr(gate[field]))
    return row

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
    nperson = spec["new_person"]
    nsource = spec["new_source"]
    # ALREADY APPLIED check: post counts, the new source and profile exist, and
    # the profile carries exactly the armed relationship shape (1 spouse,
    # 3 child_of, 3 parent_of).
    holder = rowdict(cur, "SELECT * FROM persons WHERE name=?", (nperson["name"],))
    src = rowdict(cur, "SELECT * FROM sources WHERE title=?", (nsource["title"],))
    rel_shape_ok = False
    if holder:
        types = sorted(r[0] for r in cur.execute("SELECT relationship_type FROM relationships WHERE person_a_id=? OR person_b_id=?", (holder["person_id"], holder["person_id"])).fetchall())
        rel_shape_ok = types == ["child_of", "child_of", "child_of", "parent_of", "parent_of", "parent_of", "spouse"]
    if pre == spec["post"] and holder and src and rel_shape_ok:
        print("ALREADY APPLIED: post-state counts match, the FamilySearch Tree source and the Mary Lizzie Conaway profile exist with her seven relationship rows. Nothing done.")
        return 0
    if pre != spec["baseline"]:
        print("ABORT: baseline mismatch. got " + json.dumps(pre) + " expected " + json.dumps(spec["baseline"]))
        return 1
    if holder:
        print("ABORT: name collision: a person named " + repr(nperson["name"]) + " already exists (profile " + str(holder["person_id"]) + ") but counts are at baseline. Nothing done.")
        return 1
    if src:
        print("ABORT: source gate: a source titled " + repr(nsource["title"]) + " already exists (source " + str(src["source_id"]) + ") but counts are at baseline. Nothing done.")
        return 1
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    backup = db.with_name(db.name + ".backup-" + stamp)
    shutil.copyfile(str(db), str(backup))
    print("backup: " + str(backup))
    applied_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    register = {"package": spec["package"], "applied_at": applied_at, "backup": str(backup), "pre_counts": pre,
                "run_order": spec["run_order"], "certainty_decision": spec["certainty_decision"],
                "dataset_decision": nsource["dataset_decision"],
                "new_source": None, "new_person": None, "new_facts": [], "new_persona": None,
                "new_persona_link": None, "new_relationships": [], "followups": spec["followups"]}
    try:
        cur.execute("BEGIN IMMEDIATE")
        # Fingerprint gates: the four subjects and the four bystanders.
        for pid_s, fp in spec["fingerprints"].items():
            pid = int(pid_s)
            if not cur.execute("SELECT 1 FROM persons WHERE person_id=?", (pid,)).fetchone():
                raise RuntimeError("person missing: " + str(pid))
            if fingerprint(cur, pid) != fp:
                raise RuntimeError("fingerprint mismatch on profile " + str(pid))
        # Person-row gates (exact pre-state).
        for pid_s, gate in spec["subject_person_gates"].items():
            person_gate(cur, int(pid_s), gate, "subject person")
        for pid_s, gate in spec["bystander_person_gates"].items():
            person_gate(cur, int(pid_s), gate, "bystander person")
        # Relationship row gates: the exact pre-state sets, and the full
        # pre-existing rows captured for the post comparison.
        pre_rows = {}
        for rid in spec["preexisting_relationship_rows"]:
            r = rowdict(cur, "SELECT * FROM relationships WHERE id=?", (rid,))
            if not r:
                raise RuntimeError("pre-existing relationship row missing: " + str(rid))
            pre_rows[rid] = r
        register["preexisting_relationship_rows"] = pre_rows
        for pid_s, want in spec["row_gates"].items():
            got = rel_ids_touching(cur, int(pid_s))
            if got != sorted(want):
                raise RuntimeError("relationship row gate failed on " + pid_s + ": got " + str(got) + " expected " + str(sorted(want)))
        # Name and source-title gates, re-checked inside the transaction
        # (persons.name is UNIQUE in the live schema).
        if cur.execute("SELECT 1 FROM persons WHERE name=?", (nperson["name"],)).fetchone():
            raise RuntimeError("name gate failed inside transaction: persons.name already held for " + repr(nperson["name"]))
        if cur.execute("SELECT 1 FROM sources WHERE title=?", (nsource["title"],)).fetchone():
            raise RuntimeError("source gate failed inside transaction: title already exists: " + repr(nsource["title"]))
        # Mutations.
        cur.execute("INSERT INTO sources (title, url, dataset) VALUES (?,?,?)", (nsource["title"], nsource["url"], nsource["dataset"]))
        src_id = cur.lastrowid
        register["new_source"] = rowdict(cur, "SELECT * FROM sources WHERE source_id=?", (src_id,))
        cur.execute("INSERT INTO persons (name, first_name, middle_name, maiden_name, married_last_name, suffix, birth_info, death_info, notes, dataset_source, source_page, evidence_level) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                    (nperson["name"], nperson["first_name"], nperson["middle_name"], nperson["maiden_name"], nperson["married_last_name"], nperson["suffix"],
                     nperson["birth_info"], nperson["death_info"], nperson["notes"], nperson["dataset_source"], nperson["source_page"], nperson["evidence_level"]))
        new_pid = cur.lastrowid
        register["new_person"] = rowdict(cur, "SELECT * FROM persons WHERE person_id=?", (new_pid,))
        new_fact_ids = {}
        fact_citation_ids = {}
        for nf in spec["new_facts"]:
            cur.execute("INSERT INTO facts (person_id, fact_type, date_string, place_string, value_string, place_id) VALUES (?,?,?,?,?,NULL)",
                        (new_pid, nf["fact_type"], nf["date_string"], nf["place_string"], nf["value_string"]))
            fid = cur.lastrowid
            new_fact_ids[nf["key"]] = fid
            for cit in nf["citations"]:
                cur.execute("INSERT INTO citations (fact_id, source_id, evidence_text) VALUES (?,?,?)", (fid, src_id, cit["evidence_text"]))
                fact_citation_ids[nf["key"]] = cur.lastrowid
            register["new_facts"].append({"key": nf["key"], "fact": rowdict(cur, "SELECT * FROM facts WHERE fact_id=?", (fid,)),
                                          "citations": rowsdict(cur, "SELECT * FROM citations WHERE fact_id=? ORDER BY citation_id", (fid,))})
        nper = spec["new_persona"]
        name_cit_id = fact_citation_ids[nper["citation_from_fact_key"]]
        name_evid = [nf for nf in spec["new_facts"] if nf["key"] == nper["citation_from_fact_key"]][0]["citations"][0]["evidence_text"]
        recorded = {"cluster_citation_ids": [name_cit_id], "evidence_text": name_evid, "name_from": "record"}
        cur.execute("INSERT INTO personas (source_id, citation_id, name_as_recorded, recorded_text, created_by, created_at) VALUES (?,?,?,?,?,?)",
                    (src_id, name_cit_id, nper["name_as_recorded"], json.dumps(recorded, sort_keys=True), nper["created_by"], applied_at))
        persona_id = cur.lastrowid
        register["new_persona"] = rowdict(cur, "SELECT * FROM personas WHERE persona_id=?", (persona_id,))
        cur.execute("INSERT INTO person_persona_links (persona_id, person_id, status, rationale, decided_in, decided_at) VALUES (?,?,?,?,?,?)",
                    (persona_id, new_pid, nper["link_status"], nper["link_rationale"], nper["decided_in"], applied_at))
        link_id = cur.lastrowid
        register["new_persona_link"] = rowdict(cur, "SELECT * FROM person_persona_links WHERE link_id=?", (link_id,))
        new_rel_ids = {}
        for nr in spec["new_relationships"]:
            a = new_pid if nr.get("person_a_new") else nr["person_a_id"]
            b = new_pid if nr.get("person_b_new") else nr["person_b_id"]
            cur.execute("INSERT INTO relationships (person_a_id, person_b_id, relationship_type, evidence_text, certainty) VALUES (?,?,?,?,?)",
                        (a, b, nr["relationship_type"], nr["evidence_text"], nr["certainty"]))
            new_rel_ids[nr["key"]] = cur.lastrowid
            register["new_relationships"].append(rowdict(cur, "SELECT * FROM relationships WHERE id=?", (cur.lastrowid,)))
        # Post gates, still inside the transaction.
        post = counts(cur)
        if post != spec["post"]:
            raise RuntimeError("post counts mismatch: got " + json.dumps(post) + " expected " + json.dumps(spec["post"]))
        srow = rowdict(cur, "SELECT * FROM sources WHERE source_id=?", (src_id,))
        if not srow or srow["title"] != nsource["title"] or srow["url"] != nsource["url"] or srow["dataset"] != nsource["dataset"]:
            raise RuntimeError("new source post gate failed")
        prow = rowdict(cur, "SELECT * FROM persons WHERE person_id=?", (new_pid,))
        for field in PERSON_FIELDS + ("notes",):
            if prow.get(field) != nperson[field]:
                raise RuntimeError("new person post gate failed: " + field + " is " + repr(prow.get(field)) + ", expected " + repr(nperson[field]))
        facts_on = sorted(r[0] for r in cur.execute("SELECT fact_id FROM facts WHERE person_id=?", (new_pid,)).fetchall())
        if facts_on != sorted(new_fact_ids.values()):
            raise RuntimeError("new profile fact set mismatch: " + str(facts_on))
        for nf in spec["new_facts"]:
            fid = new_fact_ids[nf["key"]]
            f = rowdict(cur, "SELECT * FROM facts WHERE fact_id=?", (fid,))
            if not f or f["fact_type"] != nf["fact_type"] or f["date_string"] != nf["date_string"] or f["place_string"] != nf["place_string"] or f["value_string"] != nf["value_string"]:
                raise RuntimeError("new fact post gate failed on key " + nf["key"])
            cits = rowsdict(cur, "SELECT * FROM citations WHERE fact_id=?", (fid,))
            if len(cits) != len(nf["citations"]):
                raise RuntimeError("new fact citation count mismatch on key " + nf["key"])
            for cit in nf["citations"]:
                if not any(c["source_id"] == src_id and c["evidence_text"] == cit["evidence_text"] for c in cits):
                    raise RuntimeError("new fact citation missing on key " + nf["key"])
        per = rowdict(cur, "SELECT * FROM personas WHERE persona_id=?", (persona_id,))
        if not per or per["source_id"] != src_id or per["citation_id"] != name_cit_id or per["name_as_recorded"] != nper["name_as_recorded"] or per["created_by"] != nper["created_by"]:
            raise RuntimeError("new persona post gate failed")
        if json.loads(per["recorded_text"]) != recorded:
            raise RuntimeError("new persona recorded_text post gate failed")
        lrow = rowdict(cur, "SELECT * FROM person_persona_links WHERE link_id=?", (link_id,))
        if not lrow or lrow["persona_id"] != persona_id or lrow["person_id"] != new_pid or lrow["status"] != nper["link_status"] or lrow["rationale"] != nper["link_rationale"] or lrow["decided_in"] != nper["decided_in"]:
            raise RuntimeError("new persona link post gate failed")
        for nr in spec["new_relationships"]:
            r = rowdict(cur, "SELECT * FROM relationships WHERE id=?", (new_rel_ids[nr["key"]],))
            a = new_pid if nr.get("person_a_new") else nr["person_a_id"]
            b = new_pid if nr.get("person_b_new") else nr["person_b_id"]
            if not r or r["person_a_id"] != a or r["person_b_id"] != b or r["relationship_type"] != nr["relationship_type"] or r["evidence_text"] != nr["evidence_text"] or r["certainty"] != nr["certainty"]:
                raise RuntimeError("new relationship post gate failed on key " + nr["key"])
        touching = rel_ids_touching(cur, new_pid)
        if touching != sorted(new_rel_ids.values()):
            raise RuntimeError("new profile relationship set mismatch: " + str(touching))
        for rid, before in pre_rows.items():
            if rowdict(cur, "SELECT * FROM relationships WHERE id=?", (rid,)) != before:
                raise RuntimeError("pre-existing relationship row changed: " + str(rid))
        for pid_s, want in spec["row_gates"].items():
            pid = int(pid_s)
            extra = {"8378": 1, "8380": 2, "8379": 2, "10193": 2, "10203": 0}[pid_s]
            got = rel_ids_touching(cur, pid)
            if len(got) != len(want) + extra or any(w not in got for w in want):
                raise RuntimeError("post relationship set mismatch on " + pid_s + ": got " + str(got))
        for pid_s, gate in spec["subject_person_gates"].items():
            person_gate(cur, int(pid_s), gate, "subject person post")
        for pid_s, gate in spec["bystander_person_gates"].items():
            person_gate(cur, int(pid_s), gate, "bystander person post")
        for pid_s, fp in spec["fingerprints"].items():
            if fingerprint(cur, int(pid_s)) != fp:
                raise RuntimeError("gated fingerprint changed on profile " + pid_s)
        register["post_counts"] = post
        register["new_person_id"] = new_pid
        register["new_source_id"] = src_id
        register["new_fact_ids"] = new_fact_ids
        register["new_relationship_ids"] = new_rel_ids
        cur.execute("COMMIT")
    except Exception as e:
        cur.execute("ROLLBACK")
        print("ABORT: " + str(e) + " (transaction rolled back; DB unchanged apart from the backup file)")
        return 1
    REGISTER_PATH.write_text(json.dumps(register, indent=1, sort_keys=True))
    print("APPLIED. new source_id: " + str(src_id) + ". new person_id: " + str(new_pid) + ". post counts: " + json.dumps(post))
    print("register: " + str(REGISTER_PATH))
    return 0

if __name__ == "__main__":
    sys.exit(main())
