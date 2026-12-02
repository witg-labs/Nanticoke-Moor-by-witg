import hashlib, json, os, shutil, sqlite3, sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
SPEC_PATH = HERE / "harmon_1039_cleanup_package.json"
REGISTER_PATH = HERE / "harmon_1039_cleanup_register.json"
TABLES = ["persons", "facts", "citations", "relationships", "sources", "person_photos", "person_obituaries", "personas", "person_persona_links"]

def db_path():
    env = os.environ.get("HARMON_1039_DB")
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

def already_applied(cur, spec):
    if counts(cur) != spec["post"]:
        return False
    for p in spec["profiles"]:
        for fid in p["facts_delete"]:
            if cur.execute("SELECT 1 FROM facts WHERE fact_id=?", (fid,)).fetchone():
                return False
        for rid in p["relationships_delete"]:
            if cur.execute("SELECT 1 FROM relationships WHERE id=?", (rid,)).fetchone():
                return False
        row = cur.execute("SELECT notes FROM persons WHERE person_id=?", (p["person_id"],)).fetchone()
        if not row or p["note_marker"] not in (row[0] or ""):
            return False
    return True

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
    if already_applied(cur, spec):
        print("ALREADY APPLIED: post-state counts match, deleted rows are absent, and both notes carry the package marker. Nothing done.")
        return 0
    if pre != spec["baseline"]:
        print("ABORT: baseline mismatch. got " + json.dumps(pre) + " expected " + json.dumps(spec["baseline"]))
        return 1
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    backup = db.with_name(db.name + ".backup-" + stamp)
    shutil.copyfile(str(db), str(backup))
    print("backup: " + str(backup))
    register = {"package": spec["package"], "applied_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "backup": str(backup), "pre_counts": pre, "profiles": [], "untouched_rows": []}
    try:
        cur.execute("BEGIN IMMEDIATE")
        for p in spec["profiles"]:
            pid = p["person_id"]
            entry = {"person_id": pid, "facts_deleted": [], "citations_deleted": [], "relationships_deleted": [], "note_appended": False}
            prow = rowdict(cur, "SELECT * FROM persons WHERE person_id=?", (pid,))
            if not prow:
                raise RuntimeError("person missing: " + str(pid))
            if fingerprint(cur, pid) != p["fingerprint"]:
                raise RuntimeError("fingerprint mismatch on " + str(pid))
            got_rels = rel_ids_touching(cur, pid)
            if got_rels != sorted(p["relationships_gate"]):
                raise RuntimeError("relationship row gate failed on " + str(pid) + ": got " + str(got_rels) + ", spec says " + str(sorted(p["relationships_gate"])))
            for rid in p["relationships_gate"]:
                if rid not in p["relationships_delete"]:
                    register["untouched_rows"].append(rowdict(cur, "SELECT * FROM relationships WHERE id=?", (rid,)))
            del_cit_ids = []
            for fid in p["facts_delete"]:
                f = rowdict(cur, "SELECT * FROM facts WHERE fact_id=?", (fid,))
                if not f or f["person_id"] != pid:
                    raise RuntimeError("fact_delete gate failed on fact " + str(fid))
                cits = rowsdict(cur, "SELECT * FROM citations WHERE fact_id=? ORDER BY citation_id", (fid,))
                entry["facts_deleted"].append(f)
                entry["citations_deleted"].extend(cits)
                del_cit_ids.extend(c["citation_id"] for c in cits)
            if sorted(del_cit_ids) != sorted(p["citations_delete"]):
                raise RuntimeError("citation set mismatch on " + str(pid) + ": facts carry " + str(sorted(del_cit_ids)) + ", spec says " + str(sorted(p["citations_delete"])))
            for rid in p["relationships_delete"]:
                r = rowdict(cur, "SELECT * FROM relationships WHERE id=?", (rid,))
                if not r:
                    raise RuntimeError("relationship delete gate failed on rel " + str(rid) + ": missing")
                endpoints = {r["person_a_id"], r["person_b_id"]}
                if endpoints != {pid, p["relationships_delete_counterpart"]}:
                    raise RuntimeError("relationship delete gate failed on rel " + str(rid) + ": endpoints " + str(sorted(endpoints)) + ", expected " + str(sorted({pid, p["relationships_delete_counterpart"]})))
                entry["relationships_deleted"].append(r)
            for cid in del_cit_ids:
                cur.execute("DELETE FROM citations WHERE citation_id=?", (cid,))
            for fid in p["facts_delete"]:
                cur.execute("DELETE FROM facts WHERE fact_id=?", (fid,))
            for r in entry["relationships_deleted"]:
                cur.execute("DELETE FROM relationships WHERE id=?", (r["id"],))
            notes_now = prow.get("notes") or ""
            if p["note_marker"] not in notes_now:
                new_notes = (notes_now + p["note"]) if notes_now.strip() else p["note"].strip()
                cur.execute("UPDATE persons SET notes=? WHERE person_id=?", (new_notes, pid))
                entry["note_appended"] = True
            register["profiles"].append(entry)
        post = counts(cur)
        if post != spec["post"]:
            raise RuntimeError("post counts mismatch: got " + json.dumps(post) + " expected " + json.dumps(spec["post"]))
        for p in spec["profiles"]:
            pid = p["person_id"]
            got_facts = sorted(r[0] for r in cur.execute("SELECT fact_id FROM facts WHERE person_id=?", (pid,)))
            if got_facts != sorted(p["facts_after"]):
                raise RuntimeError("fact set mismatch on " + str(pid) + ": " + str(got_facts))
            got_rels = rel_ids_touching(cur, pid)
            if got_rels != sorted(p["relationships_after"]):
                raise RuntimeError("relationship set mismatch on " + str(pid) + ": " + str(got_rels))
            for fid in p["facts_delete"]:
                if cur.execute("SELECT 1 FROM facts WHERE fact_id=?", (fid,)).fetchone():
                    raise RuntimeError("deleted fact still present: " + str(fid))
            for cid in p["citations_delete"]:
                if cur.execute("SELECT 1 FROM citations WHERE citation_id=?", (cid,)).fetchone():
                    raise RuntimeError("deleted citation still present: " + str(cid))
            notes_now = cur.execute("SELECT notes FROM persons WHERE person_id=?", (pid,)).fetchone()[0] or ""
            if p["note_marker"] not in notes_now:
                raise RuntimeError("package note missing on " + str(pid))
        for before in register["untouched_rows"]:
            after = rowdict(cur, "SELECT * FROM relationships WHERE id=?", (before["id"],))
            if after != before:
                raise RuntimeError("untouched relationship row changed: " + str(before["id"]))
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
