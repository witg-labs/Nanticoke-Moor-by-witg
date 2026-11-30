# Tinnie/Biggie Correction — SPEC

Family Archive correction package for profiles 10097 (Douglas
Thompson (Tinnie)) and 10098 (Donnell Thompson (Biggie)), sons of
Samuel Thompson Jr (8169) and Annabelle Thompson (8212). Both men
are LIVING twins (Jequan's statement, 2026-11-29: "Biggie and
tinnie are listed as buried. They are alive and twins."). Built
2026-11-30, armed from the package's own PC audit
(`audit_tinnie_biggie.py`, run 2026-11-30 against the live DB).

## Where this package lives

Built in a plain folder,
`~/workspace/family-archive/tinnie-build/fixes/tinnie-biggie-correction/`.
On the PC the folder goes to `fixes/tinnie-biggie-correction/` on
branch `fix/tinnie-biggie-correction` as usual.

## Files

- `tinnie_biggie_package.json` — the spec the apply executes.
- `apply_tinnie_biggie_package.py` — backup-first (already-applied
  is checked BEFORE the backup is written, so a same-second re-run
  cannot false-abort), gated, single transaction, idempotent,
  stop-on-surprise. After commit it re-runs the repo export (both
  candidate paths, repo root and `pipeline/export/`) and checks the
  aggregate export.
- `harness_tinnie_biggie.py` — mock at live counts with the real
  constraints (persons.name UNIQUE, facts.fact_type NOT NULL,
  fact_quality_flags.fact_id PRIMARY KEY, person_photos.is_primary
  NOT NULL). 20/20 checks pass, including a stop-on-surprise run.
  Never named `test_*.py`.
- `audit_tinnie_biggie.py` — read-only, two-cursor. Dumps both
  profiles in full with stored relationship row ids, their father
  8169 for context, name searches, and the six gated counts.
- `unassigned_evidence_register.json` — template; the apply writes
  the real register (full detached rows) at run time.

## Arming state (live, from the PC audit 2026-11-30)

persons 3831 (max 12048), facts 25955 (max 28393), citations 35563
(max 37890), relationships 3945, sources 2712, person_photos 3215.
Fact sets, citation ids, the exact current notes strings, and the
stored child_of row ids (3070, 3071 for 10097; 3068, 3069 for
10098) are all armed from that audit, which read the live DB rows
directly (not the export).

## What the package does

### Detach 7 facts to the register (9 citations ride with them)

From 10097 (Douglas): 25822 Burial (Find a Grave #31896956, a man
who died 5 May 1997 aged 71), 25823 Census (1930 fact carrying 1930
and 1950 schedule boilerplate), 25824 Social Security Application
(dated 1925 — before this man's father was born), 25825 Marriage
(undated boilerplate).

From 10098 (Donnell): 25826 Burial (Find a Grave #22932360,
"b-thompson", 24 Jun 1864), 25827 Census (1800 fact carrying 1800
and 1860 schedule boilerplate), 25828 Marriage (undated
boilerplate).

Rationale (prevention rule): every citation on these facts is
name-match boilerplate for another Tinnie Thompson or an earlier
B. Thompson; none quotes this living man's own life (name plus a
date, place, spouse, or parent as recorded). Date-only and
name-only agreement is not a match, so the facts go to the register
in full rather than being deleted outright or left in place.

### Detach 1 citation

33393 from Birth fact 9486 on 10098: vital-return boilerplate
("Official vital return recording Biggie Thompson, born unknown").
It records nothing about this man. Recorded in the register's
`detached_citations`. Fact 9486 itself STAYS: it asserts nothing
(date "unknown") and keeps its GEDCOM citation 9480.

### Kept, gated present before and after

Facts 9482 (Name) and 28317 (Nickname) on 10097; facts 9485
(Name), 9486 (Birth), 28318 (Nickname) on 10098. The Name facts'
funeral-program citations (37777, 37779, from Samuel Thompson Jr's
2006 program survivor run) are what identify these profiles as
Samuel's sons Douglas and Donnell. All four child_of rows (to
8169 and 8212) are gated by stored row id and left untouched.

### Notes rewrite on both profiles

Each profile's entire notes value is currently the Find a Grave
verification segment for the OTHER man's memorial:

- 10097: ` | Verified via FindAGrave: https://www.findagrave.com/memorial/31896956/tinnie-thompson`
- 10098: ` | Verified via FindAGrave: https://www.findagrave.com/memorial/22932360/b-thompson`

The rewrite gates on that exact current string, removes it, and
sets the note to the living-twin note (marker
`[Tinnie-Biggie package 2026-11-30]`): "Living. Twin brother of
<the other man's full name and nickname>. The Find a Grave
memorial formerly linked here (#…) is a different man's; the
burial, census, SS-5, and marriage facts attached by name match
were detached to the unassigned-evidence register." (10098's note
lists burial/census/marriage and adds the detached vital-return
citation on his Birth fact.) The word "Living" is deliberate: it
triggers the exporter's living redaction, consistent with the
living-people rule (no dates are displayed for living profiles).

### Person-row fixes

10097 first_name "Tinnie" → "Douglas"; 10098 first_name "Biggie"
→ "Donnell" (gated on the current values). The nicknames stay on
the Nickname facts and in the profile names ("Douglas Thompson
(Tinnie)", "Donnell Thompson (Biggie)").

## Expected deltas

- persons 3831 → 3831 (0)
- facts 25955 → 25948 (−7 detached)
- citations 35563 → 35553 (−9 riding with the detached facts,
  −1 detached citation 33393)
- relationships 3945 → 3945 (0); sources 2712 → 2712 (0);
  person_photos 3215 → 3215 (0)

## Fenced out (not armed)

- The men behind memorials #31896956 and #22932360 and the
  1925 SS-5 / census / marriage boilerplate get NO profiles here;
  identifying them is separate research, not ruled. The register
  preserves their facts in full for it.
- No birth dates are entered for either man: both are living, and
  the living-people rule keeps their profiles date-free.
- The Find a Grave memorials themselves (external site) are
  untouched; only the archive's notes link to them is removed.

## Harness result

20/20 checks pass: mock counts exact at live totals; the harness
re-arms the temp spec copy's relationship gates from the mock's
own row ids (900101–900104) while the shipped JSON keeps its
live-armed ids (3068–3071); apply commits; post counts exact
(25948 facts, 35553 citations); all 7 facts and 10 citations gone;
fact 9486 still on 10098 with only citation 9480; post fact sets
exact (kept facts only); notes rewritten exactly with the Find a
Grave segment gone; first_name Douglas/Donnell; the four child_of
rows byte-identical before and after; register written (7 facts,
10 citations total, 0 relationships); re-run reports ALREADY
APPLIED with counts stable; a tampered mock (citation 33390
removed) aborts with the DB unchanged; shipped JSON byte-stable.
