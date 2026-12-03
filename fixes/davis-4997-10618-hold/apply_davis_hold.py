import hashlib, json, os, shutil, sqlite3, sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
SPEC_PATH = HERE / "davis_4997_10618_hold_package.json"
REGISTER_PATH = HERE / "davis_4997_10618_hold_register.json"
TABLES = ["persons", "facts", "citations", "relationships", "sources", "person_photos", "person_obituaries", "personas", "person_persona_links"]
SUBJECTS = (4997, 10618)
PERSON_FIELDS = ("name", "first_name", "middle_name", "maiden_name", "married_last_name", "suffix", "birth_info", "death_info", "dataset_source", "source_page", "evidence_level")

def db_path():
    env = os.environ.get("DAVISHOLD_DB")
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

def gate_10618_shapes(cur, spec):
    g = spec["gates_10618"]
    got_facts = fact_ids(cur, 10618)
    if got_facts != sorted(g["facts"]):
        raise RuntimeError("10618 fact set gate failed: got " + str(got_facts) + " expected " + str(sorted(g["facts"])))
    got_rels = rel_ids_touching(cur, 10618)
    if got_rels != sorted(g["relationship_rows"]):
        raise RuntimeError("10618 relationship row gate failed: got " + str(got_rels) + " expected " + str(sorted(g["relationship_rows"])))
    for p in g["photos"]:
        row = rowdict(cur, "SELECT * FROM person_photos WHERE id=?", (p["row_id"],))
        if not row or row["person_id"] != p["person_id"] or row["photo_id"] != p["photo_id"] or row["is_primary"] != p["is_primary"]:
            raise RuntimeError("10618 photo gate failed on person_photos row " + str(p["row_id"]) + ": " + json.dumps(row))
    links = rowsdict(cur, "SELECT * FROM person_persona_links WHERE person_id=? ORDER BY link_id", (10618,))
    got_links = sorted(l["link_id"] for l in links)
    if got_links != sorted(g["persona_links"]):
        raise RuntimeError("10618 persona link gate failed: got link ids " + str(got_links) + " expected " + str(sorted(g["persona_links"])))
    for l in links:
        if l["persona_id"] != l["link_id"] or l["status"] != "accepted":
            raise RuntimeError("10618 persona link gate failed on link " + str(l["link_id"]) + ": " + json.dumps(l))

def gate_bystanders(cur, spec):
    for pid_s, fp in spec["fingerprints"].items():
        pid = int(pid_s)
        if pid == 4997:
            continue  # gated separately, with its own message
        if not cur.execute("SELECT 1 FROM persons WHERE person_id=?", (pid,)).fetchone():
            raise RuntimeError("bystander person missing: " + str(pid))
        if fingerprint(cur, pid) != fp:
            raise RuntimeError("bystander fingerprint mismatch on profile " + str(pid))
    for pid_s, want in spec["bystander_fact_sets"].items():
        got = fact_ids(cur, int(pid_s))
        if got != sorted(want):
            raise RuntimeError("bystander fact set gate failed on " + pid_s + ": got " + str(got) + " expected " + str(sorted(want)))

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
    if pre == spec["post"] and all(present.values()):
        print("ALREADY APPLIED: post-state counts match and the probable-duplicate hold note is present on both 4997 and 10618. Nothing done.")
        return 0
    if pre != spec["baseline"]:
        print("ABORT: baseline mismatch. got " + json.dumps(pre) + " expected " + json.dumps(spec["baseline"]))
        return 1
    if any(present.values()):
        print("ABORT: inconsistent state: the hold marker is present on " + str([p for p in SUBJECTS if present[p]]) + " but not on both profiles, at baseline counts. Nothing done.")
        return 1
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    backup = db.with_name(db.name + ".backup-" + stamp)
    shutil.copyfile(str(db), str(backup))
    print("backup: " + str(backup))
    applied_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    register = {"package": spec["package"], "applied_at": applied_at, "backup": str(backup), "pre_counts": pre, "notes_appended": {}}
    try:
        cur.execute("BEGIN IMMEDIATE")
        # Fingerprint gate: 4997 (armed from the 2026-12-02 cluster audit; untouched since).
        if not cur.execute("SELECT 1 FROM persons WHERE person_id=?", (4997,)).fetchone():
            raise RuntimeError("person missing: profile 4997")
        fp4997 = fingerprint(cur, 4997)
        if fp4997 != spec["fingerprints"]["4997"]:
            raise RuntimeError("fingerprint mismatch on profile 4997: got " + fp4997 + " expected " + spec["fingerprints"]["4997"])
        # Person-row gates on both subjects (every field except notes).
        gate_person_row(cur, spec, 4997)
        gate_person_row(cur, spec, 10618)
        # 10618 shape gates: its audit fingerprint is stale after the disentangle,
        # so it gates on the exact id sets the disentangle's after-state established.
        gate_10618_shapes(cur, spec)
        gate_bystanders(cur, spec)
        # 10618's current fingerprint, computed for the record (printed, not gated).
        fp10618 = fingerprint(cur, 10618)
        register["fingerprint_10618_current"] = fp10618
        register["fingerprint_4997"] = fp4997
        # The only writes: append the hold note to each subject's notes,
        # following the disentangle package's separator convention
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
        # Post gates, still inside the transaction.
        post = counts(cur)
        if post != spec["post"]:
            raise RuntimeError("post counts mismatch: got " + json.dumps(post) + " expected " + json.dumps(spec["post"]))
        for pid in SUBJECTS:
            gate_person_row(cur, spec, pid)
            if markers[pid] not in (notes_of(cur, pid) or ""):
                raise RuntimeError("hold note missing on " + str(pid) + " after append")
        if fingerprint(cur, 4997) != spec["fingerprints"]["4997"]:
            raise RuntimeError("4997 fingerprint changed (facts/citations must be untouched)")
        gate_10618_shapes(cur, spec)
        gate_bystanders(cur, spec)
        if fingerprint(cur, 10618) != fp10618:
            raise RuntimeError("10618 fingerprint changed (facts/citations must be untouched)")
        register["post_counts"] = post
        cur.execute("COMMIT")
    except Exception as e:
        cur.execute("ROLLBACK")
        print("ABORT: " + str(e) + " (transaction rolled back; DB unchanged apart from the backup file)")
        return 1
    REGISTER_PATH.write_text(json.dumps(register, indent=1, sort_keys=True))
    print("APPLIED. probable-duplicate hold notes appended to 4997 and 10618. 10618 current fingerprint: " + fp10618 + ". post counts: " + json.dumps(post))
    print("register: " + str(REGISTER_PATH))
    return 0

if __name__ == "__main__":
    sys.exit(main())
