import hashlib, json, os, shutil, sqlite3, sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
SPEC_PATH = HERE / "thompson_8382_disentangle.json"
REGISTER_PATH = HERE / "thompson_8382_disentangle_register.json"
TABLES = ["persons", "facts", "citations", "relationships", "sources", "person_photos", "person_obituaries", "personas", "person_persona_links"]
SUBJECT = 8382
PERSON_FIELDS = ("name", "first_name", "middle_name", "maiden_name", "married_last_name", "suffix", "birth_info", "death_info", "dataset_source", "source_page", "evidence_level")
US = "\x1f"

def db_path():
    env = os.environ.get("THOMPSON8382_DB")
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
    # marker, the detached facts absent, the deleted relationship rows
    # absent, and the new source present.
    subj = rowdict(cur, "SELECT * FROM persons WHERE person_id=?", (SUBJECT,))
    detached_absent = all(not cur.execute("SELECT 1 FROM facts WHERE fact_id=?", (d["fact_id"],)).fetchone() for d in spec["facts_detach"]) and \
        all(not cur.execute("SELECT 1 FROM citations WHERE citation_id=?", (cid,)).fetchone() for d in spec["facts_detach"] for cid in d["citation_ids"])
    rels_absent = all(not cur.execute("SELECT 1 FROM relationships WHERE id=?", (d["id"],)).fetchone() for d in spec["relationships_delete"])
    sources_present = all(cur.execute("SELECT 1 FROM sources WHERE title=?", (s["title"],)).fetchone() for s in spec["new_sources"])
    if pre == spec["post"] and subj and subj["name"] == upd["name"] and marker in (subj["notes"] or "") and detached_absent and rels_absent and sources_present:
        print("ALREADY APPLIED: post-state counts match, profile 8382 carries the disentangled name and the disentangle note, the detached facts and the Conaway relationship rows are absent, and the new source exists. Nothing done.")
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
                "detached_facts": [], "detached_relationships": [], "person_update": {}, "fact_edits": [], "new_sources": [], "new_facts": [],
                "added_citations": [], "notes_appended": {}, "followups": spec["followups"]}
    try:
        cur.execute("BEGIN IMMEDIATE")
        # Fingerprint gates: the subject and all seven bystanders.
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
        # Relationship row gates: the exact pre-state sets on every gated profile.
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
        # Detach gates: record each detached fact, its citations, and any
        # fact_quality_flags rows in full, with the armed reason.
        for d in spec["facts_detach"]:
            f = rowdict(cur, "SELECT * FROM facts WHERE fact_id=?", (d["fact_id"],))
            if not f or f["person_id"] != d["person_id"]:
                raise RuntimeError("detach gate failed on fact " + str(d["fact_id"]))
            cits = rowsdict(cur, "SELECT * FROM citations WHERE fact_id=? ORDER BY citation_id", (d["fact_id"],))
            if sorted(c["citation_id"] for c in cits) != sorted(d["citation_ids"]):
                raise RuntimeError("detach citation set mismatch on fact " + str(d["fact_id"]) + ": carries " + str(sorted(c["citation_id"] for c in cits)) + ", spec says " + str(sorted(d["citation_ids"])))
            flags = rowsdict(cur, "SELECT * FROM fact_quality_flags WHERE fact_id=? ORDER BY flag, note", (d["fact_id"],))
            register["detached_facts"].append({"fact": f, "citations": cits, "quality_flags": flags, "reason": d["reason"]})
        # Relationship-delete gates: each row must exist with exactly the
        # armed endpoints and type; record the full row with the reason.
        for d in spec["relationships_delete"]:
            r = rowdict(cur, "SELECT * FROM relationships WHERE id=?", (d["id"],))
            if not r:
                raise RuntimeError("relationship delete gate failed: row " + str(d["id"]) + " missing")
            if r["person_a_id"] != d["person_a_id"] or r["person_b_id"] != d["person_b_id"] or r["relationship_type"] != d["relationship_type"]:
                raise RuntimeError("relationship delete gate failed on row " + str(d["id"]) + ": carries " + json.dumps(r) + ", spec says a=" + str(d["person_a_id"]) + " b=" + str(d["person_b_id"]) + " type=" + str(d["relationship_type"]))
            register["detached_relationships"].append({"relationship": r, "reason": d["reason"]})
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
        # New-source gates: no source may already carry the armed title.
        for s in spec["new_sources"]:
            if cur.execute("SELECT 1 FROM sources WHERE title=?", (s["title"],)).fetchone():
                raise RuntimeError("source title already present: " + repr(s["title"]))
            if "dataset_from_source_id" in s:
                ref = rowdict(cur, "SELECT * FROM sources WHERE source_id=?", (s["dataset_from_source_id"],))
                if not ref:
                    raise RuntimeError("dataset reference source missing: " + str(s["dataset_from_source_id"]))
        # Census-source resolution gates: the three census facts on 8382 cite
        # whatever source 8381's corresponding census fact cites first
        # (lowest citation_id). The referenced fact must exist on 8381 with
        # the armed type and date and carry at least one citation whose
        # source_id is not NULL.
        resolved_from_fact = {}
        for nf in spec["new_facts"]:
            for cit in nf["citations"]:
                if "source_from_fact" not in cit:
                    continue
                sf = cit["source_from_fact"]
                f = rowdict(cur, "SELECT * FROM facts WHERE fact_id=?", (sf["fact_id"],))
                if not f or f["person_id"] != sf["person_id"] or f["fact_type"] != sf["fact_type"] or f["date_string"] != sf["date_string"]:
                    raise RuntimeError("census source gate failed: fact " + str(sf["fact_id"]) + " is not the armed " + str(sf["fact_type"]) + " fact (" + str(sf["date_string"]) + ") on profile " + str(sf["person_id"]))
                first = cur.execute("SELECT source_id FROM citations WHERE fact_id=? ORDER BY citation_id LIMIT 1", (sf["fact_id"],)).fetchone()
                if not first or first[0] is None:
                    raise RuntimeError("census source gate failed: fact " + str(sf["fact_id"]) + " carries no citation with a source_id")
                resolved_from_fact[sf["fact_id"]] = first[0]
        # Mutations.
        for d in spec["facts_detach"]:
            cur.execute("DELETE FROM fact_quality_flags WHERE fact_id=?", (d["fact_id"],))
            cur.execute("DELETE FROM citations WHERE fact_id=?", (d["fact_id"],))
            cur.execute("DELETE FROM facts WHERE fact_id=?", (d["fact_id"],))
        for d in spec["relationships_delete"]:
            cur.execute("DELETE FROM relationships WHERE id=?", (d["id"],))
        assignments = ", ".join(k + "=?" for k in upd)
        cur.execute("UPDATE persons SET " + assignments + " WHERE person_id=?", tuple(upd.values()) + (SUBJECT,))
        register["person_update"] = {"person_id": SUBJECT, "before": before_subj,
                                    "after": rowdict(cur, "SELECT * FROM persons WHERE person_id=?", (SUBJECT,))}
        source_ids = {}
        for s in spec["new_sources"]:
            dataset = s["dataset"] if "dataset" in s else rowdict(cur, "SELECT dataset FROM sources WHERE source_id=?", (s["dataset_from_source_id"],))["dataset"]
            cur.execute("INSERT INTO sources (title, url, dataset) VALUES (?,?,?)", (s["title"], s["url"], dataset))
            source_ids[s["key"]] = cur.lastrowid
            register["new_sources"].append(rowdict(cur, "SELECT * FROM sources WHERE source_id=?", (source_ids[s["key"]],)))
        def resolve_source(cit):
            if "source_id" in cit:
                return cit["source_id"]
            if "source_key" in cit:
                return source_ids[cit["source_key"]]
            return resolved_from_fact[cit["source_from_fact"]["fact_id"]]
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
        # Disentangle note on 8382, idempotent on the marker.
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
            if cur.execute("SELECT 1 FROM fact_quality_flags WHERE fact_id=?", (d["fact_id"],)).fetchone():
                raise RuntimeError("detached fact's quality flags still present: " + str(d["fact_id"]))
            for cid in d["citation_ids"]:
                if cur.execute("SELECT 1 FROM citations WHERE citation_id=?", (cid,)).fetchone():
                    raise RuntimeError("detached citation still present: " + str(cid))
        for d in spec["relationships_delete"]:
            if cur.execute("SELECT 1 FROM relationships WHERE id=?", (d["id"],)).fetchone():
                raise RuntimeError("deleted relationship row still present: " + str(d["id"]))
        for pid_s, want in spec["row_gates_post"].items():
            got = rel_ids_touching(cur, int(pid_s))
            if got != sorted(want):
                raise RuntimeError("post relationship set mismatch on " + pid_s + ": got " + str(got) + " expected " + str(sorted(want)))
        srow = rowdict(cur, "SELECT * FROM persons WHERE person_id=?", (SUBJECT,))
        for field, want in upd.items():
            if srow.get(field) != want:
                raise RuntimeError("subject person update mismatch: " + field + " is " + repr(srow.get(field)) + ", expected " + repr(want))
        g = spec["subject_person_gate"]
        for field in PERSON_FIELDS:
            if field not in upd and srow.get(field) != g[field]:
                raise RuntimeError("subject person row changed in untouched field " + field)
        if marker not in (srow["notes"] or ""):
            raise RuntimeError("disentangle note missing on " + str(SUBJECT))
        for e in spec["fact_edits"]:
            f = rowdict(cur, "SELECT * FROM facts WHERE fact_id=?", (e["fact_id"],))
            for field, want in e["set"].items():
                if f.get(field) != want:
                    raise RuntimeError("fact edit post gate failed on fact " + str(e["fact_id"]) + ": " + field + " is " + repr(f.get(field)) + ", expected " + repr(want))
            for field, want in e["guard"].items():
                if field not in e["set"] and f.get(field) != want:
                    raise RuntimeError("fact edit post gate failed on fact " + str(e["fact_id"]) + ": untouched field " + field + " changed")
            got = sorted(r[0] for r in cur.execute("SELECT citation_id FROM citations WHERE fact_id=?", (e["fact_id"],)))
            if len(got) != len(e["citation_ids"]) + len(e.get("add_citations", [])):
                raise RuntimeError("fact edit post citation gate failed on fact " + str(e["fact_id"]) + ": got " + str(got))
            for cid in e["citation_ids"]:
                if cid not in got:
                    raise RuntimeError("fact edit post citation gate failed on fact " + str(e["fact_id"]) + ": kept citation " + str(cid) + " missing")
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
            want_dataset = s["dataset"] if "dataset" in s else rowdict(cur, "SELECT dataset FROM sources WHERE source_id=?", (s["dataset_from_source_id"],))["dataset"]
            if not row or row["title"] != s["title"] or row["url"] != s["url"] or row["dataset"] != want_dataset:
                raise RuntimeError("new source post gate failed on key " + s["key"])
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
        register["resolved_census_sources"] = {str(k): v for k, v in resolved_from_fact.items()}
        cur.execute("COMMIT")
    except Exception as e:
        cur.execute("ROLLBACK")
        print("ABORT: " + str(e) + " (transaction rolled back; DB unchanged apart from the backup file)")
        return 1
    REGISTER_PATH.write_text(json.dumps(register, indent=1, sort_keys=True))
    print("APPLIED. new source_ids: " + json.dumps(source_ids) + ". new fact_ids: " + json.dumps(new_fact_ids) + ". resolved census sources: " + json.dumps(resolved_from_fact) + ". post counts: " + json.dumps(post))
    print("register: " + str(REGISTER_PATH))
    return 0

if __name__ == "__main__":
    sys.exit(main())
