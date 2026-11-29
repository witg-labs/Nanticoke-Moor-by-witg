# Horace Wright package — SPEC (ARMED 2026-11-29)

Status: **ARMED** from the Wright audit state; count gates
re-armed 2026-11-29 to the post-Bulk-Batch-2 live state (see
the re-arm note below). Package files: horace_wright_package.json (the armed
spec the apply reads), apply_horace_wright_package.py,
harness_horace.py, audit_horace.py. This is the follow-up package
the Wright line package (fixes/wright-line, PR #66) deferred to:
it creates Horace E. Wright and completes Jequan's side of the
second documented line to Isaac Clinton Harmon (766).

Arming state (post-Bulk-Batch-2, current live): persons 3830,
facts 25964, citations 35575, relationships 3944, sources 2712,
person_photos 3215, max person_id 12047.

**Re-arm note:** these count gates were originally armed to
the post-Wright state (persons 3825, facts 25969, citations
35580, relationships 3945, person_photos 3219, max person_id
12042). Bulk Batch 2 landed first, so on 2026-11-29 the count
gates (and only they) were refreshed to the post-Batch-2 state
above, the same refresh the Wright package itself needed
after Bulk Batch 1: expected_counts updated to the current
live counts, harness re-run clean, ship. No content changes:
links, facts, notes, source choice, and per-profile gates are
exactly as first armed.

## Why this package exists

The Wright line check (2026-11-28; research report:
~/workspace/genealogy-records/harmon-lineage-gmike/
wright-line-check-2026-11-28.md) established Jequan's side of the
Wright line as: David W. Wright (12042) → Agnes V. Wright
(10538) → **Horace E. Wright** → Agnes Beatrice Wright (9964) →
William Edward Jackson Sr (12019) → Jequan's Jackson line. The
Wright line package armed the first link (10538 to her parents)
but could NOT arm Horace: profile 8911, already linked as
10538's child, might have been Horace, and his person row had
never been read.

That question is now settled. The updated Wright audit dumped
8712 and 8911 in full, and the post-Wright origin export reads
10538's child as **David Wesley Morris**: profile 8911 IS David
Wesley Morris, a different son of Agnes V. Wright (10538) and
George Harvey Morris (8712). Horace E. Wright (b. 17 Nov 1892,
d. 1994) has NO profile (the Wright audit's '%Horace%Wright%'
name search returned nothing). This package therefore CREATES
Horace; it does not re-point 8911, and 8911 is fenced out and
untouched.

## Evidence standard (binding on every item below)

- Every link rests on the Mitsawokett compiled genealogies
  (Nicholas Wright PAF, Whittington Johnson PAF, Aminidab
  Handsor PAF, which agree with each other): a secondary
  compiled source, credited as its own source, never merged
  with Lynn C. Jackson's research or Jequan's own primary-record
  research, and never a terminal citation.
- Every new relationship's evidence_text states the compilation
  passage it rests on and carries the compiled-level caveat, and
  every touched profile (except fenced 9963) carries a notes
  flag to the same effect, following the Wright line package's
  pattern.
- The prevention rule applies in full: no fact or link attaches
  to a profile unless its citation quotes text matching that
  profile's own life.
- Settling record, named here as the future closer (NOT pulled
  by this package): **Horace E. Wright's 1994 Delaware death
  certificate** (which should name his parents). Also named:
  the 26 Feb 1913 Sussex County marriage record of Horace E.
  Wright and Arabella B. Morris, and Agnes V. (Wright) Morris's
  death record.

## Source chosen for Horace's facts: 611 (WrightDavid.htm)

The research report ties Horace's entry to the Nicholas Wright
PAF, gen. 4, entry 295 (pafg15), restated in the Whittington
Johnson PAF, gen. 4, entry 126 (pafg06): Horace E. Wright
(17 Nov 1892, Millsboro – 1994, bur. Harmony UMC Cemetery), son
of Harvey Morris and Agnes V. Wright, who carried his mother's
surname. Of the three Wright sources gated in the Wright line
package:

- **611 "Record: WrightDavid.htm"** is the page the Wright line
  package already cited for the gen. 4, entry 295 material
  (Agnes V.'s child_of evidence quotes "gen. 3, entry 18 and
  gen. 4, entry 295" against source 611). Horace's entry IS
  entry 295's family entry, so his Name, Birth, and Death facts
  cite 611, and his parent-link evidence texts quote the same
  passages.
- 615 (WrightWarrenTalbertFamily.htm) carries Warren Talbert's
  family — Clinton's side, not Horace's.
- 146 (EmilyCJohnsonWrightBible.htm) is Emily C. Johnson's Bible
  record — her generation, not Horace's.

The marriage and the daughter link rest on passages the report
cites from the Aminidab Handsor PAF (entry 1273 for the
marriage; entry 2802 for Agnes Beatrice's parentage) alongside
entry 295; the relationship evidence texts quote those passages
and the citations ride on the same compiled-source row the
archive carries for this family, 611. No new source rows.

## Armed contents

### New profile (1)
- **Horace E. Wright**, key "horace" in the package JSON.
  name "Horace E. Wright" (verified free: the Wright audit's
  '%Horace%Wright%' search returned no profile),
  source_page "WrightDavid.htm", birth_info "17 Nov 1892",
  death_info "1994", dataset_source "mitsawokett_compilation",
  evidence_level 1, first "Horace", middle "E.",
  married_last_name "Wright". Expected runtime id 12048.
  Three facts, each with one citation to source 611:
  Name ("Horace E. Wright"), Birth (17 Nov 1892), Death (1994).
  His created notes state the compiled-source basis, identify
  his father as the compilation's Harvey Morris (stored as
  George Harvey Morris, 8712), record that he carried his
  mother's surname, name his wife as Arabella B. Morris with
  her archive profile 9963 flagged as stored under her married
  name (correction fenced, see below), name his daughter
  Agnes Beatrice Wright (9964), and name the settling records,
  headed by his 1994 Delaware death certificate.

### New relationship rows (4, all single rows, certainty
"confirmed" with the compiled-level caveat in the evidence text)
Relationship storage follows the Wright line package's pattern
for these families: child_of as a single row (person_a = child;
the exporter derives parent_of), spouse as a single row. NO
reciprocal rows are inserted. (9964's existing maternal link
carries a stored parent_of reciprocal, row 31938; that is the
older GEDCOM storage on rows this package leaves alone, not the
pattern for new rows.)
1. child_of: Horace (new) → 10538, citing entry 295 / entry 126.
2. child_of: Horace (new) → 8712, citing entry 295. 8712 is
   identified in the evidence text as the compilation's
   Harvey Morris: flagged, not proven to primary standard.
3. spouse: Horace (new) → 9963, citing the Handsor PAF entry
   1273 / entry 295 marriage statement (26 Feb 1913). The row
   links Horace to Arabella's existing profile as stored; her
   profile itself is not altered in any way.
4. child_of: 9964 → Horace (new), citing the Handsor PAF entry
   2802 / entry 295 parentage statement. The existing
   9964 → 9963 child_of row 4418 (and its stored reciprocal
   31938) stays exactly as it is.

### Notes appends (3, marker "[Horace Wright package
2026-11-29]", append-only and marker-idempotent)
- **10538**: records Horace's profile creation and child link,
  and settles the follow-up question her Wright-package notes
  left open: 8911 is David Wesley Morris, a different son, not
  Horace. Names the settling record.
- **8712**: identifies him as the compilation's Harvey Morris,
  husband of Agnes V. and father of Horace; flagged, not proven
  to primary standard. Names the settling record.
- **9964**: records the father link to the newly created
  Horace, that her maternal link to 9963 is unchanged, and the
  settling records.
- **9963 gets NO notes append** (fenced, below). Full texts are
  in horace_wright_package.json (notes_appends).

### Expected deltas (armed in the package JSON)
- persons 3830 → 3831 (+1: Horace)
- facts 25964 → 25967 (+3: Horace's Name, Birth, Death)
- citations 35575 → 35578 (+3, all to source 611)
- relationships 3944 → 3948 (+4, listed above)
- sources 2712 → 2712 (0)
- person_photos 3215 → 3215 (0)
- Fact counts unchanged on every gated profile (post-state
  gated: exact set for 10538; measured pre-state counts for
  8712, 9963, 9964, 8911).

### Gates (all in the package JSON, read by the apply)
Global pre-state counts; the new name "Horace E. Wright" free;
source 611 exact (title, url, dataset). Per-profile gates:

- **10538**: name exact; fact set exact (9921, 9922, 9923,
  26140, 26141 — the Wright package's armed set; this package
  adds no facts to her); required relationship rows present:
  1182 (spouse 8712→10538), 1184 (child_of 8911→10538), 31256
  (parent_of 10538→8911), and the two child_of rows the Wright
  run added (10538→12042, 10538→7941; triples gated, their
  runtime ids were never read locally). Expected new rows
  touching her: +1.
- **8712**: name exact ("George Harvey Morris"); required rows
  1182 (spouse 8712→10538), 1183 (child_of 8911→8712). Fact set
  deliberately ungated (his facts were never the package's
  business); his fact COUNT is captured pre-state and gated
  unchanged post-state. Expected new rows: +1.
- **9963**: name exact ("Arabella B. Wright"); required rows
  1295 (child_of 9963→9936), 31273 (parent_of 9936→9963),
  4418 (child_of 9964→9963), 31938 (parent_of 9963→9964).
  Fact count captured and gated unchanged; post-state fence:
  name still "Arabella B. Wright" and her notes do NOT carry
  this package's marker (no notes append on her). Expected new
  rows: +1 (the spouse row only).
- **9964**: name exact ("Agnes Beatrice Wright"); required
  rows 4418 (child_of 9964→9963), 31938 (parent_of
  9963→9964). Fact count captured and gated unchanged.
  Expected new rows: +1 (her child_of to Horace).
- **8911**: name exact ("David Wesley Morris"); required rows
  1184, 31256, 1183. Fact count captured and gated unchanged.
  Expected new rows: **0** — fence gate: no row touching 8911
  changes, and no row links Horace to 8911.

Why required-rows + row-delta gates instead of the Wright
package's exact-full-set gates: the full stored row sets for
9963, 9964, and 8712 were never enumerated locally (9964's rows
to her other Jackson children, the Wright run's runtime row ids
on 10538), and the preflight rule is to gate on exactly what
the package changes, never on rows it leaves alone.
audit_horace.py dumps all five profiles in full so the PC
confirmation run can be eyeballed against these gates before
the apply runs.

Post-state: counts; Horace read back by name with his 3 facts
and 3 citations to 611; each new row present exactly once;
exactly 4 rows touch Horace; every gated profile's
touching-row count moved by exactly its expected delta;
required rows still present; fact counts unchanged; marker
present in all three notes appends; 9963's name and notes
fences hold; no Horace↔8911 row. Idempotency: a profile named
"Horace E. Wright" carrying the marker means ALREADY APPLIED.

## Fenced out (untouched by this package)
- **9963 Arabella**: NO rename, NO fact changes, NO notes
  append. Her correction (born Arabella B. Morris, daughter of
  John Wingate Morris and Sarah Adeline Hanzer 9936; Wright is
  her married name) still needs Jequan's ruling on the name
  treatment. The only contact this package makes with her
  profile is the single spouse row the scope calls for.
- **8911 David Wesley Morris**: no facts, no links, no notes.
  He is gated only as a fence (see above).
- **493** (garbled David Johnson merge), **7941's facts**,
  **7989's name**, **2466** and the Warren/Nicholas anchor
  generation, **Emily's parentage**, **Lydia Ann Wright
  (410)**: all remain exactly as the Wright line package left
  them; this package does not touch those profiles at all.

## Audit (audit_horace.py, read-only)
Dumps: counts for persons, facts, citations, relationships,
sources, person_photos, plus max person_id and max source_id;
schema NOT NULL/defaults for persons, facts, citations, sources,
relationships; full person row + all facts with citations + all
relationships (both directions) for 9963, 9964, 10538, 8712,
8911; a '%Horace%' name search (the created name must stay
free); the source rows 611, 615, 146.

## Process after this spec
PC confirmation run of audit_horace.py first (eyeball the five
dumps against the gates), then the apply (backup first, single
transaction), verify from origin, PR with all check runs green
(combined status alone is not the gate), merge under the
temporary delegation, live verify, update the accuracy board.
