import hashlib, json, os, shutil, sqlite3, sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
SPEC_PATH = HERE / "sockum_disentangle_package.json"
REGISTER_PATH = HERE / "sockum_disentangle_register.json"
TABLES = ["persons", "facts", "citations", "relationships", "sources", "person_photos", "person_obituaries", "personas", "person_persona_links"]

def db_path():
    env = os.environ.get("SOCKUM_DB")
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

def rel_ids(cur, pid):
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
    a = spec["profile_a"]
    b = spec["profile_b"]
    pre = counts(cur)
    facts_gone = all(not cur.execute("SELECT 1 FROM facts WHERE fact_id=?", (fid,)).fetchone() for fid in spec["facts_delete"])
    markers_present = True
    for n in spec["notes"]:
        row = cur.execute("SELECT notes FROM persons WHERE person_id=?", (n["person"],)).fetchone()
        if not row or n["marker"] not in (row[0] or ""):
            markers_present = False
    a_rows_gone = rel_ids(cur, a) == []
    if pre == spec["post"] and facts_gone and markers_present and a_rows_gone:
        print("ALREADY APPLIED: post-state counts match, detached facts are absent, profile " + str(a) + " carries no relationship rows, and both disentangle notes are present. Nothing done.")
        return 0
    if pre != spec["baseline"]:
        print("ABORT: baseline mismatch. got " + json.dumps(pre) + " expected " + json.dumps(spec["baseline"]))
        return 1
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    backup = db.with_name(db.name + ".backup-" + stamp)
    shutil.copyfile(str(db), str(backup))
    print("backup: " + str(backup))
    register = {"package": spec["package"], "applied_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "backup": str(backup), "pre_counts": pre, "disentangle": {}}
    try:
        cur.execute("BEGIN IMMEDIATE")
        entry = {"profile_a": a, "profile_b": b, "relationships_deleted": [], "relationships_repointed": [], "facts_deleted": [], "citations_deleted": [], "notes_appended": []}
        arow = rowdict(cur, "SELECT * FROM persons WHERE person_id=?", (a,))
        brow = rowdict(cur, "SELECT * FROM persons WHERE person_id=?", (b,))
        if not arow or not brow:
            raise RuntimeError("person missing: profile_a " + str(a) + " or profile_b " + str(b))
        if fingerprint(cur, a) != spec["fingerprints"][str(a)]:
            raise RuntimeError("fingerprint mismatch on profile " + str(a))
        if fingerprint(cur, b) != spec["fingerprints"][str(b)]:
            raise RuntimeError("fingerprint mismatch on profile " + str(b))
        got_a = rel_ids(cur, a)
        if got_a != sorted(spec["rows_gate_a"]):
            raise RuntimeError("relationship row gate failed on profile " + str(a) + ": got " + str(got_a) + ", expected " + str(sorted(spec["rows_gate_a"])))
        got_b = rel_ids(cur, b)
        if got_b != sorted(spec["rows_gate_b"]):
            raise RuntimeError("relationship row gate failed on profile " + str(b) + ": got " + str(got_b) + ", expected " + str(sorted(spec["rows_gate_b"])))
        for rid in spec["relationships_delete"]:
            r = rowdict(cur, "SELECT * FROM relationships WHERE id=?", (rid,))
            if not r or (r["person_a_id"] != a and r["person_b_id"] != a):
                raise RuntimeError("relationship delete gate failed on rel " + str(rid))
            entry["relationships_deleted"].append(r)
        for rid in spec["relationships_repoint"]:
            r = rowdict(cur, "SELECT * FROM relationships WHERE id=?", (rid,))
            if not r or (r["person_a_id"] != a and r["person_b_id"] != a):
                raise RuntimeError("relationship repoint gate failed on rel " + str(rid))
            entry["relationships_repointed"].append({"before": r})
        del_cit_ids = []
        for fid in spec["facts_delete"]:
            f = rowdict(cur, "SELECT * FROM facts WHERE fact_id=?", (fid,))
            if not f or f["person_id"] != a:
                raise RuntimeError("fact_delete gate failed on fact " + str(fid))
            cits = rowsdict(cur, "SELECT * FROM citations WHERE fact_id=? ORDER BY citation_id", (fid,))
            entry["facts_deleted"].append(f)
            entry["citations_deleted"].extend(cits)
            del_cit_ids.extend(c["citation_id"] for c in cits)
        if sorted(del_cit_ids) != sorted(spec["citations_delete"]):
            raise RuntimeError("citation set mismatch on profile " + str(a) + ": facts carry " + str(sorted(del_cit_ids)) + ", spec says " + str(sorted(spec["citations_delete"])))
        for r in entry["relationships_deleted"]:
            cur.execute("DELETE FROM relationships WHERE id=?", (r["id"],))
        for item in entry["relationships_repointed"]:
            r = item["before"]
            na = b if r["person_a_id"] == a else r["person_a_id"]
            nb = b if r["person_b_id"] == a else r["person_b_id"]
            cur.execute("UPDATE relationships SET person_a_id=?, person_b_id=? WHERE id=?", (na, nb, r["id"]))
            item["after"] = {"id": r["id"], "person_a_id": na, "person_b_id": nb, "relationship_type": r["relationship_type"]}
        for cid in del_cit_ids:
            cur.execute("DELETE FROM citations WHERE citation_id=?", (cid,))
        for fid in spec["facts_delete"]:
            cur.execute("DELETE FROM facts WHERE fact_id=?", (fid,))
        for n in spec["notes"]:
            pid = n["person"]
            notes_now = cur.execute("SELECT notes FROM persons WHERE person_id=?", (pid,)).fetchone()[0] or ""
            if n["marker"] not in notes_now:
                new_notes = (notes_now + " " + n["note"]) if notes_now.strip() else n["note"]
                cur.execute("UPDATE persons SET notes=? WHERE person_id=?", (new_notes, pid))
                entry["notes_appended"].append({"person": pid, "note": n["note"]})
        register["disentangle"] = entry
        post = counts(cur)
        if post != spec["post"]:
            raise RuntimeError("post counts mismatch: got " + json.dumps(post) + " expected " + json.dumps(spec["post"]))
        got_facts_a = sorted(r[0] for r in cur.execute("SELECT fact_id FROM facts WHERE person_id=?", (a,)))
        if got_facts_a != sorted(spec["facts_after_a"]):
            raise RuntimeError("profile_a fact set mismatch on " + str(a) + ": " + str(got_facts_a))
        n_rel_a = cur.execute("SELECT COUNT(*) FROM relationships WHERE person_a_id=? OR person_b_id=?", (a, a)).fetchone()[0]
        if n_rel_a != spec["relationship_rows_after_a"]:
            raise RuntimeError("profile_a relationship count mismatch on " + str(a) + ": " + str(n_rel_a))
        n_rel_b = cur.execute("SELECT COUNT(*) FROM relationships WHERE person_a_id=? OR person_b_id=?", (b, b)).fetchone()[0]
        if n_rel_b != spec["relationship_rows_after_b"]:
            raise RuntimeError("profile_b relationship count mismatch on " + str(b) + ": " + str(n_rel_b))
        dup = cur.execute("SELECT COUNT(*) FROM (SELECT 1 FROM relationships WHERE person_a_id=? OR person_b_id=? GROUP BY person_a_id, person_b_id, relationship_type HAVING COUNT(*) > 1)", (b, b)).fetchone()[0]
        if dup:
            raise RuntimeError("duplicate relationship tuples remain around profile " + str(b))
        for fid in spec["facts_delete"]:
            if cur.execute("SELECT COUNT(*) FROM citations WHERE fact_id=?", (fid,)).fetchone()[0] != 0:
                raise RuntimeError("citations remain on deleted fact " + str(fid))
        for n in spec["notes"]:
            notes_now = cur.execute("SELECT notes FROM persons WHERE person_id=?", (n["person"],)).fetchone()[0] or ""
            if n["marker"] not in notes_now:
                raise RuntimeError("disentangle note missing on profile " + str(n["person"]))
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
