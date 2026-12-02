import hashlib, json, os, shutil, sqlite3, sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
SPEC_PATH = HERE / "agnes_disentangle_package.json"
REGISTER_PATH = HERE / "agnes_disentangle_register.json"
TABLES = ["persons", "facts", "citations", "relationships", "sources", "person_photos", "person_obituaries", "personas", "person_persona_links"]

def db_path():
    env = os.environ.get("AGNES_DB")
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
    p = spec["photo_untouched"]
    row = rowdict(cur, "SELECT * FROM person_photos WHERE id=?", (p["row_id"],))
    if not row or row["person_id"] != p["person_id"] or row["photo_id"] != p["photo_id"] or row["is_primary"] != p["is_primary"]:
        raise RuntimeError("photo gate failed on person_photos row " + str(p["row_id"]) + ": " + json.dumps(row))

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
    moved = spec["facts_move"]
    facts_on_target = all(cur.execute("SELECT 1 FROM facts WHERE fact_id=? AND person_id=?", (mv["fact_id"], mv["to"])).fetchone() for mv in moved)
    deleted_absent = all(not cur.execute("SELECT 1 FROM relationships WHERE id=?", (rid,)).fetchone() for rid in spec["relationships_delete"]) and all(not cur.execute("SELECT 1 FROM relationships WHERE id=?", (d["id"],)).fetchone() for d in spec["relationships_delete_superseded"])
    detached_absent = all(not cur.execute("SELECT 1 FROM citations WHERE citation_id=?", (cid,)).fetchone() for mv in moved for cid in mv["citations_detach"]) and all(not cur.execute("SELECT 1 FROM citations WHERE citation_id=?", (d["citation_id"],)).fetchone() for d in spec["citations_detach"])
    if pre == spec["post"] and facts_on_target and deleted_absent and detached_absent:
        print("ALREADY APPLIED: post-state counts match, census facts are on 9964, and the deleted rows are absent. Nothing done.")
        return 0
    if pre != spec["baseline"]:
        print("ABORT: baseline mismatch. got " + json.dumps(pre) + " expected " + json.dumps(spec["baseline"]))
        return 1
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    backup = db.with_name(db.name + ".backup-" + stamp)
    shutil.copyfile(str(db), str(backup))
    print("backup: " + str(backup))
    register = {"package": spec["package"], "applied_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "backup": str(backup), "pre_counts": pre, "facts_moved": [], "citations_detached": [], "relationships_repointed": [], "relationships_deleted": [], "relationships_deleted_superseded": [], "name_field_changes": {}, "notes_appended": []}
    try:
        cur.execute("BEGIN IMMEDIATE")
        for pid_s, fp in spec["fingerprints"].items():
            pid = int(pid_s)
            if not cur.execute("SELECT 1 FROM persons WHERE person_id=?", (pid,)).fetchone():
                raise RuntimeError("person missing: " + str(pid))
            if fingerprint(cur, pid) != fp:
                raise RuntimeError("fingerprint mismatch on " + str(pid))
        for pid_s, want in spec["row_gates"].items():
            got = rel_ids_touching(cur, int(pid_s))
            if got != sorted(want):
                raise RuntimeError("relationship row gate failed on " + pid_s + ": got " + str(got) + " expected " + str(sorted(want)))
        photo_gate(cur, spec)
        nfc = spec["name_field_changes"]
        trow = rowdict(cur, "SELECT * FROM persons WHERE person_id=?", (nfc["person_id"],))
        for field in ("maiden_name", "married_last_name"):
            if (trow.get(field) or "") != nfc[field][0]:
                raise RuntimeError("name field gate failed: " + field + " on " + str(nfc["person_id"]) + " is " + repr(trow.get(field)) + ", expected " + repr(nfc[field][0]))
            register["name_field_changes"][field] = {"from": nfc[field][0], "to": nfc[field][1]}
        # Operation 1: detach wrong-era citations from the moved facts, then move the facts.
        for mv in moved:
            f = rowdict(cur, "SELECT * FROM facts WHERE fact_id=?", (mv["fact_id"],))
            if not f or f["person_id"] != mv["from"]:
                raise RuntimeError("fact_move gate failed on fact " + str(mv["fact_id"]))
            cits = rowsdict(cur, "SELECT * FROM citations WHERE fact_id=? ORDER BY citation_id", (mv["fact_id"],))
            have = sorted(c["citation_id"] for c in cits)
            if have != sorted(mv["citations_keep"] + mv["citations_detach"]):
                raise RuntimeError("citation set mismatch on fact " + str(mv["fact_id"]) + ": got " + str(have) + " expected " + str(sorted(mv["citations_keep"] + mv["citations_detach"])))
            for c in cits:
                if c["citation_id"] in mv["citations_detach"]:
                    register["citations_detached"].append(c)
                    cur.execute("DELETE FROM citations WHERE citation_id=?", (c["citation_id"],))
            cur.execute("UPDATE facts SET person_id=? WHERE fact_id=?", (mv["to"], mv["fact_id"]))
            register["facts_moved"].append({"fact": f, "from": mv["from"], "to": mv["to"]})
        # Operation 2: detach the 1950 citation from the 1920 census fact on 9964.
        for d in spec["citations_detach"]:
            f = rowdict(cur, "SELECT * FROM facts WHERE fact_id=?", (d["fact_id"],))
            if not f or f["person_id"] != d["person_id"]:
                raise RuntimeError("citation detach gate failed: fact " + str(d["fact_id"]) + " is not on " + str(d["person_id"]))
            c = rowdict(cur, "SELECT * FROM citations WHERE citation_id=?", (d["citation_id"],))
            if not c or c["fact_id"] != d["fact_id"]:
                raise RuntimeError("citation detach gate failed on citation " + str(d["citation_id"]))
            register["citations_detached"].append(c)
            cur.execute("DELETE FROM citations WHERE citation_id=?", (d["citation_id"],))
        # Operation 3: delete the six GEDCOM child_of rows on 9964 that duplicate the census
        # child_of rows about to be re-pointed. The live relationships table carries
        # UNIQUE(person_a_id, person_b_id, relationship_type), so re-pointing 28837-28842
        # onto 9964 while 2443-2453 stand would abort (and did, on the first live run).
        # Each row is recorded in full in the register, with its reason, before deletion.
        for d in spec["relationships_delete_superseded"]:
            r = rowdict(cur, "SELECT * FROM relationships WHERE id=?", (d["id"],))
            if not r or r["person_a_id"] != d["person_a_id"] or r["person_b_id"] != d["person_b_id"] or r["relationship_type"] != d["relationship_type"]:
                raise RuntimeError("superseded-delete gate failed on rel " + str(d["id"]))
            entry = dict(r)
            entry["reason"] = d["reason"]
            entry["superseded_by"] = d["superseded_by"]
            register["relationships_deleted_superseded"].append(entry)
            cur.execute("DELETE FROM relationships WHERE id=?", (d["id"],))
        # Operation 4: re-point the census child_of rows from 11663 to 9964.
        for rp in spec["relationships_repoint"]:
            r = rowdict(cur, "SELECT * FROM relationships WHERE id=?", (rp["id"],))
            if not r or r["person_a_id"] != rp["person_a_id"] or r["person_b_id"] != rp["from_b"]:
                raise RuntimeError("relationship repoint gate failed on rel " + str(rp["id"]))
            cur.execute("UPDATE relationships SET person_b_id=? WHERE id=?", (rp["to_b"], rp["id"]))
            register["relationships_repointed"].append({"before": r, "after": {"id": r["id"], "person_a_id": r["person_a_id"], "person_b_id": rp["to_b"], "relationship_type": r["relationship_type"]}})
        # Operation 5: delete the three rows, recorded in full above the delete.
        for rid in spec["relationships_delete"]:
            r = rowdict(cur, "SELECT * FROM relationships WHERE id=?", (rid,))
            if not r or (r["person_a_id"] != 11663 and r["person_b_id"] != 11663):
                raise RuntimeError("relationship delete gate failed on rel " + str(rid))
            register["relationships_deleted"].append(r)
            cur.execute("DELETE FROM relationships WHERE id=?", (rid,))
        # Operation 6: name-field fix on 9964.
        for field in ("maiden_name", "married_last_name"):
            cur.execute("UPDATE persons SET " + field + "=? WHERE person_id=?", (nfc[field][1], nfc["person_id"]))
        # Operation 7: notes, idempotent on the marker.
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
                raise RuntimeError("citation set mismatch on fact " + fid_s + ": got " + str(got) + " expected " + str(sorted(want)))
        for mv in moved:
            for cid in mv["citations_detach"]:
                if cur.execute("SELECT 1 FROM citations WHERE citation_id=?", (cid,)).fetchone():
                    raise RuntimeError("detached citation still present: " + str(cid))
        for d in spec["citations_detach"]:
            if cur.execute("SELECT 1 FROM citations WHERE citation_id=?", (d["citation_id"],)).fetchone():
                raise RuntimeError("detached citation still present: " + str(d["citation_id"]))
        photo_gate(cur, spec)
        if fingerprint(cur, 10725) != spec["fingerprints"]["10725"]:
            raise RuntimeError("untouched-profile fingerprint changed on 10725")
        prow = rowdict(cur, "SELECT maiden_name, married_last_name FROM persons WHERE person_id=?", (nfc["person_id"],))
        if (prow["maiden_name"] or "") != nfc["maiden_name"][1] or (prow["married_last_name"] or "") != nfc["married_last_name"][1]:
            raise RuntimeError("name field post-check failed on " + str(nfc["person_id"]))
        for n in spec["notes"]:
            notes_now = cur.execute("SELECT notes FROM persons WHERE person_id=?", (n["person_id"],)).fetchone()[0] or ""
            if n["marker"] not in notes_now:
                raise RuntimeError("disentangle note missing on " + str(n["person_id"]))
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
