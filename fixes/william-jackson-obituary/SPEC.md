# William E. Jackson Obituary — SPEC

Family Archive package for profile 12019 (William Edward Jackson
Sr), created by the 2026-11-27 split from the conflated William
Jackson profile 439 and still carried at evidence_level 1. The
package files his own obituary (Watson Funeral Home, Millsboro;
published 16 Jul 2003; Mitsawokett obituary collection), researched
and filed 2026-11-30, as a new source and builds the profile out
from it. Built 2026-11-30, armed from the package's own PC audit
(`audit_william_jackson.py`, run 2026-11-30 against the live DB).

## Where this package lives

Built in a plain folder,
`~/workspace/family-archive/jackson-build/fixes/william-jackson-obituary/`.
On the PC the folder goes to `fixes/william-jackson-obituary/` on
branch `fix/william-jackson-obituary` as usual.

## Files

- `william_jackson_package.json` — the spec the apply executes.
- `apply_william_jackson_package.py` — backup-first
  (already-applied is checked BEFORE the backup is written),
  schema-checked at runtime (PRAGMA table_info), gated, single
  transaction, idempotent, stop-on-surprise. New ids are allocated
  max+1 inside the transaction, never hardcoded. After commit it
  writes the run register, re-runs the repo export (both candidate
  paths, repo root and `pipeline/export/`), and checks the
  aggregate export.
- `harness_william_jackson.py` — mock at live counts with the real
  constraints (persons.name UNIQUE, facts.fact_type NOT NULL,
  fact_quality_flags.fact_id PRIMARY KEY, person_photos.is_primary
  NOT NULL). 34/34 checks pass, exercising BOTH Agnes-source
  branches and a stop-on-surprise run. Never named `test_*.py`.
- `audit_william_jackson.py` — read-only, two-cursor. Dumps 12019
  in full with stored relationship row ids, his linked family, the
  sibling set under both parents, name searches, and the six gated
  counts.
- `unassigned_evidence_register.json` — template; this package
  detaches nothing, so at run time the apply writes it as the run
  record (branch taken plus the created source, fact, and citation
  rows in full).

## Arming state (live, from the PC audit 2026-11-30)

persons 3831 (max 12048), facts 25948 (max 28393), citations 35553
(max 37890), relationships 3945 (max id 32251), sources 2712 (max
source_id 2732), person_photos 3215. The fact set on 12019 (10129,
10130, 10131, 28332, 28333, 28334), the full current notes text,
and the stored child_of row ids (32198 to Samuel Jackson 10725,
32199 to Agnes Beatrice Wright 9964) are armed from that audit,
which read the live DB rows directly (not the export). His wife
Allece Dorene Clark has no profile (both name searches empty), so
no spouse link exists or is added.

## What the package does

### New source: his own obituary (+1)

"Obituary of William Edward Jackson Sr (Watson Funeral Home,
Millsboro; published 16 Jul 2003; Mitsawokett obituary
collection)". The source_id is allocated dynamically (max+1 at run
time), never hardcoded. Its dataset is read at runtime from
source 2711 (the Watson Funeral Home obituary of Betty Bernice
(Jackson) Hall, already cited on this profile's Name fact) and
reused, so the new obituary source sits in the same dataset as the
family's other obituary sources. The apply gates that 2711 exists.

### New facts on 12019 (+2, one citation each to the new source)

- **Occupation** — "retired carpenter and farmer", per the
  obituary.
- **Affiliation** — "Member of Harmony United Methodist Church,
  Millsboro, Delaware", per the obituary. "Affiliation" is a
  deliberate new fact_type: facts.fact_type is free text with
  only a NOT NULL constraint, and no existing type on this
  profile (Name, Birth, Death, Burial, Marriage, Nickname) fits
  church membership.

### Citation attaches (+4)

- **Death 10131** (to the new source): the obituary states he
  died at home in Millsboro.
- **Burial 28332** (to the new source): the obituary states the
  funeral service was 11 a.m. Friday 18 Jul 2003 at Harmony
  United Methodist Church with burial in the church cemetery.
  The citation text carries the conflict plainly: the fact's
  19 Jul 2003 date rests on the Mitsawokett family-history
  pages; the obituary's service date is 18 Jul. Flagged, not
  resolved; the fact is unchanged.
- **Marriage 28333** (to the new source): the obituary names his
  wife as "Doreen Clark Jackson," wife of 53 years (marriage
  about 1950). No date is set on the fact.
- **Name 10129** (to the Agnes obituary source, see below): her
  obituary names William Jackson of Millsboro among her
  surviving sons, corroborating his parentage.

### The Agnes-source branch (runtime decision, printed by the apply)

The Name attach cites the Agnes G. Jackson obituary. At runtime
the apply searches the sources table for `title LIKE
'%Agnes%Jackson%obituary%' OR title LIKE '%Obituary of Agnes%'`
(lowest source_id wins):

- **Existing branch**: a matching source is reused; sources rise
  +1 in total (only the William source is created). This is the
  spec's `counts_after` (sources 2713).
- **Created branch**: no match, so the apply creates "Obituary of
  Agnes G. Jackson (Mitsawokett obituary collection)" (dataset
  reused from 2711, like the William source); sources rise +2.
  This is the spec's `counts_after_agnes_source_created`
  (sources 2714).

Citations rise +6 on both branches. The apply prints which branch
it took ("Agnes branch: existing, source_id N" or "Agnes branch:
created, source_id N"), and the branch is recorded in the run
register. The harness exercises both branches against their own
expected counts.

The obituary is cited on 12019 as corroboration only and is NOT
attached to profile 9964: the obituary's "Agnes G. Jackson" died
23 Apr 2000, while 9964 (Agnes Beatrice Wright) carries 23 Aug
2000; the initial and the month differ. Settling whether they are
the same woman is separate research, not ruled here.

### Notes append on 12019

Gated on the current notes matching the armed audit text exactly
and ending "...Kevin W. Jackson, and Horace K. Jackson Sr." The
append (marker `[William Jackson obituary package 2026-11-30]`)
records: the obituary on file and what it adds (died at home in
Millsboro; retired carpenter and farmer; Harmony UMC member;
service 11 a.m. Friday 18 Jul 2003; seven grandchildren, two
great-grandchildren); the two conflicts as flags, not fixes (birth
day 7 Oct vs 9 Oct 1930, carried at month precision; burial 19 Jul
per the family pages vs the obituary's Friday 18 Jul service); the
Agnes G. Jackson flag (corroboration only, NOT attached to 9964);
brother Bruce L. Jackson's settled state (profile 10730, linked
to both parents, no change); the 1940 and 1950 census households
on file at his father's profile 10725; and the open pulls (the
about-1950 Delaware marriage certificate; the Sussex Register of
Wills 2003 estate file).

### Kept, gated byte-identical before and after

Child_of rows 32198 (12019 → Samuel Jackson 10725, carrying the
1940 census household evidence) and 32199 (12019 → Agnes Beatrice
Wright 9964). All six existing facts and their thirteen existing
citations are untouched; the attach facts gain exactly one
citation each.

## Expected deltas

- persons 3831 → 3831 (0)
- facts 25948 → 25950 (+2: Occupation, Affiliation)
- citations 35553 → 35559 (+6: 2 on the new facts, 4 attaches)
- sources 2712 → 2713 (+1, existing Agnes branch) or 2714 (+2,
  created Agnes branch)
- relationships 3945 → 3945 (0); person_photos 3215 → 3215 (0)

## Fenced out (not armed)

- **Profile 439 and its parked parentage flag**: not touched, not
  gated, not read. The flag stays parked exactly as it stands.
- **Profile 9964**: no changes (see the Agnes branch above).
- **Profile 10730 (Bruce L. Jackson)**: no changes; he is already
  profiled and linked to both parents.
- **A profile for Allece Dorene Clark**: not created; no spouse
  link added. Future work.
- **The birth-day and burial-date conflicts**: flagged in the new
  citations and the notes append, not fixed. Birth stays at month
  precision; the Burial fact keeps 19 Jul 2003.

## Harness result

34/34 checks pass. Branch A (no Agnes source seeded): mock counts
exact at live totals; the harness re-arms the temp spec copy's
relationship gates from the mock's own row ids (900101, 900102)
while the shipped JSON keeps its live-armed ids (32198, 32199);
apply commits on the "created" branch; post counts exact (25950
facts, 35559 citations, 2714 sources); the William and Agnes
sources both carry source 2711's dataset as read from the mock;
the two new facts read back with their citations to the William
source; the three William attaches and the Agnes attach point at
the right sources; notes equal armed text + append exactly; the
thirteen existing citations are untouched with exactly +1 on each
attach fact; both child_of rows byte-identical; the register
records the branch and all creations (2 sources, 2 facts, 6
citations); re-run reports ALREADY APPLIED with counts stable.
Branch B (Agnes source seeded at mock id 2714): apply takes the
"existing" branch, post counts exact at sources 2713, the Name
attach points at 2714, and the register records 1 created source.
A tampered mock (12019's notes tail altered by one character)
aborts with the DB unchanged. Shipped JSON byte-stable throughout.
