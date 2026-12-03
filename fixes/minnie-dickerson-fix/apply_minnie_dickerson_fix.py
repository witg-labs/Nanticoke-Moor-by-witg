import hashlib, json, os, shutil, sqlite3, sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
SPEC_PATH = HERE / "minnie_dickerson_fix.json"
REGISTER_PATH = HERE / "minnie_dickerson_fix_register.json"
TABLES = ["persons", "facts", "citations", "relationships", "sources", "person_photos", "person_obituaries", "personas", "person_persona_links"]
SUBJECT = 9071
PERSON_FIELDS = ("name", "first_name", "middle_name", "maiden_name", "married_last_name", "suffix", "birth_info", "death_info", "dataset_source", "source_page", "evidence_level")
US = "\x1f"

def db_path():
    env = os.environ.get("MINNIE_DICKERSON_FIX_DB")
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

def flag_count(cur):
    return cur.execute("SELECT COUNT(*) FROM fact_quality_flags").fetchone()[0]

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
    return rowsdict(cur, "SELECT * FROM facts WHERE person_id=? AND fact_type=? AND date_string IS ? AND place_string IS ? AND value_string IS ?",
                    (nf["person_id"], nf["fact_type"], nf["date_string"], nf["place_string"], nf["value_string"]))

def citation_matches(cur, fact_id, source_id, evidence_text):
    return cur.execute("SELECT citation_id FROM citations WHERE fact_id=? AND source_id=? AND evidence_text=?",
                       (fact_id, source_id, evidence_text)).fetchone()

def flag_row(cur, fact_id):
    return rowdict(cur, "SELECT * FROM fact_quality_flags WHERE fact_id=?", (fact_id,))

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
    sup_marker = spec["fact_edits"][0]["mark_superseded"][0]["marker"]
    qf = spec["quality_flag_insert"]
    # ALREADY APPLIED check: post counts (equal to baseline for this net-zero
    # package), the corrected subject, the detached fact absent, the flag row
    # present with the armed flag and note, the superseded marker in place,
    # and the new census fact present.
    subj = rowdict(cur, "SELECT * FROM persons WHERE person_id=?", (SUBJECT,))
    f8511 = rowdict(cur, "SELECT * FROM facts WHERE fact_id=8511", ())
    c31756 = rowdict(cur, "SELECT * FROM citations WHERE citation_id=31756", ())
    frow = flag_row(cur, qf["fact_id"])
    detached_absent = not cur.execute("SELECT 1 FROM facts WHERE fact_id=?", (spec["facts_detach"][0]["fact_id"],)).fetchone() and \
        all(not cur.execute("SELECT 1 FROM citations WHERE citation_id=?", (cid,)).fetchone() for cid in spec["facts_detach"][0]["citation_ids"])
    new_fact_present = len(find_new_fact(cur, spec["new_facts"][0])) == 1
    if (pre == spec["post"] and subj and subj["birth_info"] == upd["birth_info"] and marker in (subj["notes"] or "")
            and f8511 and f8511["date_string"] == spec["fact_edits"][0]["set"]["date_string"]
            and c31756 and sup_marker in (c31756["evidence_text"] or "")
            and detached_absent and new_fact_present
            and frow and frow["flag"] == qf["flag"] and frow["note"] == qf["note"]):
        print("ALREADY APPLIED: post-state counts match, profile 9071 carries the corrected birth year and the correction note, fact 25087 is detached, fact 25088 carries the generic_unverified flag, and citation 31756 is marked superseded. Nothing done.")
        return 0
    if pre != spec["baseline"]:
        print("ABORT: baseline mismatch. got " + json.dumps(pre) + " expected " + json.dumps(spec["baseline"]))
        return 1
    # Operation 5's stop rule: a pre-existing flag row on fact 25088 at
    # baseline (in any state other than the fully-applied one checked above)
    # stops the run for a human decision.
    if frow:
        print("ABORT: fact 25088 already carries a fact_quality_flags row " + json.dumps(frow) + " at baseline counts, and the package is not in its applied state. Stopping as specified; nothing done.")
        return 1
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    backup = db.with_name(db.name + ".backup-" + stamp)
    shutil.copyfile(str(db), str(backup))
    print("backup: " + str(backup))
    applied_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    register = {"package": spec["package"], "applied_at": applied_at, "backup": str(backup), "pre_counts": pre,
                "pre_flag_count": flag_count(cur), "detached_facts": [], "person_update": {}, "fact_edits": [],
                "new_facts": [], "added_citations": [], "quality_flag_inserted": None, "notes_appended": {},
                "followups": spec["followups"]}
    try:
        cur.execute("BEGIN IMMEDIATE")
        # Fingerprint gates: the subject (pre-state; it changes by design) and
        # both bystanders (gated again post-write).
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
        # Relationship and persona-link gates on the subject.
        got_rels = rel_ids_touching(cur, SUBJECT)
        if got_rels != sorted(spec["relationship_gate_9071"]):
            raise RuntimeError("relationship row gate failed on 9071: got " + str(got_rels) + " expected " + str(sorted(spec["relationship_gate_9071"])))
        persona_link_gate(cur, spec)
        # Untouched facts: capture full rows for the post comparison.
        untouched_before = {}
        for fid in spec["untouched_fact_ids"]:
            f = rowdict(cur, "SELECT * FROM facts WHERE fact_id=?", (fid,))
            if not f or f["person_id"] != SUBJECT:
                raise RuntimeError("untouched fact gate failed on fact " + str(fid))
            untouched_before[fid] = {"fact": f, "citations": rowsdict(cur, "SELECT * FROM citations WHERE fact_id=? ORDER BY citation_id", (fid,))}
        register["untouched_facts_before"] = untouched_before
        # Detach gate: record the fact, its citations, and any quality flags in full.
        for d in spec["facts_detach"]:
            f = rowdict(cur, "SELECT * FROM facts WHERE fact_id=?", (d["fact_id"],))
            if not f or f["person_id"] != d["person_id"]:
                raise RuntimeError("detach gate failed on fact " + str(d["fact_id"]))
            cits = rowsdict(cur, "SELECT * FROM citations WHERE fact_id=? ORDER BY citation_id", (d["fact_id"],))
            if sorted(c["citation_id"] for c in cits) != sorted(d["citation_ids"]):
                raise RuntimeError("detach citation set mismatch on fact " + str(d["fact_id"]) + ": carries " + str(sorted(c["citation_id"] for c in cits)) + ", spec says " + str(sorted(d["citation_ids"])))
            flags = rowsdict(cur, "SELECT * FROM fact_quality_flags WHERE fact_id=? ORDER BY flag, note", (d["fact_id"],))
            register["detached_facts"].append({"fact": f, "citations": cits, "quality_flags": flags, "reason": d["reason"]})
        # Fact-edit gate: guard fields and existing citation set must match exactly.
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
        # Flag gate, re-checked inside the transaction.
        if flag_row(cur, qf["fact_id"]):
            raise RuntimeError("fact 25088 acquired a fact_quality_flags row before the insert; stopping as specified")
        f25088 = rowdict(cur, "SELECT * FROM facts WHERE fact_id=?", (qf["fact_id"],))
        if not f25088 or f25088["person_id"] != SUBJECT:
            raise RuntimeError("flag target gate failed: fact 25088 is not on profile 9071")
        # Mutations.
        for d in spec["facts_detach"]:
            cur.execute("DELETE FROM fact_quality_flags WHERE fact_id=?", (d["fact_id"],))
            cur.execute("DELETE FROM citations WHERE fact_id=?", (d["fact_id"],))
            cur.execute("DELETE FROM facts WHERE fact_id=?", (d["fact_id"],))
        for e in spec["fact_edits"]:
            if e["set"]:
                assignments = ", ".join(k + "=?" for k in e["set"])
                cur.execute("UPDATE facts SET " + assignments + " WHERE fact_id=?", tuple(e["set"].values()) + (e["fact_id"],))
            for ms in e.get("mark_superseded", []):
                cit = rowdict(cur, "SELECT * FROM citations WHERE citation_id=?", (ms["citation_id"],))
                if not cit or cit["fact_id"] != e["fact_id"]:
                    raise RuntimeError("supersede gate failed: citation " + str(ms["citation_id"]) + " is not on fact " + str(e["fact_id"]))
                text = cit["evidence_text"] or ""
                if ms["marker"] not in text:
                    cur.execute("UPDATE citations SET evidence_text=? WHERE citation_id=?", (text + ms["append"], ms["citation_id"]))
                register.setdefault("superseded_citations", []).append(
                    {"citation_id": ms["citation_id"], "before": cit,
                     "after": rowdict(cur, "SELECT * FROM citations WHERE citation_id=?", (ms["citation_id"],))})
            for cit in e.get("add_citations", []):
                cur.execute("INSERT INTO citations (fact_id, source_id, evidence_text) VALUES (?,?,?)", (e["fact_id"], cit["source_id"], cit["evidence_text"]))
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
                cur.execute("INSERT INTO citations (fact_id, source_id, evidence_text) VALUES (?,?,?)", (fid, cit["source_id"], cit["evidence_text"]))
            register["new_facts"].append({"key": nf["key"], "fact": rowdict(cur, "SELECT * FROM facts WHERE fact_id=?", (fid,)),
                                          "citations": rowsdict(cur, "SELECT * FROM citations WHERE fact_id=? ORDER BY citation_id", (fid,))})
        cur.execute("INSERT INTO fact_quality_flags (fact_id, flag, note, applied_at) VALUES (?,?,?,?)",
                    (qf["fact_id"], qf["flag"], qf["note"], applied_at))
        register["quality_flag_inserted"] = flag_row(cur, qf["fact_id"])
        assignments = ", ".join(k + "=?" for k in upd)
        cur.execute("UPDATE persons SET " + assignments + " WHERE person_id=?", tuple(upd.values()) + (SUBJECT,))
        register["person_update"] = {"person_id": SUBJECT, "before": before_subj,
                                     "after": rowdict(cur, "SELECT * FROM persons WHERE person_id=?", (SUBJECT,))}
        # Correction note on 9071, idempotent on the marker.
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
        post_flags = flag_count(cur)
        if post_flags != register["pre_flag_count"] + 1:
            raise RuntimeError("fact_quality_flags delta mismatch: pre " + str(register["pre_flag_count"]) + " post " + str(post_flags) + ", expected +1")
        register["post_flag_count"] = post_flags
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
        for field in PERSON_FIELDS:
            if field not in upd and srow.get(field) != g[field]:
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
            if len(got) != len(e["citation_ids"]) + len(e.get("add_citations", [])):
                raise RuntimeError("fact edit post citation gate failed on fact " + str(e["fact_id"]) + ": got " + str(got))
            for cid in e["citation_ids"]:
                if cid not in got:
                    raise RuntimeError("fact edit post citation gate failed on fact " + str(e["fact_id"]) + ": kept citation " + str(cid) + " missing")
            for ms in e.get("mark_superseded", []):
                cit = rowdict(cur, "SELECT * FROM citations WHERE citation_id=?", (ms["citation_id"],))
                if ms["marker"] not in (cit["evidence_text"] or ""):
                    raise RuntimeError("superseded marker missing on citation " + str(ms["citation_id"]))
            for cit in e.get("add_citations", []):
                if not citation_matches(cur, e["fact_id"], cit["source_id"], cit["evidence_text"]):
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
                if not citation_matches(cur, fid, cit["source_id"], cit["evidence_text"]):
                    raise RuntimeError("new fact citation missing on key " + nf["key"])
        frow2 = flag_row(cur, qf["fact_id"])
        if not frow2 or frow2["flag"] != qf["flag"] or frow2["note"] != qf["note"]:
            raise RuntimeError("quality flag post gate failed on fact " + str(qf["fact_id"]))
        for fid, snap in untouched_before.items():
            f = rowdict(cur, "SELECT * FROM facts WHERE fact_id=?", (fid,))
            if f != snap["fact"]:
                raise RuntimeError("untouched fact changed: " + str(fid))
            cits = rowsdict(cur, "SELECT * FROM citations WHERE fact_id=? ORDER BY citation_id", (fid,))
            if cits != snap["citations"]:
                raise RuntimeError("untouched fact's citations changed: " + str(fid))
        if rel_ids_touching(cur, SUBJECT) != sorted(spec["relationship_gate_9071"]):
            raise RuntimeError("relationship rows touching 9071 changed")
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
        register["new_fact_ids"] = new_fact_ids
        cur.execute("COMMIT")
    except Exception as e:
        cur.execute("ROLLBACK")
        print("ABORT: " + str(e) + " (transaction rolled back; DB unchanged apart from the backup file)")
        return 1
    REGISTER_PATH.write_text(json.dumps(register, indent=1, sort_keys=True))
    print("APPLIED. new fact_ids: " + json.dumps(new_fact_ids) + ". fact_quality_flags delta: +1 (" + str(register["pre_flag_count"]) + " -> " + str(register["post_flag_count"]) + "). post counts: " + json.dumps(post))
    print("register: " + str(REGISTER_PATH))
    return 0

if __name__ == "__main__":
    sys.exit(main())
