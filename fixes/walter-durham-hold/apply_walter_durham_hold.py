import hashlib, json, os, shutil, sqlite3, sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
SPEC_PATH = HERE / "walter_durham_hold_package.json"
REGISTER_PATH = HERE / "walter_durham_hold_register.json"
TABLES = ["persons", "facts", "citations", "relationships", "sources", "person_photos", "person_obituaries", "personas", "person_persona_links"]
SUBJECTS = (963, 2588, 2590, 5032, 5101)
DETACH_SUBJECTS = (963, 2588, 5032)
PERSON_FIELDS = ("name", "first_name", "middle_name", "maiden_name", "married_last_name", "suffix", "birth_info", "death_info", "dataset_source", "source_page", "evidence_level")

def db_path():
    env = os.environ.get("DURHAMHOLD_DB")
    if env:
        return Path(env)
    return HERE.parents[1] / "preservation_output" / "genealogy_preservation.db"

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

def fact_ids(cur, pid):
    return sorted(r[0] for r in cur.execute("SELECT fact_id FROM facts WHERE person_id=?", (pid,)).fetchall())

def notes_of(cur, pid):
    row = cur.execute("SELECT notes FROM persons WHERE person_id=?", (pid,)).fetchone()
    return (row[0] or "") if row else None

def gate_person_row(cur, spec, pid):
    g = spec["person_gates"][str(pid)]
    trow = rowdict(cur, "SELECT * FROM persons WHERE person_id=?", (pid,))
    if not trow:
        raise RuntimeError("person missing: profile " + str(pid))
    for field in PERSON_FIELDS:
        if trow.get(field) != g[field]:
            raise RuntimeError("person gate failed: " + field + " on " + str(pid) + " is " + repr(trow.get(field)) + ", expected " + repr(g[field]))
    return trow

def gate_subject_shapes(cur, spec, pid):
    g = spec["subject_shapes"][str(pid)]
    if rel_ids_touching(cur, pid) != []:
        raise RuntimeError("subject " + str(pid) + " must keep zero relationship rows; found " + str(rel_ids_touching(cur, pid)))
    for p in g["photos"]:
        row = rowdict(cur, "SELECT * FROM person_photos WHERE id=?", (p["row_id"],))
        if not row or row["person_id"] != pid or row["photo_id"] != p["photo_id"] or row["is_primary"] != p["is_primary"]:
            raise RuntimeError("subject " + str(pid) + " photo gate failed on person_photos row " + str(p["row_id"]) + ": " + json.dumps(row))
    got_photo_rows = sorted(r[0] for r in cur.execute("SELECT id FROM person_photos WHERE person_id=?", (pid,)).fetchall())
    if got_photo_rows != sorted(p["row_id"] for p in g["photos"]):
        raise RuntimeError("subject " + str(pid) + " photo row set gate failed: got " + str(got_photo_rows))
    links = rowsdict(cur, "SELECT * FROM person_persona_links WHERE person_id=? ORDER BY link_id", (pid,))
    got_links = sorted(l["link_id"] for l in links)
    if got_links != sorted(g["persona_links"]):
        raise RuntimeError("subject " + str(pid) + " persona link gate failed: got link ids " + str(got_links) + " expected " + str(sorted(g["persona_links"])))
    for l in links:
        if l["persona_id"] != l["link_id"] or l["status"] != "accepted":
            raise RuntimeError("subject " + str(pid) + " persona link gate failed on link " + str(l["link_id"]) + ": " + json.dumps(l))

def gate_bystander(cur, spec):
    for pid_s, g in spec["bystander_person_gate"].items():
        pid = int(pid_s)
        trow = rowdict(cur, "SELECT * FROM persons WHERE person_id=?", (pid,))
        if not trow:
            raise RuntimeError("bystander person missing: " + str(pid))
        for field, want in g.items():
            if trow.get(field) != want:
                raise RuntimeError("bystander gate failed: " + field + " on " + str(pid) + " is " + repr(trow.get(field)) + ", expected " + repr(want))

def gate_detach_arms(cur, spec):
    for d in spec["detaches"]:
        frow = rowdict(cur, "SELECT * FROM facts WHERE fact_id=?", (d["fact_id"],))
        if not frow:
            raise RuntimeError("detach fact missing: " + str(d["fact_id"]))
        if frow["person_id"] != d["person_id"]:
            raise RuntimeError("detach fact " + str(d["fact_id"]) + " sits on person " + str(frow["person_id"]) + ", expected " + str(d["person_id"]))
        for field, want in d["fact"].items():
            if frow.get(field) != want:
                raise RuntimeError("detach fact gate failed: " + field + " on fact " + str(d["fact_id"]) + " is " + repr(frow.get(field)) + ", expected " + repr(want))
        crows = rowsdict(cur, "SELECT * FROM citations WHERE fact_id=? ORDER BY citation_id", (d["fact_id"],))
        got = [{"citation_id": c["citation_id"], "source_id": c["source_id"], "evidence_text": c["evidence_text"]} for c in crows]
        want = sorted(d["citations"], key=lambda c: c["citation_id"])
        if got != want:
            raise RuntimeError("detach citation gate failed on fact " + str(d["fact_id"]) + ": got " + json.dumps(got) + " expected " + json.dumps(want))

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
    markers = {n["person_id"]: n["marker"] for n in spec["notes"]}
    present = {}
    for pid in SUBJECTS:
        n = notes_of(cur, pid)
        present[pid] = (n is not None and markers[pid] in n)
    detach_ids = [d["fact_id"] for d in spec["detaches"]]
    detaches_present = {fid: bool(cur.execute("SELECT 1 FROM facts WHERE fact_id=?", (fid,)).fetchone()) for fid in detach_ids}
    if pre == spec["post"]:
        if all(present.values()) and not any(detaches_present.values()):
            print("ALREADY APPLIED: post-state counts match, the unresolved-cluster hold note is present on all five profiles, and the three 1840 facts are detached. Nothing done.")
            return 0
        print("ABORT: counts match the post-state but the package state is inconsistent (markers present: " + str([p for p in SUBJECTS if present[p]]) + "; detach facts still present: " + str([f for f in detach_ids if detaches_present[f]]) + "). Nothing done.")
        return 1
    if pre != spec["baseline"]:
        print("ABORT: baseline mismatch. got " + json.dumps(pre) + " expected " + json.dumps(spec["baseline"]))
        return 1
    if any(present.values()) or not all(detaches_present.values()):
        print("ABORT: inconsistent state at baseline counts: hold marker already present on " + str([p for p in SUBJECTS if present[p]]) + ", detach facts missing: " + str([f for f in detach_ids if not detaches_present[f]]) + ". Nothing done.")
        return 1
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    backup = db.with_name(db.name + ".backup-" + stamp)
    shutil.copyfile(str(db), str(backup))
    print("backup: " + str(backup))
    applied_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    register = {"package": spec["package"], "applied_at": applied_at, "backup": str(backup), "pre_counts": pre, "notes_appended": {}, "detached": []}
    try:
        cur.execute("BEGIN IMMEDIATE")
        # Fingerprint gates on all five subjects (armed from the 2026-12-03 cluster audit; untouched since).
        pre_fps = {}
        for pid in SUBJECTS:
            if not cur.execute("SELECT 1 FROM persons WHERE person_id=?", (pid,)).fetchone():
                raise RuntimeError("person missing: profile " + str(pid))
            fp = fingerprint(cur, pid)
            pre_fps[pid] = fp
            if fp != spec["fingerprints"][str(pid)]:
                raise RuntimeError("fingerprint mismatch on profile " + str(pid) + ": got " + fp + " expected " + spec["fingerprints"][str(pid)])
        register["fingerprints_pre"] = {str(k): v for k, v in pre_fps.items()}
        pre_fact_sets = {pid: fact_ids(cur, pid) for pid in SUBJECTS}
        # Person-row and shape gates on all five subjects.
        for pid in SUBJECTS:
            gate_person_row(cur, spec, pid)
            gate_subject_shapes(cur, spec, pid)
        gate_bystander(cur, spec)
        gate_detach_arms(cur, spec)
        # Writes, part 1: append the cluster hold note to each subject's notes
        # (note text carries its leading space; empty notes take it lstripped).
        for n in spec["notes"]:
            pid = n["person_id"]
            before = notes_of(cur, pid)
            if before is None:
                raise RuntimeError("person missing at write time: profile " + str(pid))
            if n["marker"] in before:
                raise RuntimeError("hold marker already present on " + str(pid) + " inside the transaction; inconsistent state")
            after = (before + n["note"]) if before.strip() else n["note"].lstrip()
            cur.execute("UPDATE persons SET notes=? WHERE person_id=?", (after, pid))
            register["notes_appended"][str(pid)] = {"before": before, "after": after}
        # Writes, part 2: detach the three 1840 Racial Classification facts to
        # the register (full rows recorded here), then delete citations, then facts.
        for d in spec["detaches"]:
            frow = rowdict(cur, "SELECT * FROM facts WHERE fact_id=?", (d["fact_id"],))
            crows = rowsdict(cur, "SELECT * FROM citations WHERE fact_id=? ORDER BY citation_id", (d["fact_id"],))
            register["detached"].append({"fact_id": d["fact_id"], "person_id": d["person_id"], "reason": d["reason"], "fact": frow, "citations": crows})
            cur.execute("DELETE FROM citations WHERE fact_id=?", (d["fact_id"],))
            cur.execute("DELETE FROM facts WHERE fact_id=?", (d["fact_id"],))
        # Post gates, still inside the transaction.
        post = counts(cur)
        if post != spec["post"]:
            raise RuntimeError("post counts mismatch: got " + json.dumps(post) + " expected " + json.dumps(spec["post"]))
        for pid in SUBJECTS:
            gate_person_row(cur, spec, pid)
            gate_subject_shapes(cur, spec, pid)
            if markers[pid] not in (notes_of(cur, pid) or ""):
                raise RuntimeError("hold note missing on " + str(pid) + " after append")
        gate_bystander(cur, spec)
        for fid in detach_ids:
            if cur.execute("SELECT 1 FROM facts WHERE fact_id=?", (fid,)).fetchone():
                raise RuntimeError("detach fact still present after delete: " + str(fid))
            if cur.execute("SELECT 1 FROM citations WHERE fact_id=?", (fid,)).fetchone():
                raise RuntimeError("detach citations still present after delete on fact " + str(fid))
        # Fact sets after the writes: exactly the pre sets minus each
        # subject's detached fact (the audit fingerprint covers the person
        # row, so every subject's fingerprint changes with the note append;
        # post fingerprints are recorded, not gated).
        detach_by_person = {d["person_id"]: d["fact_id"] for d in spec["detaches"]}
        for pid in SUBJECTS:
            want = [f for f in pre_fact_sets[pid] if f != detach_by_person.get(pid)]
            got = fact_ids(cur, pid)
            if got != want:
                raise RuntimeError("post fact set mismatch on " + str(pid) + ": got " + str(got) + " expected " + str(want))
        post_fps = {}
        for pid in SUBJECTS:
            post_fps[pid] = fingerprint(cur, pid)
        register["fingerprints_post"] = {str(k): v for k, v in post_fps.items()}
        register["post_counts"] = post
        cur.execute("COMMIT")
    except Exception as e:
        cur.execute("ROLLBACK")
        print("ABORT: " + str(e) + " (transaction rolled back; DB unchanged apart from the backup file)")
        return 1
    REGISTER_PATH.write_text(json.dumps(register, indent=1, sort_keys=True))
    print("APPLIED. unresolved-cluster hold notes appended to 963, 2588, 2590, 5032, 5101; 1840 Racial Classification facts 15923, 15924, 15925 detached to the register. post counts: " + json.dumps(post))
    print("register: " + str(REGISTER_PATH))
    return 0

if __name__ == "__main__":
    sys.exit(main())
