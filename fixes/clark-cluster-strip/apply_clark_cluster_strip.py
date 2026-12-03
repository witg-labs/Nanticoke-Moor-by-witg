import hashlib, json, os, shutil, sqlite3, sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
SPEC_PATH = HERE / "clark_cluster_strip_package.json"
REGISTER_PATH = HERE / "clark_cluster_strip_register.json"
TABLES = ["persons", "facts", "citations", "relationships", "sources", "person_photos", "person_obituaries", "personas", "person_persona_links"]

def db_path():
    env = os.environ.get("CLARK_DB")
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

def photo_gates(cur, spec):
    for p in spec["photos_untouched"]:
        row = rowdict(cur, "SELECT * FROM person_photos WHERE id=?", (p["row_id"],))
        if not row or row["person_id"] != p["person_id"] or row["photo_id"] != p["photo_id"] or row["is_primary"] != p["is_primary"]:
            raise RuntimeError("photo gate failed on person_photos row " + str(p["row_id"]) + ": " + json.dumps(row))

def persona_link_gates(cur, spec):
    for pid_s, want in spec["persona_link_counts"].items():
        got = cur.execute("SELECT COUNT(*) FROM person_persona_links WHERE person_id=?", (int(pid_s),)).fetchone()[0]
        if got != want:
            raise RuntimeError("persona link count gate failed on " + pid_s + ": got " + str(got) + " expected " + str(want))

def person_row_gate(cur, chg):
    row = rowdict(cur, "SELECT * FROM persons WHERE person_id=?", (chg["person_id"],))
    if not row:
        raise RuntimeError("person missing: " + str(chg["person_id"]))
    if row["name"] != chg["name"]:
        raise RuntimeError("person name gate failed on " + str(chg["person_id"]) + ": got " + repr(row["name"]) + " expected " + repr(chg["name"]))
    if (row["birth_info"] or "") != chg["birth_info_from"]:
        raise RuntimeError("birth_info gate failed on " + str(chg["person_id"]) + ": got " + repr(row["birth_info"]) + " expected " + repr(chg["birth_info_from"]))
    if (row["death_info"] or "") != chg["death_info"]:
        raise RuntimeError("death_info gate failed on " + str(chg["person_id"]) + ": got " + repr(row["death_info"]) + " expected " + repr(chg["death_info"]))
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
    detach_absent = all(not cur.execute("SELECT 1 FROM facts WHERE fact_id=?", (d["fact_id"],)).fetchone() for d in spec["facts_detach"])
    births_cleared = True
    for chg in spec["person_row_changes"]:
        r = cur.execute("SELECT birth_info FROM persons WHERE person_id=?", (chg["person_id"],)).fetchone()
        if not r or (r[0] or "") != chg["birth_info_to"]:
            births_cleared = False
    notes_present = True
    for n in spec["notes"]:
        r = cur.execute("SELECT notes FROM persons WHERE person_id=?", (n["person_id"],)).fetchone()
        if not r or n["marker"] not in (r[0] or ""):
            notes_present = False
    if pre == spec["post"] and detach_absent and births_cleared and notes_present:
        print("ALREADY APPLIED: post-state counts match, the 18 shared-layer facts are absent, and the three birth_info fields are cleared. Nothing done.")
        return 0
    if pre != spec["baseline"]:
        print("ABORT: baseline mismatch. got " + json.dumps(pre) + " expected " + json.dumps(spec["baseline"]))
        return 1
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    backup = db.with_name(db.name + ".backup-" + stamp)
    shutil.copyfile(str(db), str(backup))
    print("backup: " + str(backup))
    register = {"package": spec["package"], "applied_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "backup": str(backup), "pre_counts": pre, "facts_detached": [], "birth_info_changes": [], "notes_appended": [], "spotted_followups": spec["spotted_followups"]}
    try:
        cur.execute("BEGIN IMMEDIATE")
        for pid_s, fp in spec["fingerprints"].items():
            pid = int(pid_s)
            if not cur.execute("SELECT 1 FROM persons WHERE person_id=?", (pid,)).fetchone():
                raise RuntimeError("person missing: " + str(pid))
            if fingerprint(cur, pid) != fp:
                raise RuntimeError("fingerprint mismatch on " + str(pid))
        for chg in spec["person_row_changes"]:
            person_row_gate(cur, chg)
        for pid_s, want in spec["row_gates"].items():
            got = rel_ids_touching(cur, int(pid_s))
            if got != sorted(want):
                raise RuntimeError("relationship row gate failed on " + pid_s + ": got " + str(got) + " expected " + str(sorted(want)))
        photo_gates(cur, spec)
        persona_link_gates(cur, spec)
        # Operation 1: detach the 18 shared-layer facts to the register and delete them
        # with all their citations. Each fact and citation is recorded in full first.
        for d in spec["facts_detach"]:
            f = rowdict(cur, "SELECT * FROM facts WHERE fact_id=?", (d["fact_id"],))
            if not f or f["person_id"] != d["person_id"]:
                raise RuntimeError("fact detach gate failed on fact " + str(d["fact_id"]) + ": not on profile " + str(d["person_id"]))
            if f["fact_type"] != d["fact_type"]:
                raise RuntimeError("fact detach gate failed on fact " + str(d["fact_id"]) + ": type is " + repr(f["fact_type"]) + " expected " + repr(d["fact_type"]))
            cits = rowsdict(cur, "SELECT * FROM citations WHERE fact_id=? ORDER BY citation_id", (d["fact_id"],))
            have = sorted(c["citation_id"] for c in cits)
            if have != sorted(d["citations"]):
                raise RuntimeError("citation set mismatch on fact " + str(d["fact_id"]) + ": got " + str(have) + " expected " + str(sorted(d["citations"])))
            register["facts_detached"].append({"fact": f, "citations": cits, "reason": spec["detach_reason"]})
            for c in cits:
                cur.execute("DELETE FROM citations WHERE citation_id=?", (c["citation_id"],))
            cur.execute("DELETE FROM facts WHERE fact_id=?", (d["fact_id"],))
        # Operation 2: clear birth_info on the three profiles (old value recorded above
        # in the register entry for each change, taken from the gated pre-state row).
        for chg in spec["person_row_changes"]:
            row = person_row_gate(cur, chg)
            register["birth_info_changes"].append({"person_id": chg["person_id"], "person_row_before": row, "field": "birth_info", "from": chg["birth_info_from"], "to": chg["birth_info_to"]})
            cur.execute("UPDATE persons SET birth_info=? WHERE person_id=?", (chg["birth_info_to"], chg["person_id"]))
        # Operation 3: notes, idempotent on the marker.
        for n in spec["notes"]:
            cur_notes = cur.execute("SELECT notes FROM persons WHERE person_id=?", (n["person_id"],)).fetchone()[0] or ""
            if n["marker"] not in cur_notes:
                cur.execute("UPDATE persons SET notes=? WHERE person_id=?", (cur_notes + n["note"], n["person_id"]))
                register["notes_appended"].append(n["person_id"])
        post = counts(cur)
        if post != spec["post"]:
            raise RuntimeError("post counts mismatch: got " + json.dumps(post) + " expected " + json.dumps(spec["post"]))
        for pid_s, want in spec["after"].items():
            if not pid_s.isdigit():
                continue
            pid = int(pid_s)
            got_facts = sorted(r[0] for r in cur.execute("SELECT fact_id FROM facts WHERE person_id=?", (pid,)))
            if got_facts != sorted(want["facts"]):
                raise RuntimeError("fact set mismatch on " + pid_s + ": got " + str(got_facts) + " expected " + str(sorted(want["facts"])))
            got_rels = rel_ids_touching(cur, pid)
            if got_rels != sorted(want["relationship_rows"]):
                raise RuntimeError("relationship set mismatch on " + pid_s + ": got " + str(got_rels) + " expected " + str(sorted(want["relationship_rows"])))
        for fid_s, want in spec["after"]["fact_citations"].items():
            got = sorted(r[0] for r in cur.execute("SELECT citation_id FROM citations WHERE fact_id=?", (int(fid_s),)))
            if got != sorted(want):
                raise RuntimeError("citation set mismatch on kept fact " + fid_s + ": got " + str(got) + " expected " + str(sorted(want)))
        for d in spec["facts_detach"]:
            if cur.execute("SELECT 1 FROM facts WHERE fact_id=?", (d["fact_id"],)).fetchone():
                raise RuntimeError("detached fact still present: " + str(d["fact_id"]))
            for cid in d["citations"]:
                if cur.execute("SELECT 1 FROM citations WHERE citation_id=?", (cid,)).fetchone():
                    raise RuntimeError("detached citation still present: " + str(cid))
        for chg in spec["person_row_changes"]:
            row = rowdict(cur, "SELECT name, birth_info, death_info FROM persons WHERE person_id=?", (chg["person_id"],))
            if (row["birth_info"] or "") != chg["birth_info_to"] or (row["death_info"] or "") != chg["death_info"] or row["name"] != chg["name"]:
                raise RuntimeError("person row post-check failed on " + str(chg["person_id"]))
        photo_gates(cur, spec)
        persona_link_gates(cur, spec)
        for n in spec["notes"]:
            notes_now = cur.execute("SELECT notes FROM persons WHERE person_id=?", (n["person_id"],)).fetchone()[0] or ""
            if n["marker"] not in notes_now:
                raise RuntimeError("strip note missing on " + str(n["person_id"]))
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
