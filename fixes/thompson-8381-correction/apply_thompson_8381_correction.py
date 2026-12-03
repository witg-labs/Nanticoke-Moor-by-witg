import hashlib, json, os, shutil, sqlite3, sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
SPEC_PATH = HERE / "thompson_8381_correction_package.json"
REGISTER_PATH = HERE / "thompson_8381_correction_register.json"
TABLES = ["persons", "facts", "citations", "relationships", "sources", "person_photos", "person_obituaries", "personas", "person_persona_links"]
SUBJECT = 8381
PERSON_FIELDS = ("name", "first_name", "middle_name", "maiden_name", "married_last_name", "suffix", "birth_info", "death_info", "dataset_source", "source_page", "evidence_level")

def db_path():
    env = os.environ.get("THOMPSON8381_DB")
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

def person_gate(cur, pid, gate, label):
    row = rowdict(cur, "SELECT * FROM persons WHERE person_id=?", (pid,))
    if not row:
        raise RuntimeError(label + " missing: profile " + str(pid))
    for field in PERSON_FIELDS + ("notes",):
        if row.get(field) != gate[field]:
            raise RuntimeError(label + " gate failed: " + field + " on " + str(pid) + " is " + repr(row.get(field)) + ", expected " + repr(gate[field]))
    return row

def persona_link_gate(cur, spec):
    want = sorted(spec["persona_links_untouched"][str(SUBJECT)])
    links = rowsdict(cur, "SELECT * FROM person_persona_links WHERE person_id=? ORDER BY link_id", (SUBJECT,))
    got = sorted(l["link_id"] for l in links)
    if got != want:
        raise RuntimeError("persona link gate failed on " + str(SUBJECT) + ": got link ids " + str(got) + " expected " + str(want))
    for l in links:
        if l["persona_id"] != l["link_id"] or l["status"] != "accepted":
            raise RuntimeError("persona link gate failed on link " + str(l["link_id"]) + ": " + json.dumps(l))

def find_new_fact(cur, nf):
    rows = rowsdict(cur, "SELECT * FROM facts WHERE person_id=? AND fact_type=? AND date_string IS ? AND place_string IS ? AND value_string IS ?",
                    (nf["person_id"], nf["fact_type"], nf["date_string"], nf["place_string"], nf["value_string"]))
    return rows

def citation_matches(cur, fact_id, source_id, evidence_text):
    return cur.execute("SELECT citation_id FROM citations WHERE fact_id=? AND source_id=? AND evidence_text=?",
                       (fact_id, source_id, evidence_text)).fetchone()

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
    upd = spec["person_update"]
    marker = spec["notes"][0]["marker"]
    # ALREADY APPLIED check: post counts, the renamed subject carrying the
    # marker, the detached facts absent, and both new sources present.
    subj = rowdict(cur, "SELECT * FROM persons WHERE person_id=?", (SUBJECT,))
    detached_absent = all(not cur.execute("SELECT 1 FROM facts WHERE fact_id=?", (d["fact_id"],)).fetchone() for d in spec["facts_detach"]) and \
        all(not cur.execute("SELECT 1 FROM citations WHERE citation_id=?", (cid,)).fetchone() for d in spec["facts_detach"] for cid in d["citation_ids"])
    sources_present = all(cur.execute("SELECT 1 FROM sources WHERE title=?", (s["title"],)).fetchone() for s in spec["new_sources"])
    if pre == spec["post"] and subj and subj["name"] == upd["name"] and marker in (subj["notes"] or "") and detached_absent and sources_present:
        print("ALREADY APPLIED: post-state counts match, profile 8381 carries the corrected name and the correction note, the detached facts are absent, and both new sources exist. Nothing done.")
        return 0
    if pre != spec["baseline"]:
        print("ABORT: baseline mismatch. got " + json.dumps(pre) + " expected " + json.dumps(spec["baseline"]))
        return 1
    holders = [r[0] for r in cur.execute("SELECT person_id FROM persons WHERE name=?", (upd["name"],)).fetchall()]
    if holders:
        print("ABORT: name collision: a person named " + repr(upd["name"]) + " already exists (profile(s) " + str(holders) + ") but counts are at baseline. Nothing done.")
        return 1
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    backup = db.with_name(db.name + ".backup-" + stamp)
    shutil.copyfile(str(db), str(backup))
    print("backup: " + str(backup))
    applied_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    register = {"package": spec["package"], "applied_at": applied_at, "backup": str(backup), "pre_counts": pre,
                "detached_facts": [], "person_update": {}, "fact_edits": [], "new_sources": [], "new_facts": [],
                "added_citations": [], "notes_appended": {}, "followups": spec["followups"]}
    try:
        cur.execute("BEGIN IMMEDIATE")
        # Fingerprint gates: the subject and both bystanders.
        for pid_s, fp in spec["fingerprints"].items():
            pid = int(pid_s)
            if not cur.execute("SELECT 1 FROM persons WHERE person_id=?", (pid,)).fetchone():
                raise RuntimeError("person missing: " + str(pid))
            if fingerprint(cur, pid) != fp:
                raise RuntimeError("fingerprint mismatch on profile " + str(pid))
        # Person-row gates (exact pre-state).
        before_subj = person_gate(cur, SUBJECT, spec["subject_person_gate"], "subject person")
        for pid_s, gate in spec["bystander_person_gates"].items():
            person_gate(cur, int(pid_s), gate, "bystander person")
        # Relationship row gate: all 19 rows on the subject stay, exactly as armed.
        for pid_s, want in spec["row_gates"].items():
            got = rel_ids_touching(cur, int(pid_s))
            if got != sorted(want):
                raise RuntimeError("relationship row gate failed on " + pid_s + ": got " + str(got) + " expected " + str(sorted(want)))
        persona_link_gate(cur, spec)
        # Exact-name collision gate, re-checked inside the transaction:
        # persons.name is UNIQUE in the live schema.
        holders = [r[0] for r in cur.execute("SELECT person_id FROM persons WHERE name=?", (upd["name"],)).fetchall()]
        if holders:
            raise RuntimeError("name collision: persons.name UNIQUE already held by profile(s) " + str(holders) + " for name " + repr(upd["name"]) + ". No writes made.")
        # Detach gates: record each detached fact and its citations in full.
        for d in spec["facts_detach"]:
            f = rowdict(cur, "SELECT * FROM facts WHERE fact_id=?", (d["fact_id"],))
            if not f or f["person_id"] != d["person_id"]:
                raise RuntimeError("detach gate failed on fact " + str(d["fact_id"]))
            cits = rowsdict(cur, "SELECT * FROM citations WHERE fact_id=? ORDER BY citation_id", (d["fact_id"],))
            if sorted(c["citation_id"] for c in cits) != sorted(d["citation_ids"]):
                raise RuntimeError("detach citation set mismatch on fact " + str(d["fact_id"]) + ": carries " + str(sorted(c["citation_id"] for c in cits)) + ", spec says " + str(sorted(d["citation_ids"])))
            register["detached_facts"].append({"fact": f, "citations": cits})
        # Fact-edit gates: guard fields and existing citation sets must match exactly.
        for e in spec["fact_edits"]:
            f = rowdict(cur, "SELECT * FROM facts WHERE fact_id=?", (e["fact_id"],))
            if not f or f["person_id"] != e["person_id"]:
                raise RuntimeError("fact edit gate failed on fact " + str(e["fact_id"]))
            for field, want in e["guard"].items():
                if f.get(field) != want:
                    raise RuntimeError("fact edit guard failed on fact " + str(e["fact_id"]) + ": " + field + " is " + repr(f.get(field)) + ", expected " + repr(want))
            cits = rowsdict(cur, "SELECT * FROM citations WHERE fact_id=? ORDER BY citation_id", (e["fact_id"],))
            if sorted(c["citation_id"] for c in cits) != sorted(e["citation_ids"]):
                raise RuntimeError("fact edit citation set mismatch on fact " + str(e["fact_id"]) + ": carries " + str(sorted(c["citation_id"] for c in cits)) + ", spec says " + str(sorted(e["citation_ids"])))
            register["fact_edits"].append({"fact_id": e["fact_id"], "before": f, "existing_citations": cits})
        # New-source gates: no source may already carry either armed title,
        # and the dataset reference source must exist (its dataset value is
        # mirrored onto both new sources, the house pattern for
        # record-specific FamilySearch sources such as 2715/2716/2731).
        ref_datasets = {}
        for s in spec["new_sources"]:
            if cur.execute("SELECT 1 FROM sources WHERE title=?", (s["title"],)).fetchone():
                raise RuntimeError("source title already present: " + repr(s["title"]))
            ref = rowdict(cur, "SELECT * FROM sources WHERE source_id=?", (s["dataset_from_source_id"],))
            if not ref:
                raise RuntimeError("dataset reference source missing: " + str(s["dataset_from_source_id"]))
            ref_datasets[s["key"]] = ref["dataset"]
        # Mutations.
        for d in spec["facts_detach"]:
            cur.execute("DELETE FROM citations WHERE fact_id=?", (d["fact_id"],))
            cur.execute("DELETE FROM facts WHERE fact_id=?", (d["fact_id"],))
        cur.execute("UPDATE persons SET name=?, first_name=?, middle_name=?, death_info=? WHERE person_id=?",
                    (upd["name"], upd["first_name"], upd["middle_name"], upd["death_info"], SUBJECT))
        register["person_update"] = {"person_id": SUBJECT, "before": before_subj,
                                    "after": rowdict(cur, "SELECT * FROM persons WHERE person_id=?", (SUBJECT,))}
        source_ids = {}
        for s in spec["new_sources"]:
            cur.execute("INSERT INTO sources (title, url, dataset) VALUES (?,?,?)", (s["title"], s["url"], ref_datasets[s["key"]]))
            source_ids[s["key"]] = cur.lastrowid
            register["new_sources"].append(rowdict(cur, "SELECT * FROM sources WHERE source_id=?", (source_ids[s["key"]],)))
        def resolve_source(cit):
            if "source_id" in cit:
                return cit["source_id"]
            return source_ids[cit["source_key"]]
        for e in spec["fact_edits"]:
            if e["set"]:
                assignments = ", ".join(k + "=?" for k in e["set"])
                cur.execute("UPDATE facts SET " + assignments + " WHERE fact_id=?", tuple(e["set"].values()) + (e["fact_id"],))
            for cit in e.get("add_citations", []):
                sid = resolve_source(cit)
                cur.execute("INSERT INTO citations (fact_id, source_id, evidence_text) VALUES (?,?,?)", (e["fact_id"], sid, cit["evidence_text"]))
                register["added_citations"].append(rowdict(cur, "SELECT * FROM citations WHERE citation_id=?", (cur.lastrowid,)))
            for entry in register["fact_edits"]:
                if entry["fact_id"] == e["fact_id"]:
                    entry["after"] = rowdict(cur, "SELECT * FROM facts WHERE fact_id=?", (e["fact_id"],))
        new_fact_ids = {}
        for nf in spec["new_facts"]:
            cur.execute("INSERT INTO facts (person_id, fact_type, date_string, place_string, value_string) VALUES (?,?,?,?,?)",
                        (nf["person_id"], nf["fact_type"], nf["date_string"], nf["place_string"], nf["value_string"]))
            fid = cur.lastrowid
            new_fact_ids[nf["key"]] = fid
            for cit in nf["citations"]:
                sid = resolve_source(cit)
                cur.execute("INSERT INTO citations (fact_id, source_id, evidence_text) VALUES (?,?,?)", (fid, sid, cit["evidence_text"]))
            register["new_facts"].append({"key": nf["key"], "fact": rowdict(cur, "SELECT * FROM facts WHERE fact_id=?", (fid,)),
                                          "citations": rowsdict(cur, "SELECT * FROM citations WHERE fact_id=? ORDER BY citation_id", (fid,))})
        # Correction note on 8381, idempotent on the marker.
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
        srow = rowdict(cur, "SELECT * FROM persons WHERE person_id=?", (SUBJECT,))
        for field, want in upd.items():
            if srow.get(field) != want:
                raise RuntimeError("subject person update mismatch: " + field + " is " + repr(srow.get(field)) + ", expected " + repr(want))
        g = spec["subject_person_gate"]
        for field in ("maiden_name", "married_last_name", "suffix", "birth_info", "dataset_source", "source_page", "evidence_level"):
            if srow.get(field) != g[field]:
                raise RuntimeError("subject person row changed in untouched field " + field)
        if marker not in (srow["notes"] or ""):
            raise RuntimeError("correction note missing on " + str(SUBJECT))
        for e in spec["fact_edits"]:
            f = rowdict(cur, "SELECT * FROM facts WHERE fact_id=?", (e["fact_id"],))
            for field, want in e["set"].items():
                if f.get(field) != want:
                    raise RuntimeError("fact edit post gate failed on fact " + str(e["fact_id"]) + ": " + field + " is " + repr(f.get(field)) + ", expected " + repr(want))
            for field, want in e["guard"].items():
                if field not in e["set"] and f.get(field) != want:
                    raise RuntimeError("fact edit post gate failed on fact " + str(e["fact_id"]) + ": untouched field " + field + " changed")
            got = sorted(r[0] for r in cur.execute("SELECT citation_id FROM citations WHERE fact_id=?", (e["fact_id"],)))
            if sorted(e["citation_ids"]) != [c for c in got if c in e["citation_ids"]] or len(got) != len(e["citation_ids"]) + len(e.get("add_citations", [])):
                raise RuntimeError("fact edit post citation gate failed on fact " + str(e["fact_id"]) + ": got " + str(got))
            for cit in e.get("add_citations", []):
                if not citation_matches(cur, e["fact_id"], resolve_source(cit), cit["evidence_text"]):
                    raise RuntimeError("added citation missing on fact " + str(e["fact_id"]))
        for nf in spec["new_facts"]:
            rows = find_new_fact(cur, nf)
            if len(rows) != 1:
                raise RuntimeError("new fact post gate failed on key " + nf["key"] + ": found " + str(len(rows)) + " matching rows")
            fid = rows[0]["fact_id"]
            if fid != new_fact_ids[nf["key"]]:
                raise RuntimeError("new fact id mismatch on key " + nf["key"])
            cits = rowsdict(cur, "SELECT * FROM citations WHERE fact_id=?", (fid,))
            if len(cits) != len(nf["citations"]):
                raise RuntimeError("new fact citation count mismatch on key " + nf["key"])
            for cit in nf["citations"]:
                if not citation_matches(cur, fid, resolve_source(cit), cit["evidence_text"]):
                    raise RuntimeError("new fact citation missing on key " + nf["key"])
        for s in spec["new_sources"]:
            row = rowdict(cur, "SELECT * FROM sources WHERE source_id=?", (source_ids[s["key"]],))
            if not row or row["title"] != s["title"] or row["url"] != s["url"] or row["dataset"] != ref_datasets[s["key"]]:
                raise RuntimeError("new source post gate failed on key " + s["key"])
        got = rel_ids_touching(cur, SUBJECT)
        if got != sorted(spec["row_gates"][str(SUBJECT)]):
            raise RuntimeError("relationship set changed on " + str(SUBJECT) + ": got " + str(got))
        persona_link_gate(cur, spec)
        for pid_s, gate in spec["bystander_person_gates"].items():
            person_gate(cur, int(pid_s), gate, "bystander person post")
        for pid_s, fp in spec["fingerprints"].items():
            pid = int(pid_s)
            if pid == SUBJECT:
                continue
            if fingerprint(cur, pid) != fp:
                raise RuntimeError("bystander fingerprint changed on profile " + str(pid))
        register["post_counts"] = post
        register["new_source_ids"] = source_ids
        register["new_fact_ids"] = new_fact_ids
        cur.execute("COMMIT")
    except Exception as e:
        cur.execute("ROLLBACK")
        print("ABORT: " + str(e) + " (transaction rolled back; DB unchanged apart from the backup file)")
        return 1
    REGISTER_PATH.write_text(json.dumps(register, indent=1, sort_keys=True))
    print("APPLIED. new source_ids: " + json.dumps(source_ids) + ". new fact_ids: " + json.dumps(new_fact_ids) + ". post counts: " + json.dumps(post))
    print("register: " + str(REGISTER_PATH))
    return 0

if __name__ == "__main__":
    sys.exit(main())
