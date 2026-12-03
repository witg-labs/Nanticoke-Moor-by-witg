import hashlib, json, os, shutil, sqlite3, sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
SPEC_PATH = HERE / "davis_10618_disentangle_package.json"
REGISTER_PATH = HERE / "davis_10618_disentangle_register.json"
TABLES = ["persons", "facts", "citations", "relationships", "sources", "person_photos", "person_obituaries", "personas", "person_persona_links"]
SUBJECT = 10618

def db_path():
    env = os.environ.get("DAVIS10618_DB")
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

def rel_ids_touching(cur, pid):
    return sorted(r[0] for r in cur.execute("SELECT id FROM relationships WHERE person_a_id=? OR person_b_id=?", (pid, pid)).fetchall())

def photo_gate(cur, spec):
    for p in spec["photos_untouched"]:
        row = rowdict(cur, "SELECT * FROM person_photos WHERE id=?", (p["row_id"],))
        if not row or row["person_id"] != p["person_id"] or row["photo_id"] != p["photo_id"] or row["is_primary"] != p["is_primary"]:
            raise RuntimeError("photo gate failed on person_photos row " + str(p["row_id"]) + ": " + json.dumps(row))

def persona_link_gate(cur, spec):
    want = sorted(spec["persona_links_untouched"][str(SUBJECT)])
    links = rowsdict(cur, "SELECT * FROM person_persona_links WHERE person_id=? ORDER BY link_id", (SUBJECT,))
    got = sorted(l["link_id"] for l in links)
    if got != want:
        raise RuntimeError("persona link gate failed on " + str(SUBJECT) + ": got link ids " + str(got) + " expected " + str(want))
    for l in links:
        if l["persona_id"] != l["link_id"] or l["status"] != "accepted":
            raise RuntimeError("persona link gate failed on link " + str(l["link_id"]) + ": " + json.dumps(l))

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
    newp = spec["new_person"]
    target = rowdict(cur, "SELECT * FROM persons WHERE name=?", (newp["name"],))
    facts_on_target = False
    if target:
        facts_on_target = all(cur.execute("SELECT 1 FROM facts WHERE fact_id=? AND person_id=?", (mv["fact_id"], target["person_id"])).fetchone() for mv in spec["facts_move"])
    detached_absent = all(not cur.execute("SELECT 1 FROM facts WHERE fact_id=?", (d["fact_id"],)).fetchone() for d in spec["facts_detach"]) and all(not cur.execute("SELECT 1 FROM citations WHERE citation_id=?", (cid,)).fetchone() for d in spec["facts_detach"] for cid in d["citation_ids"])
    if pre == spec["post"] and target and facts_on_target and detached_absent:
        print("ALREADY APPLIED: post-state counts match, the William A Davis profile exists and carries the split-out facts, and the detached triple is absent. Nothing done.")
        return 0
    if pre != spec["baseline"]:
        print("ABORT: baseline mismatch. got " + json.dumps(pre) + " expected " + json.dumps(spec["baseline"]))
        return 1
    if target:
        print("ABORT: name collision: a person named " + repr(newp["name"]) + " already exists (profile " + str(target["person_id"]) + ") but counts are at baseline. Inconsistent state; nothing done.")
        return 1
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    backup = db.with_name(db.name + ".backup-" + stamp)
    shutil.copyfile(str(db), str(backup))
    print("backup: " + str(backup))
    applied_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    register = {"package": spec["package"], "applied_at": applied_at, "backup": str(backup), "pre_counts": pre,
                "detached_facts": [], "facts_moved": [], "notes_appended": {}, "spotted_followups": spec["spotted_followups"]}
    try:
        cur.execute("BEGIN IMMEDIATE")
        # Fingerprint gates: the subject and the three bystanders.
        for pid_s, fp in spec["fingerprints"].items():
            pid = int(pid_s)
            if not cur.execute("SELECT 1 FROM persons WHERE person_id=?", (pid,)).fetchone():
                raise RuntimeError("person missing: " + str(pid))
            if fingerprint(cur, pid) != fp:
                raise RuntimeError("fingerprint mismatch on profile " + str(pid))
        # Subject person-row gate (exact pre-state, including the 'Gusie' artifact, which this package does not change).
        g = spec["subject_person_gate"]
        trow = rowdict(cur, "SELECT * FROM persons WHERE person_id=?", (SUBJECT,))
        if not trow:
            raise RuntimeError("subject missing: profile " + str(SUBJECT))
        for field in ("name", "first_name", "middle_name", "maiden_name", "married_last_name", "suffix", "birth_info", "death_info", "dataset_source", "source_page", "evidence_level"):
            if trow.get(field) != g[field]:
                raise RuntimeError("subject person gate failed: " + field + " on " + str(SUBJECT) + " is " + repr(trow.get(field)) + ", expected " + repr(g[field]))
        # Relationship row gate: all seven rows stay, exactly as armed.
        for pid_s, want in spec["row_gates"].items():
            got = rel_ids_touching(cur, int(pid_s))
            if got != sorted(want):
                raise RuntimeError("relationship row gate failed on " + pid_s + ": got " + str(got) + " expected " + str(sorted(want)))
        photo_gate(cur, spec)
        persona_link_gate(cur, spec)
        # Exact-name collision gate, re-checked inside the transaction:
        # persons.name is UNIQUE in the live schema.
        holders = [r[0] for r in cur.execute("SELECT person_id FROM persons WHERE name=?", (newp["name"],)).fetchall()]
        if holders:
            raise RuntimeError("name collision: persons.name UNIQUE already held by profile(s) " + str(holders) + " for name " + repr(newp["name"]) + ". No writes made.")
        # Detach gates: record each duplicate-triple fact and its citations in full.
        for d in spec["facts_detach"]:
            f = rowdict(cur, "SELECT * FROM facts WHERE fact_id=?", (d["fact_id"],))
            if not f or f["person_id"] != d["person_id"]:
                raise RuntimeError("detach gate failed on fact " + str(d["fact_id"]))
            cits = rowsdict(cur, "SELECT * FROM citations WHERE fact_id=? ORDER BY citation_id", (d["fact_id"],))
            if sorted(c["citation_id"] for c in cits) != sorted(d["citation_ids"]):
                raise RuntimeError("detach citation set mismatch on fact " + str(d["fact_id"]) + ": carries " + str(sorted(c["citation_id"] for c in cits)) + ", spec says " + str(sorted(d["citation_ids"])))
            register["detached_facts"].append({"fact": f, "citations": cits})
        # Move gates: record each split-out fact and its citations in full.
        for mv in spec["facts_move"]:
            f = rowdict(cur, "SELECT * FROM facts WHERE fact_id=?", (mv["fact_id"],))
            if not f or f["person_id"] != mv["from"]:
                raise RuntimeError("fact_move gate failed on fact " + str(mv["fact_id"]))
            cits = rowsdict(cur, "SELECT * FROM citations WHERE fact_id=? ORDER BY citation_id", (mv["fact_id"],))
            if sorted(c["citation_id"] for c in cits) != sorted(mv["citation_ids"]):
                raise RuntimeError("move citation set mismatch on fact " + str(mv["fact_id"]) + ": carries " + str(sorted(c["citation_id"] for c in cits)) + ", spec says " + str(sorted(mv["citation_ids"])))
            register["facts_moved"].append({"fact": f, "citations": cits, "from": mv["from"]})
        # Persona source gate: citation 8585 (the new persona's citation) sits
        # on the moved Name fact 8591 with source 622. Its evidence_text is
        # read verbatim here (it is NULL in the audited live state) and carried
        # into the persona's recorded_text; nothing is hand-typed.
        np = spec["new_persona"]
        cit = rowdict(cur, "SELECT * FROM citations WHERE citation_id=?", (np["citation_id"],))
        if not cit:
            raise RuntimeError("persona source gate failed: citation " + str(np["citation_id"]) + " missing")
        if cit["fact_id"] != spec["facts_move"][0]["fact_id"]:
            raise RuntimeError("persona source gate failed: citation " + str(np["citation_id"]) + " sits on fact " + str(cit["fact_id"]) + ", expected " + str(spec["facts_move"][0]["fact_id"]))
        if cit["source_id"] != np["source_id"]:
            raise RuntimeError("persona source gate failed: citation " + str(np["citation_id"]) + " source_id is " + str(cit["source_id"]) + ", expected " + str(np["source_id"]))
        cluster_citation_ids = sorted(cid for mv in spec["facts_move"] for cid in mv["citation_ids"])
        recorded = {"cluster_citation_ids": cluster_citation_ids, "evidence_text": cit.get("evidence_text"), "name_from": "record"}
        # Mutations.
        for d in spec["facts_detach"]:
            cur.execute("DELETE FROM citations WHERE fact_id=?", (d["fact_id"],))
            cur.execute("DELETE FROM facts WHERE fact_id=?", (d["fact_id"],))
        cur.execute("INSERT INTO persons (name, first_name, middle_name, maiden_name, married_last_name, suffix, birth_info, death_info, notes, dataset_source, source_page, evidence_level) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                    (newp["name"], newp["first_name"], newp["middle_name"], newp["maiden_name"], newp["married_last_name"], newp["suffix"], newp["birth_info"], newp["death_info"], newp["notes"], newp["dataset_source"], newp["source_page"], newp["evidence_level"]))
        new_id = cur.lastrowid
        register["new_person_id"] = new_id
        register["new_person"] = rowdict(cur, "SELECT * FROM persons WHERE person_id=?", (new_id,))
        for mv in spec["facts_move"]:
            cur.execute("UPDATE facts SET person_id=? WHERE fact_id=?", (new_id, mv["fact_id"]))
        for entry in register["facts_moved"]:
            entry["to"] = new_id
        cur.execute("INSERT INTO personas (source_id, citation_id, name_as_recorded, recorded_text, created_by, created_at) VALUES (?,?,?,?,?,?)",
                    (np["source_id"], np["citation_id"], np["name_as_recorded"], json.dumps(recorded, sort_keys=True), np["created_by"], applied_at))
        persona_id = cur.lastrowid
        register["new_persona"] = rowdict(cur, "SELECT * FROM personas WHERE persona_id=?", (persona_id,))
        cur.execute("INSERT INTO person_persona_links (persona_id, person_id, status, rationale, decided_in, decided_at) VALUES (?,?,?,?,?,?)",
                    (persona_id, new_id, np["link_status"], np["link_rationale"], np["decided_in"], applied_at))
        link_id = cur.lastrowid
        register["new_persona_link"] = rowdict(cur, "SELECT * FROM person_persona_links WHERE link_id=?", (link_id,))
        # Disentangle note on 10618, idempotent on the marker.
        for n in spec["notes"]:
            pid = n["person_id"]
            before = cur.execute("SELECT notes FROM persons WHERE person_id=?", (pid,)).fetchone()[0] or ""
            after = before
            if n["marker"] not in before:
                after = (before + n["note"]) if before.strip() else n["note"].lstrip()
                cur.execute("UPDATE persons SET notes=? WHERE person_id=?", (after, pid))
            register["notes_appended"][str(pid)] = {"before": before, "after": after}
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
        want = spec["after"][str(SUBJECT)]
        got_facts = sorted(r[0] for r in cur.execute("SELECT fact_id FROM facts WHERE person_id=?", (SUBJECT,)))
        if got_facts != sorted(want["facts"]):
            raise RuntimeError("fact set mismatch on " + str(SUBJECT) + ": got " + str(got_facts) + " expected " + str(sorted(want["facts"])))
        got_rels = rel_ids_touching(cur, SUBJECT)
        if got_rels != sorted(want["relationship_rows"]):
            raise RuntimeError("relationship set changed on " + str(SUBJECT) + ": got " + str(got_rels) + " expected " + str(sorted(want["relationship_rows"])))
        new_facts = sorted(r[0] for r in cur.execute("SELECT fact_id FROM facts WHERE person_id=?", (new_id,)))
        if new_facts != sorted(mv["fact_id"] for mv in spec["facts_move"]):
            raise RuntimeError("new profile fact set mismatch: got " + str(new_facts))
        if rel_ids_touching(cur, new_id):
            raise RuntimeError("new profile unexpectedly carries relationship rows")
        for fid_s, want_cits in spec["after"]["fact_citations"].items():
            got = sorted(r[0] for r in cur.execute("SELECT citation_id FROM citations WHERE fact_id=?", (int(fid_s),)))
            if got != sorted(want_cits):
                raise RuntimeError("citation set mismatch on fact " + fid_s + ": got " + str(got) + " expected " + str(sorted(want_cits)))
        photo_gate(cur, spec)
        persona_link_gate(cur, spec)
        prow = rowdict(cur, "SELECT * FROM persons WHERE person_id=?", (new_id,))
        for field in ("name", "first_name", "middle_name", "maiden_name", "married_last_name", "suffix", "birth_info", "death_info", "dataset_source", "source_page", "evidence_level"):
            if prow.get(field) != newp[field]:
                raise RuntimeError("new person field mismatch: " + field + " is " + repr(prow.get(field)) + ", expected " + repr(newp[field]))
        if prow.get("notes") != newp["notes"]:
            raise RuntimeError("new person notes mismatch")
        perow = rowdict(cur, "SELECT * FROM personas WHERE persona_id=?", (persona_id,))
        if not perow or perow["source_id"] != np["source_id"] or perow["citation_id"] != np["citation_id"] or perow["name_as_recorded"] != np["name_as_recorded"]:
            raise RuntimeError("new persona gate failed")
        if json.loads(perow["recorded_text"]) != recorded:
            raise RuntimeError("new persona recorded_text gate failed")
        lrow = rowdict(cur, "SELECT * FROM person_persona_links WHERE link_id=?", (link_id,))
        if not lrow or lrow["persona_id"] != persona_id or lrow["person_id"] != new_id or lrow["status"] != np["link_status"]:
            raise RuntimeError("new persona link gate failed")
        if cur.execute("SELECT COUNT(*) FROM person_persona_links WHERE persona_id=?", (persona_id,)).fetchone()[0] != 1:
            raise RuntimeError("new persona must carry exactly one link")
        srow = rowdict(cur, "SELECT * FROM persons WHERE person_id=?", (SUBJECT,))
        for field in ("name", "first_name", "middle_name", "maiden_name", "married_last_name", "suffix", "birth_info", "death_info", "dataset_source", "source_page", "evidence_level"):
            if srow.get(field) != g[field]:
                raise RuntimeError("subject person row changed in field " + field)
        for n in spec["notes"]:
            notes_now = cur.execute("SELECT notes FROM persons WHERE person_id=?", (n["person_id"],)).fetchone()[0] or ""
            if n["marker"] not in notes_now:
                raise RuntimeError("disentangle note missing on " + str(n["person_id"]))
        for pid_s, fp in spec["fingerprints"].items():
            pid = int(pid_s)
            if pid == SUBJECT:
                continue
            if fingerprint(cur, pid) != fp:
                raise RuntimeError("bystander fingerprint changed on profile " + str(pid))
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
