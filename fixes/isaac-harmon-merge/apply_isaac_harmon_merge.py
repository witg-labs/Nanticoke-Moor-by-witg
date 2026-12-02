import hashlib, json, os, shutil, sqlite3, sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
SPEC_PATH = HERE / "isaac_harmon_merge_package.json"
REGISTER_PATH = HERE / "isaac_harmon_merge_register.json"
TABLES = ["persons", "facts", "citations", "relationships", "sources", "person_photos", "person_obituaries", "personas", "person_persona_links"]

def db_path():
    env = os.environ.get("ISAAC_DB")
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
    losers = [m["loser"] for m in spec["merges"]]
    losers_present = [l for l in losers if cur.execute("SELECT 1 FROM persons WHERE person_id=?", (l,)).fetchone()]
    if pre == spec["post"] and not losers_present:
        print("ALREADY APPLIED: post-state counts match and losers are absent. Nothing done.")
        return 0
    if pre != spec["baseline"]:
        print("ABORT: baseline mismatch. got " + json.dumps(pre) + " expected " + json.dumps(spec["baseline"]))
        return 1
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    backup = db.with_name(db.name + ".backup-" + stamp)
    shutil.copyfile(str(db), str(backup))
    print("backup: " + str(backup))
    register = {"package": spec["package"], "applied_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "backup": str(backup), "pre_counts": pre, "merges": [], "gated_unchanged": []}
    try:
        cur.execute("BEGIN IMMEDIATE")
        unchanged_snapshots = []
        for u in spec.get("gated_unchanged", []):
            pid = u["person_id"]
            urow = rowdict(cur, "SELECT * FROM persons WHERE person_id=?", (pid,))
            if not urow:
                raise RuntimeError("gated unchanged person missing: " + str(pid))
            if fingerprint(cur, pid) != u["fingerprint"]:
                raise RuntimeError("gated unchanged fingerprint mismatch on " + str(pid))
            unchanged_snapshots.append((u, urow))
        for m in spec["merges"]:
            surv, loser = m["survivor"], m["loser"]
            entry = {"survivor": surv, "loser": loser, "facts_moved": [], "facts_deleted": [], "citations_deleted": [], "relationships_repointed": [], "relationships_deleted": [], "persona_links_repointed": [], "person_photos_deleted": [], "name_field_changes": {}}
            srow = rowdict(cur, "SELECT * FROM persons WHERE person_id=?", (surv,))
            lrow = rowdict(cur, "SELECT * FROM persons WHERE person_id=?", (loser,))
            if not srow or not lrow:
                raise RuntimeError("person missing: survivor " + str(surv) + " or loser " + str(loser))
            if fingerprint(cur, surv) != m["survivor_fingerprint"]:
                raise RuntimeError("survivor fingerprint mismatch on " + str(surv))
            if fingerprint(cur, loser) != m["loser_fingerprint"]:
                raise RuntimeError("loser fingerprint mismatch on " + str(loser))
            gate = m["survivor_notes_gate"]
            snotes = srow.get("notes") or ""
            if gate == "empty":
                if snotes.strip() != "":
                    raise RuntimeError("survivor notes gate failed on " + str(surv) + ": expected empty notes")
            elif not snotes.startswith(gate):
                raise RuntimeError("survivor notes gate failed on " + str(surv))
            for field, pair in m["name_field_changes"].items():
                if (srow.get(field) or "") != pair[0]:
                    raise RuntimeError("name field gate failed: " + field + " on " + str(surv) + " is " + repr(srow.get(field)) + ", expected " + repr(pair[0]))
                entry["name_field_changes"][field] = {"from": pair[0], "to": pair[1]}
            del_cit_ids = []
            for fid in m["facts_delete"]:
                f = rowdict(cur, "SELECT * FROM facts WHERE fact_id=?", (fid,))
                if not f or f["person_id"] != loser:
                    raise RuntimeError("fact_delete gate failed on fact " + str(fid))
                cits = rowsdict(cur, "SELECT * FROM citations WHERE fact_id=? ORDER BY citation_id", (fid,))
                entry["facts_deleted"].append(f)
                entry["citations_deleted"].extend(cits)
                del_cit_ids.extend(c["citation_id"] for c in cits)
            if sorted(del_cit_ids) != sorted(m["citations_delete"]):
                raise RuntimeError("citation set mismatch on loser " + str(loser) + ": facts carry " + str(sorted(del_cit_ids)) + ", spec says " + str(sorted(m["citations_delete"])))
            for fid in m["facts_move"]:
                f = rowdict(cur, "SELECT * FROM facts WHERE fact_id=?", (fid,))
                if not f or f["person_id"] != loser:
                    raise RuntimeError("fact_move gate failed on fact " + str(fid))
                entry["facts_moved"].append(f)
            for rid in m["relationships_repoint"]:
                r = rowdict(cur, "SELECT * FROM relationships WHERE id=?", (rid,))
                if not r or (r["person_a_id"] != loser and r["person_b_id"] != loser):
                    raise RuntimeError("relationship repoint gate failed on rel " + str(rid))
                entry["relationships_repointed"].append({"before": r})
            for rid in m["relationships_delete"]:
                r = rowdict(cur, "SELECT * FROM relationships WHERE id=?", (rid,))
                if not r or (r["person_a_id"] != loser and r["person_b_id"] != loser):
                    raise RuntimeError("relationship delete gate failed on rel " + str(rid))
                entry["relationships_deleted"].append(r)
            for lid in m["persona_links_repoint"]:
                l = rowdict(cur, "SELECT * FROM person_persona_links WHERE link_id=?", (lid,))
                if not l or l["person_id"] != loser:
                    raise RuntimeError("persona link gate failed on link " + str(lid))
                clash = cur.execute("SELECT COUNT(*) FROM person_persona_links WHERE persona_id=? AND person_id=?", (l["persona_id"], surv)).fetchone()[0]
                if clash:
                    raise RuntimeError("persona link collision: persona " + str(l["persona_id"]) + " already linked to survivor " + str(surv))
                entry["persona_links_repointed"].append(l)
            for phid in m.get("person_photos_delete", []):
                ph = rowdict(cur, "SELECT * FROM person_photos WHERE id=?", (phid,))
                if not ph or ph["person_id"] != loser:
                    raise RuntimeError("person_photos delete gate failed on row " + str(phid))
                entry["person_photos_deleted"].append(ph)
            for tbl in ("unified_photo_catalog", "photo_catalog"):
                n_primary = cur.execute("SELECT COUNT(*) FROM " + tbl + " WHERE primary_person_id=?", (loser,)).fetchone()[0]
                if n_primary != 0:
                    raise RuntimeError("loser " + str(loser) + " is primary_person_id on " + str(n_primary) + " rows in " + tbl)
            for fid in m["facts_move"]:
                cur.execute("UPDATE facts SET person_id=? WHERE fact_id=?", (surv, fid))
            for cid in del_cit_ids:
                cur.execute("DELETE FROM citations WHERE citation_id=?", (cid,))
            for fid in m["facts_delete"]:
                cur.execute("DELETE FROM facts WHERE fact_id=?", (fid,))
            for item in entry["relationships_repointed"]:
                r = item["before"]
                na = surv if r["person_a_id"] == loser else r["person_a_id"]
                nb = surv if r["person_b_id"] == loser else r["person_b_id"]
                cur.execute("UPDATE relationships SET person_a_id=?, person_b_id=? WHERE id=?", (na, nb, r["id"]))
                item["after"] = {"id": r["id"], "person_a_id": na, "person_b_id": nb, "relationship_type": r["relationship_type"]}
            for r in entry["relationships_deleted"]:
                cur.execute("DELETE FROM relationships WHERE id=?", (r["id"],))
            for l in entry["persona_links_repointed"]:
                cur.execute("UPDATE person_persona_links SET person_id=? WHERE link_id=?", (surv, l["link_id"]))
            for ph in entry["person_photos_deleted"]:
                cur.execute("DELETE FROM person_photos WHERE id=?", (ph["id"],))
            entry["loser_person_row"] = lrow
            cur.execute("DELETE FROM persons WHERE person_id=?", (loser,))
            for field, pair in m["name_field_changes"].items():
                cur.execute("UPDATE persons SET " + field + "=? WHERE person_id=?", (pair[1], surv))
            if m["note_marker"] not in snotes:
                new_notes = (snotes + m["note"]) if snotes.strip() else m["note"].strip()
                cur.execute("UPDATE persons SET notes=? WHERE person_id=?", (new_notes, surv))
            register["merges"].append(entry)
        post = counts(cur)
        if post != spec["post"]:
            raise RuntimeError("post counts mismatch: got " + json.dumps(post) + " expected " + json.dumps(spec["post"]))
        for m in spec["merges"]:
            surv, loser = m["survivor"], m["loser"]
            if cur.execute("SELECT 1 FROM persons WHERE person_id=?", (loser,)).fetchone():
                raise RuntimeError("loser still present: " + str(loser))
            dangling = [("SELECT COUNT(*) FROM facts WHERE person_id=?", (loser,)),
                        ("SELECT COUNT(*) FROM relationships WHERE person_a_id=? OR person_b_id=?", (loser, loser)),
                        ("SELECT COUNT(*) FROM person_photos WHERE person_id=?", (loser,)),
                        ("SELECT COUNT(*) FROM person_obituaries WHERE person_id=?", (loser,)),
                        ("SELECT COUNT(*) FROM person_persona_links WHERE person_id=?", (loser,)),
                        ("SELECT COUNT(*) FROM unified_photo_catalog WHERE primary_person_id=?", (loser,)),
                        ("SELECT COUNT(*) FROM photo_catalog WHERE primary_person_id=?", (loser,))]
            for sql, args in dangling:
                if cur.execute(sql, args).fetchone()[0] != 0:
                    raise RuntimeError("dangling reference to loser " + str(loser) + " via: " + sql)
            got_facts = sorted(r[0] for r in cur.execute("SELECT fact_id FROM facts WHERE person_id=?", (surv,)))
            if got_facts != sorted(m["survivor_facts_after"]):
                raise RuntimeError("survivor fact set mismatch on " + str(surv) + ": " + str(got_facts))
            n_rel = cur.execute("SELECT COUNT(*) FROM relationships WHERE person_a_id=? OR person_b_id=?", (surv, surv)).fetchone()[0]
            if n_rel != m["survivor_relationship_rows_after"]:
                raise RuntimeError("survivor relationship count mismatch on " + str(surv) + ": " + str(n_rel))
            n_link = cur.execute("SELECT COUNT(*) FROM person_persona_links WHERE person_id=?", (surv,)).fetchone()[0]
            if n_link != m["survivor_persona_links_after"]:
                raise RuntimeError("survivor persona link count mismatch on " + str(surv) + ": " + str(n_link))
            dup = cur.execute("SELECT COUNT(*) FROM (SELECT 1 FROM relationships WHERE person_a_id=? OR person_b_id=? GROUP BY person_a_id, person_b_id, relationship_type HAVING COUNT(*) > 1)", (surv, surv)).fetchone()[0]
            if dup:
                raise RuntimeError("duplicate relationship tuples remain around survivor " + str(surv))
            notes_now = cur.execute("SELECT notes FROM persons WHERE person_id=?", (surv,)).fetchone()[0] or ""
            if m["note_marker"] not in notes_now:
                raise RuntimeError("merge note missing on survivor " + str(surv))
            name_now = rowdict(cur, "SELECT name, middle_name FROM persons WHERE person_id=?", (surv,))
            for field, pair in m["name_field_changes"].items():
                if (name_now.get(field) or "") != pair[1]:
                    raise RuntimeError("name field post-check failed: " + field + " on " + str(surv))
        for u, urow in unchanged_snapshots:
            pid = u["person_id"]
            if fingerprint(cur, pid) != u["fingerprint"]:
                raise RuntimeError("gated unchanged fingerprint changed on " + str(pid))
            urow_now = rowdict(cur, "SELECT * FROM persons WHERE person_id=?", (pid,))
            if urow_now != urow:
                raise RuntimeError("gated unchanged person row changed on " + str(pid))
            n_facts = cur.execute("SELECT COUNT(*) FROM facts WHERE person_id=?", (pid,)).fetchone()[0]
            if n_facts != u["facts_after"]:
                raise RuntimeError("gated unchanged fact count mismatch on " + str(pid) + ": " + str(n_facts))
            n_rel = cur.execute("SELECT COUNT(*) FROM relationships WHERE person_a_id=? OR person_b_id=?", (pid, pid)).fetchone()[0]
            if n_rel != u["relationship_rows_after"]:
                raise RuntimeError("gated unchanged relationship count mismatch on " + str(pid) + ": " + str(n_rel))
            n_link = cur.execute("SELECT COUNT(*) FROM person_persona_links WHERE person_id=?", (pid,)).fetchone()[0]
            if n_link != u["persona_links_after"]:
                raise RuntimeError("gated unchanged persona link count mismatch on " + str(pid) + ": " + str(n_link))
            register["gated_unchanged"].append({"person_id": pid, "fingerprint": u["fingerprint"], "person_row": urow})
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
