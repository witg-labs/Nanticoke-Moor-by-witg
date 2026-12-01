import json, re, sqlite3, sys
from collections import defaultdict

DB = "preservation_output/genealogy_preservation.db"
con = sqlite3.connect("file:" + DB + "?mode=ro", uri=True)
con.row_factory = sqlite3.Row
cur = con.cursor()
YEAR = re.compile(r"\b(1[6-9]\d\d|20\d\d)\b")

def year_of(s):
    if not s:
        return None
    m = YEAR.search(str(s))
    return int(m.group(1)) if m else None

def q(sql, args=()):
    return cur.execute(sql, args).fetchall()

def section(n, title):
    print("== SECTION " + str(n) + ": " + title + " ==", flush=True)

section(0, "BASELINE (report-only)")
for label, sql, exp in [
    ("persons", "SELECT COUNT(*) c FROM persons", 3830),
    ("facts", "SELECT COUNT(*) c FROM facts", 25942),
    ("citations", "SELECT COUNT(*) c FROM citations", 35542),
    ("relationships", "SELECT COUNT(*) c FROM relationships", 3943),
    ("sources", "SELECT COUNT(*) c FROM sources", 2714),
    ("person_photos", "SELECT COUNT(*) c FROM person_photos", 3214),
    ("personas", "SELECT COUNT(*) c FROM personas", 23458),
    ("person_persona_links", "SELECT COUNT(*) c FROM person_persona_links", 23458),
]:
    got = q(sql)[0]["c"]
    print(label + ": got " + str(got) + ", expected " + str(exp) + " [" + ("OK" if got == exp else "DIFFERS") + "]", flush=True)
print("NULL join keys: citations.source_id IS NULL = " + str(q("SELECT COUNT(*) c FROM citations WHERE source_id IS NULL")[0]["c"]) + " | facts.person_id IS NULL = " + str(q("SELECT COUNT(*) c FROM facts WHERE person_id IS NULL")[0]["c"]) + " | relationships with a NULL endpoint = " + str(q("SELECT COUNT(*) c FROM relationships WHERE person_a_id IS NULL OR person_b_id IS NULL")[0]["c"]), flush=True)
tables = [r["name"] for r in q("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
print("tables (" + str(len(tables)) + "): " + ", ".join(tables), flush=True)

section(1, "EVIDENCE LEVELS")
for r in q("SELECT evidence_level, COUNT(*) c FROM persons GROUP BY evidence_level ORDER BY evidence_level"):
    print("evidence_level " + str(r["evidence_level"]) + ": " + str(r["c"]) + " profiles", flush=True)
cited = set(r["person_id"] for r in q("SELECT DISTINCT f.person_id FROM facts f JOIN citations c ON c.fact_id = f.fact_id"))
allp = q("SELECT person_id, name, evidence_level, birth_info, death_info FROM persons ORDER BY person_id")
zero = [p for p in allp if p["person_id"] not in cited]
print("profiles with zero citations: " + str(len(zero)), flush=True)
zl = defaultdict(int)
for p in zero:
    zl[p["evidence_level"]] += 1
print("zero-citation profiles by evidence_level: " + json.dumps(dict(zl)), flush=True)
for p in zero:
    print("zero-citation: " + str(p["person_id"]) + " | " + str(p["name"]) + " | level " + str(p["evidence_level"]), flush=True)

section(2, "QUOTELESS CITATIONS")
total_cit = q("SELECT COUNT(*) c FROM citations")[0]["c"]
null_t = q("SELECT COUNT(*) c FROM citations WHERE evidence_text IS NULL")[0]["c"]
empty_t = q("SELECT COUNT(*) c FROM citations WHERE evidence_text IS NOT NULL AND TRIM(evidence_text) = ''")[0]["c"]
print("citations total " + str(total_cit) + " | evidence_text NULL " + str(null_t) + " | empty string " + str(empty_t) + " | quoteless combined " + str(null_t + empty_t) + " (" + str(round(100.0 * (null_t + empty_t) / total_cit, 1)) + "%)", flush=True)
for r in q("SELECT c.source_id, s.title, COUNT(*) n FROM citations c LEFT JOIN sources s ON s.source_id = c.source_id WHERE c.evidence_text IS NULL OR TRIM(c.evidence_text) = '' GROUP BY c.source_id ORDER BY n DESC LIMIT 10"):
    print("quoteless by source: " + str(r["source_id"]) + " | " + str(r["title"]) + " | " + str(r["n"]), flush=True)

section(3, "TRANSCRIPTION AND OBITUARY SCHEMA DISCOVERY")
for t in tables:
    if "transcri" in t or "obituar" in t:
        cols = [r["name"] for r in q("PRAGMA table_info(" + t + ")")]
        n = q("SELECT COUNT(*) c FROM " + t)[0]["c"]
        print("table " + t + ": " + str(n) + " rows | columns: " + ", ".join(cols), flush=True)
        for cname in cols:
            if "status" in cname or "verif" in cname:
                for r in q("SELECT " + cname + " v, COUNT(*) n FROM " + t + " GROUP BY " + cname + " ORDER BY n DESC LIMIT 10"):
                    print("  " + t + "." + cname + " = " + str(r["v"]) + ": " + str(r["n"]), flush=True)
        if "person_id" in cols:
            un = q("SELECT COUNT(*) c FROM " + t + " WHERE person_id IS NULL")[0]["c"]
            print("  " + t + " rows with person_id NULL (unlinked): " + str(un) + " of " + str(n), flush=True)
if "obituaries" in tables and "person_obituaries" in tables:
    tot = q("SELECT COUNT(*) c FROM obituaries")[0]["c"]
    unl = q("SELECT COUNT(*) c FROM obituaries o WHERE NOT EXISTS (SELECT 1 FROM person_obituaries po WHERE po.obituary_id = o.id)")[0]["c"]
    print("obituaries table: " + str(tot) + " total | with no person_obituaries link: " + str(unl), flush=True)

section("3B", "TRANSCRIPTION STORE HUNT")
for t in ["document_records", "media_assets", "pages", "photo_catalog", "unified_photo_catalog"]:
    if t in tables:
        cols = [r["name"] for r in q("PRAGMA table_info(" + t + ")")]
        n = q("SELECT COUNT(*) c FROM " + t)[0]["c"]
        print("table " + t + ": " + str(n) + " rows | columns: " + ", ".join(cols), flush=True)
        for cname in cols:
            if "transcri" in cname:
                nn = q("SELECT COUNT(*) c FROM " + t + " WHERE " + cname + " IS NOT NULL AND TRIM(" + cname + ") != ''")[0]["c"]
                print("  " + t + "." + cname + " non-empty: " + str(nn) + " of " + str(n), flush=True)
            elif "status" in cname or "verif" in cname:
                for r in q("SELECT " + cname + " v, COUNT(*) n FROM " + t + " GROUP BY " + cname + " ORDER BY n DESC LIMIT 10"):
                    print("  " + t + "." + cname + " = " + str(r["v"])[:60] + ": " + str(r["n"]), flush=True)
        for link in ["person_id", "primary_person_id"]:
            if link in cols:
                un = q("SELECT COUNT(*) c FROM " + t + " WHERE " + link + " IS NULL")[0]["c"]
                print("  " + t + " rows with " + link + " NULL: " + str(un) + " of " + str(n), flush=True)

section(4, "DOCUMENT AND PHOTO CATALOG COUNTS")
for t in ["unified_photo_catalog", "photo_catalog"]:
    if t in tables:
        cols = [r["name"] for r in q("PRAGMA table_info(" + t + ")")]
        print(t + " columns: " + ", ".join(cols), flush=True)
        print(t + " rows: " + str(q("SELECT COUNT(*) c FROM " + t)[0]["c"]), flush=True)
        for dim in ["category", "asset_type", "document_type"]:
            if dim in cols:
                for r in q("SELECT " + dim + " v, COUNT(*) n FROM " + t + " GROUP BY " + dim + " ORDER BY n DESC LIMIT 15"):
                    print("  " + t + " by " + dim + ": " + str(r["v"]) + " = " + str(r["n"]), flush=True)
upc = [dict(r) for r in q("SELECT * FROM unified_photo_catalog")] if "unified_photo_catalog" in tables else []
def pick(row, cands):
    for c in cands:
        if c in row and row[c]:
            return str(row[c])
    return ""
photopages = []
for row in upc:
    fn = pick(row, ["normalized_filename", "original_filename", "local_image_path"])
    base = fn.replace("\\", "/").split("/")[-1]
    if re.match(r"(?i)photo\d+", base):
        photopages.append((row.get("photo_id"), base, pick(row, ["category"]), pick(row, ["document_type"])))
print("photoNN-type files in unified catalog: " + str(len(photopages)), flush=True)
for p in photopages:
    print("photopage: " + str(p[0]) + " | " + p[1] + " | category " + p[2] + " | document_type " + p[3], flush=True)
try:
    with open("frontend/public/api/stats.json", encoding="utf-8") as f:
        stats = json.load(f)
    print("stats.json scalars: " + json.dumps({k: v for k, v in stats.items() if not isinstance(v, (dict, list))}), flush=True)
except Exception as ex:
    print("stats.json read error: " + str(ex), flush=True)

section(5, "DATE LOGIC, RECOMPUTED")
facts = q("SELECT person_id, fact_type, date_string FROM facts")
fy = defaultdict(lambda: {"birth": None, "death": None, "burial": None, "marriages": []})
for f in facts:
    y = year_of(f["date_string"])
    if y is None:
        continue
    ft = (f["fact_type"] or "").lower()
    d = fy[f["person_id"]]
    if ft == "birth":
        d["birth"] = y if d["birth"] is None else min(d["birth"], y)
    elif ft == "death":
        d["death"] = y if d["death"] is None else min(d["death"], y)
    elif ft == "burial":
        d["burial"] = y if d["burial"] is None else min(d["burial"], y)
    elif ft == "marriage":
        d["marriages"].append(y)
parents = defaultdict(set)
for r in q("SELECT person_a_id, person_b_id, relationship_type FROM relationships"):
    if r["relationship_type"] == "child_of":
        parents[r["person_a_id"]].add(r["person_b_id"])
    elif r["relationship_type"] == "parent_of":
        parents[r["person_b_id"]].add(r["person_a_id"])
cls = defaultdict(lambda: {"flags": 0, "profiles": set()})
def hit(name, *pids):
    cls[name]["flags"] += 1
    for p in pids:
        cls[name]["profiles"].add(p)
for pid, d in fy.items():
    b, de, bu = d["birth"], d["death"], d["burial"]
    if b is not None and de is not None:
        if de < b:
            hit("death_before_birth", pid)
        if de - b > 105:
            hit("lifespan_over_105", pid)
    if bu is not None and de is not None and bu < de:
        hit("burial_before_death", pid)
    for my in d["marriages"]:
        if b is not None and my - b < 12:
            hit("marriage_before_age_12", pid)
        if de is not None and my > de:
            hit("marriage_after_death", pid)
for child, pars in parents.items():
    cb = fy.get(child, {}).get("birth")
    if cb is None:
        continue
    for par in pars:
        pd = fy.get(par, {})
        pb, pde = pd.get("birth"), pd.get("death")
        if pb is not None and cb - pb < 12:
            hit("child_born_before_parent_age_12", child, par)
        if pde is not None and cb > pde:
            hit("child_born_after_parent_death", child, par)
            if cb == pde + 1:
                hit("child_born_year_after_parent_death", child, par)
tot_flags = 0
tot_prof = set()
for name in sorted(cls):
    tot_flags += cls[name]["flags"]
    tot_prof |= cls[name]["profiles"]
    print("class " + name + ": " + str(cls[name]["flags"]) + " flags, " + str(len(cls[name]["profiles"])) + " profiles", flush=True)
print("date-logic total: " + str(tot_flags) + " flags, " + str(len(tot_prof)) + " distinct profiles", flush=True)
prow = {p["person_id"]: p for p in allp}
worst = []
for p in allp:
    by, dy = year_of(p["birth_info"]), year_of(p["death_info"])
    if by is not None and dy is not None:
        if dy < by:
            worst.append((p["person_id"], p["name"], by, dy, "birth-after-death"))
        elif dy - by > 110:
            worst.append((p["person_id"], p["name"], by, dy, "lifespan " + str(dy - by)))
print("person-row check: " + str(len(worst)) + " profiles with birth-after-death or lifespan over 110 on the person row", flush=True)
for w in sorted(worst, key=lambda x: (x[3] - x[2]), reverse=True)[:15]:
    print("person-row: " + str(w[0]) + " | " + str(w[1]) + " | b " + str(w[2]) + " d " + str(w[3]) + " | " + w[4], flush=True)

section(6, "MEDIA DUPLICATES")
print("unified catalog rows: " + str(len(upc)), flush=True)
byhash = defaultdict(int)
nullhash = 0
for row in upc:
    h = row.get("sha256_hash")
    if h:
        byhash[h] += 1
    else:
        nullhash += 1
groups = {h: c for h, c in byhash.items() if c > 1}
print("sha256 NULL rows: " + str(nullhash) + " | duplicate groups: " + str(len(groups)) + " | files in duplicate groups: " + str(sum(groups.values())) + " | extra copies: " + str(sum(c - 1 for c in groups.values())), flush=True)
for h, c in sorted(groups.items(), key=lambda kv: kv[1], reverse=True)[:5]:
    print("dup group: sha " + str(h)[:16] + " x" + str(c), flush=True)

section(7, "PHOTO-TO-PERSON ALLOCATION")
def toks(s):
    return set(t for t in re.split(r"[^a-z]+", (s or "").lower()) if len(t) >= 3)
pnames = {p["person_id"]: p["name"] for p in allp}
cat_by_photo = {}
for row in upc:
    cat_by_photo[row.get("photo_id") or row.get("id")] = row
strong, weak, checked, skipped = [], [], 0, 0
for pp in q("SELECT person_id, photo_id FROM person_photos"):
    crow = cat_by_photo.get(pp["photo_id"])
    if crow is None:
        continue
    subj = pick(crow, ["subject_names", "title_or_caption", "title"])
    if not subj:
        skipped += 1
        continue
    checked += 1
    st = toks(subj)
    nt = toks(pnames.get(pp["person_id"], ""))
    first = (pnames.get(pp["person_id"], "").split(" ")[0]).lower()
    inter = st & nt
    if not inter:
        strong.append((pp["photo_id"], subj, pp["person_id"], pnames.get(pp["person_id"])))
    elif inter == {first} or (len(first) >= 3 and inter <= {first}):
        weak.append((pp["photo_id"], subj, pp["person_id"], pnames.get(pp["person_id"])))
print("allocations checked " + str(checked) + " | skipped (no subject text) " + str(skipped) + " | strong mismatch (zero name overlap) " + str(len(strong)) + " | weak mismatch (first name only) " + str(len(weak)), flush=True)
for s in strong[:10]:
    print("strong: photo " + str(s[0]) + " | subjects '" + str(s[1])[:80] + "' | on profile " + str(s[2]) + " " + str(s[3]), flush=True)
for s in weak[:10]:
    print("weak: photo " + str(s[0]) + " | subjects '" + str(s[1])[:80] + "' | on profile " + str(s[2]) + " " + str(s[3]), flush=True)

section(8, "NAME ARTIFACTS")
for label, pat in [("name contains 'child'", "%child%"), ("name contains 'hjr'", "%hjr%"), ("name contains 'Conselor'", "%Conselor%"), ("name contains 'Counselor'", "%Counselor%"), ("name ends ' Jr'", "% Jr"), ("name ends ' Sr'", "% Sr")]:
    rows = q("SELECT person_id, name FROM persons WHERE lower(name) LIKE ? ORDER BY person_id LIMIT 30", (pat.lower(),))
    n = q("SELECT COUNT(*) c FROM persons WHERE lower(name) LIKE ?", (pat.lower(),))[0]["c"]
    print(label + ": " + str(n), flush=True)
    for r in rows:
        print("  artifact: " + str(r["person_id"]) + " | " + str(r["name"]), flush=True)

section(9, "FILENAME COLLISIONS")
def collisions(values):
    g = defaultdict(set)
    for v in values:
        if v:
            g[str(v).lower()].add(str(v))
    return {k: v for k, v in g.items() if len(v) > 1}
cat_files = [pick(r, ["normalized_filename"]) for r in upc] + [pick(r, ["local_image_path"]) for r in upc]
cc = collisions(cat_files)
print("catalog filename case-insensitive collisions: " + str(len(cc)), flush=True)
for k in sorted(cc)[:20]:
    print("  collision: " + " | ".join(sorted(cc[k])), flush=True)
src = q("SELECT source_id, title, url FROM sources")
sc = collisions([r["url"] for r in src if r["url"]])
print("source url case-insensitive collisions: " + str(len(sc)), flush=True)
for k in sorted(sc)[:20]:
    print("  collision: " + " | ".join(sorted(sc[k])), flush=True)
for r in src:
    if r["url"] and "probate" in r["url"].lower():
        print("probate source: " + str(r["source_id"]) + " | " + str(r["title"]) + " | " + str(r["url"]), flush=True)

section(10, "DIAGRAMS FILED AS PORTRAITS")
kw = re.compile(r"(?i)genealog|pedigree|family tree|diagram|ancestry chart")
hits = []
if "photo_catalog" in tables:
    pc = [dict(r) for r in q("SELECT * FROM photo_catalog")]
    for row in pc:
        cat = pick(row, ["category"])
        text = pick(row, ["title_or_caption", "title", "caption"]) + " " + pick(row, ["local_image_path", "normalized_filename"])
        if cat == "people" and kw.search(text):
            hits.append((row.get("photo_id") or row.get("id"), pick(row, ["title_or_caption", "title"]), pick(row, ["local_image_path"])))
print("people-category rows matching diagram keywords: " + str(len(hits)), flush=True)
for h in hits[:30]:
    print("diagram candidate: photo " + str(h[0]) + " | " + str(h[1])[:100] + " | " + str(h[2]), flush=True)
print("AUDIT COMPLETE", flush=True)
