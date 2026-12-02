import hashlib, json, os, shutil, sqlite3, sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
SPEC_PATH = HERE / "clark_9336_disentangle_package.json"
REGISTER_PATH = HERE / "clark_9336_disentangle_register.json"
TABLES = ["persons", "facts", "citations", "relationships", "sources", "person_photos", "person_obituaries", "personas", "person_persona_links"]

def db_path():
    env = os.environ.get("CLARK9336_DB")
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
    del_fact_ids = [fd["fact_id"] for fd in spec["facts_delete"]]
    del_rel_ids = [rd["id"] for rd in spec["relationships_delete"]]
    facts_present = [f for f in del_fact_ids if cur.execute("SELECT 1 FROM facts WHERE fact_id=?", (f,)).fetchone()]
    rels_present = [r for r in del_rel_ids if cur.execute("SELECT 1 FROM relationships WHERE id=?", (r,)).fetchone()]
    markers_present = True
    for na in spec["notes_append"]:
        row = cur.execute("SELECT notes FROM persons WHERE person_id=?", (na["person_id"],)).fetchone()
        if not row or na["marker"] not in (row[0] or ""):
            markers_present = False
    if pre == spec["post"] and not facts_present and not rels_present and markers_present:
        print("ALREADY APPLIED: post-state counts match, deleted facts and rows are absent, notes markers present. Nothing done.")
        return 0
    if pre != spec["baseline"]:
        print("ABORT: baseline mismatch. got " + json.dumps(pre) + " expected " + json.dumps(spec["baseline"]))
        return 1
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    backup = db.with_name(db.name + ".backup-" + stamp)
    shutil.copyfile(str(db), str(backup))
    print("backup: " + str(backup))
    register = {"package": spec["package"], "applied_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "backup": str(backup), "pre_counts": pre, "relationships_deleted": [], "facts_deleted": [], "citations_deleted": [], "notes_appended": [], "followups": spec.get("followups", [])}
    try:
        cur.execute("BEGIN IMMEDIATE")
        for pid_s, fp in spec["fingerprints"].items():
            pid = int(pid_s)
            if not cur.execute("SELECT 1 FROM persons WHERE person_id=?", (pid,)).fetchone():
                raise RuntimeError("person missing: " + pid_s)
            if fingerprint(cur, pid) != fp:
                raise RuntimeError("fingerprint mismatch on profile " + pid_s)
        for pid_s, ids in spec["row_gates"].items():
            got = rel_ids_touching(cur, int(pid_s))
            if got != sorted(ids):
                raise RuntimeError("row gate mismatch on profile " + pid_s + ": got " + str(got) + " expected " + str(sorted(ids)))
        for pid_s, ids in spec["facts_before"].items():
            got = sorted(r[0] for r in cur.execute("SELECT fact_id FROM facts WHERE person_id=?", (int(pid_s),)).fetchall())
            if got != sorted(ids):
                raise RuntimeError("fact gate mismatch on profile " + pid_s + ": got " + str(got) + " expected " + str(sorted(ids)))
        for fd in spec["facts_delete"]:
            f = rowdict(cur, "SELECT * FROM facts WHERE fact_id=?", (fd["fact_id"],))
            if not f or f["person_id"] != fd["person_id"]:
                raise RuntimeError("fact_delete gate failed on fact " + str(fd["fact_id"]))
            cits = rowsdict(cur, "SELECT * FROM citations WHERE fact_id=? ORDER BY citation_id", (fd["fact_id"],))
            if sorted(c["citation_id"] for c in cits) != sorted(fd["citations"]):
                raise RuntimeError("citation set mismatch on fact " + str(fd["fact_id"]) + ": fact carries " + str(sorted(c["citation_id"] for c in cits)) + ", spec says " + str(sorted(fd["citations"])))
            register["facts_deleted"].append(f)
            register["citations_deleted"].extend(cits)
        for rd in spec["relationships_delete"]:
            r = rowdict(cur, "SELECT * FROM relationships WHERE id=?", (rd["id"],))
            if not r:
                raise RuntimeError("relationship delete gate failed on rel " + str(rd["id"]))
            entry = dict(r)
            entry["reason"] = rd["reason"]
            register["relationships_deleted"].append(entry)
        for c in register["citations_deleted"]:
            cur.execute("DELETE FROM citations WHERE citation_id=?", (c["citation_id"],))
        for f in register["facts_deleted"]:
            cur.execute("DELETE FROM facts WHERE fact_id=?", (f["fact_id"],))
        for r in register["relationships_deleted"]:
            cur.execute("DELETE FROM relationships WHERE id=?", (r["id"],))
        for na in spec["notes_append"]:
            row = cur.execute("SELECT notes FROM persons WHERE person_id=?", (na["person_id"],)).fetchone()
            notes = (row[0] or "") if row else ""
            if na["marker"] not in notes:
                new_notes = notes + na["note"] if notes.strip() else na["note"].strip()
                cur.execute("UPDATE persons SET notes=? WHERE person_id=?", (new_notes, na["person_id"]))
                register["notes_appended"].append({"person_id": na["person_id"], "note": na["note"]})
        post = counts(cur)
        if post != spec["post"]:
            raise RuntimeError("post counts mismatch: got " + json.dumps(post) + " expected " + json.dumps(spec["post"]))
        for pid_s, ids in spec["row_gates_after"].items():
            got = rel_ids_touching(cur, int(pid_s))
            if got != sorted(ids):
                raise RuntimeError("post row set mismatch on profile " + pid_s + ": got " + str(got) + " expected " + str(sorted(ids)))
        for pid_s, ids in spec["facts_after"].items():
            got = sorted(r[0] for r in cur.execute("SELECT fact_id FROM facts WHERE person_id=?", (int(pid_s),)).fetchall())
            if got != sorted(ids):
                raise RuntimeError("post fact set mismatch on profile " + pid_s + ": got " + str(got) + " expected " + str(sorted(ids)))
        for fid in del_fact_ids:
            if cur.execute("SELECT 1 FROM facts WHERE fact_id=?", (fid,)).fetchone():
                raise RuntimeError("deleted fact still present: " + str(fid))
        for rid in del_rel_ids:
            if cur.execute("SELECT 1 FROM relationships WHERE id=?", (rid,)).fetchone():
                raise RuntimeError("deleted relationship still present: " + str(rid))
        stray = cur.execute("SELECT COUNT(*) FROM relationships WHERE (person_a_id=11878 AND person_b_id IN (9336, 10421, 9350)) OR (person_b_id=11878 AND person_a_id IN (9336, 10421, 9350))").fetchone()[0]
        if stray:
            raise RuntimeError("Cassius Mosley spouse rows remain: " + str(stray))
        if fingerprint(cur, 9334) != spec["fingerprints"]["9334"]:
            raise RuntimeError("profile 9334 fingerprint changed; its facts must not change")
        for na in spec["notes_append"]:
            notes_now = cur.execute("SELECT notes FROM persons WHERE person_id=?", (na["person_id"],)).fetchone()[0] or ""
            if na["marker"] not in notes_now:
                raise RuntimeError("disentangle note missing on profile " + str(na["person_id"]))
        register["post_counts"] = post
        cur.execute("COMMIT")
    except Exception as e:
        cur.execute("ROLLBACK")
        print("ABORT: " + str(e) + " (transaction rolled back; DB unchanged apart from the backup file)")
        return 1
    REGISTER_PATH.write_text(json.dumps(register, indent=1, sort_keys=True))
    print("APPLIED. post counts: " + json.dumps(post))
    print("register: " + str(REGISTER_PATH))
    return 0

if __name__ == "__main__":
    sys.exit(main())
