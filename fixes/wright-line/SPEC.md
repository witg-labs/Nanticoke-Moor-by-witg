# Wright line package — SPEC (ARMED 2026-11-29)

Status: **ARMED** from the live audit run on the PC 2026-11-29.
Package files: wright_line_package.json (the armed spec the apply
reads), apply_wright_line_package.py, harness_wright.py,
audit_wright.py. Where the audit contradicted the draft spec, the
audit won; every such case is recorded under "What the audit
settled" below.

Live pre-state (audit, 2026-11-29): persons 3819, facts 25972,
citations 35587, relationships 3943, sources 2712,
person_photos 3220, max person_id 12036, max source_id 2732.

## Why this package exists

The Wright line check (2026-11-28; research report:
~/workspace/genealogy-records/harmon-lineage-gmike/
wright-line-check-2026-11-28.md) established a SECOND documented
line between Jequan Davis and Isaac Clinton Harmon (766), through
Clinton's mother Elizabeth Patience (Wright) Harmon (12036,
created by the Harmon lineage package, PR #61). Verdict:
DOCUMENTED at the compiled-source level. No archive relationship
encoded any link of this path; this package encodes the links the
audit could arm. The Horace link on Jequan's side could NOT be
armed (see "Deferred") and is the immediate follow-up package.

Common ancestors: **David W. Wright (25 May 1846 – 30 Oct 1913)**
and **Emily C. Johnson (6 Nov 1845 – 12 May 1921)** of Millsboro.

- Clinton's side: David W. Wright → Warren Talbert Wright →
  Elizabeth Patience Wright (12036) → Isaac Clinton Harmon (766).
- Jequan's side: David W. Wright → Agnes V. Wright → Horace E.
  Wright (17 Nov 1892 – 1994; son of Harvey Morris and Agnes V.,
  carried his mother's surname) → Agnes Beatrice Wright (9964) →
  William Edward Jackson Sr (12019) → Jequan's Jackson line.
  Only the first link of this side is armed here.

## Evidence standard (binding on every item below)

- Every link rests on the Mitsawokett compiled genealogies
  (Nicholas Wright PAF, Whittington Johnson PAF, Aminidab Handsor
  PAF, which agree with each other): a secondary compiled source,
  credited as its own source, never merged with Lynn C. Jackson's
  research or Jequan's own primary-record research, and never a
  terminal citation.
- Every new relationship's evidence_text states the compilation
  passage it rests on and carries the compiled-level caveat, and
  every touched profile carries a notes flag to the same effect,
  following the Harmon lineage package's pattern.
- The prevention rule applies in full: no fact or link attaches
  to a profile unless its citation quotes text matching that
  profile's own life.
- Settling records, named here as future closers (NOT pulled by
  this package): Horace E. Wright's 1994 Delaware death
  certificate; Warren Talbert Wright's death certificate;
  David W. Wright's 1880 census household; Warren Talbert
  Wright's 1900/1910 census households; Agnes V. (Wright)
  Morris's death record; the 26 Feb 1913 Sussex County marriage
  record of Horace E. Wright and Arabella B. Morris.

## What the audit settled (draft-spec candidates, decided)

1. **David W. Wright has NO profile.** 497 "David W. Wright" is
   a 1928–1992 man. 493 "David Wright Emily Johnson" is a garbled
   David JOHNSON profile (d. 5 Jul 1963, Find a Grave #46829932,
   zero relationships), NOT David W. Wright: **fenced out,
   untouched**, and the apply carries a hard gate that 493 still
   has zero relationships after the run. David is CREATED.
   **Name qualifier (added 2026-11-29 after the first live run
   aborted on the collision):** because persons.name is UNIQUE and
   497 already holds the plain name, the created profile is named
   **"David W. Wright (1846-1913)"**, per the archive's qualifier
   precedent. The harness mock now seeds 497 with the plain name so
   the collision gate is exercised.
2. **Emily = 7941** "Emily C. Johnson Wright" (source_page
   WrightDavid.htm; her 1870 census fact, age 24, fits b. ~1846).
   Her facts are NOT touched. Her conflicts (stored death
   Jul 1922 vs the compilation's 12 May 1921; Marriage fact
   12339 "June 12, 1904", a duplicate of the artifact on 493)
   are flagged in her notes append for a separate ruling.
3. **Warren Talbert Wright = 7989** "Talbert Wright"
   (source_page WrightWarrenTalbertFamily.htm, d. 1965
   Millsboro, zero relationships). **NOT renamed in this
   package**; the rename is a follow-up ruling, recorded in his
   notes append.
4. **Agnes V. Wright = 10538** "Agnes V Wright" (b. Feb 1876,
   d. Aft. 1918, GEDCOM profile). Her stored spouse 8712
   "George Harvey Morris" (row 1182) is identified in her notes
   append as the compilation's Harvey Morris: flagged, not
   proven to the primary-record standard.
5. **9936 IS Sarah Adeline Hanzer herself** (b. 11 Dec 1856,
   d. 2 Aug 1940), and 9963 is already stored as her child
   (rows 1295/31273). This matters only to the fenced Arabella
   item; neither profile is touched here.
6. **774** is the elder Elizabeth Patience Wright (b. abt 1847),
   a different woman from 12036, as briefed. Untouched.

## Armed contents

### New profile (1)
- **David W. Wright**, key "david" in the package JSON.
  name "David W. Wright" (verified free: the name search returns
  only 493 and 497), source_page "WrightDavid.htm",
  birth_info "25 May 1846", death_info "30 Oct 1913",
  dataset_source "mitsawokett_compilation", evidence_level 1,
  first "David", middle "W.", married_last_name "Wright".
  Three facts, each with one citation to source 611:
  Name ("David W. Wright"), Birth (25 May 1846), Death
  (30 Oct 1913). His created notes state the compiled-source
  basis, name his parents per the compilation (Warren Wright
  1803–1865 and Maria Sockum 1808–1881) with candidate profile
  2466 "Maria Sockum Wright" left UNLINKED pending her own
  verification, and name the settling records. No parent links
  are made for David; no anchor profiles (Warren, Maria,
  Nicholas, Mary) are created by this package.

### New relationship rows (6, all single rows, certainty
"confirmed" with the compiled-level caveat in the evidence text)
Relationship storage follows the live pattern for these families:
child_of as a single row (person_a = child; the exporter derives
parent_of), spouse as a single row (the Harmon package's row
32239 is the model). NO reciprocal rows are inserted.
1. spouse: David (new) → 7941, citing source 611's page.
2. child_of: 7989 → David (new), citing source 615's page.
3. child_of: 7989 → 7941, citing source 615's page.
4. child_of: 12036 → 7989, citing source 615's page. 12036's
   mother is unnamed in the compilation: NO maternal link.
5. child_of: 10538 → David (new), citing source 611's page.
6. child_of: 10538 → 7941, citing source 611's page.
(The brief's parenthetical listed five and said six; the recount
is six: 1 spouse + 5 child_of. Relationships 3939 → 3945.)

### Notes appends (4, marker "[Wright line package 2026-11-29]",
append-only and marker-idempotent, on top of the marker in
David's created notes)
- **7941**: identifies her as Emily C. Johnson (6 Nov 1845 –
  12 May 1921) per the compilation; records the Jul 1922 death
  conflict (facts untouched) and flags Marriage fact 12339
  ("June 12, 1904") as not fitting her life, for a separate
  ruling; names the settling records.
- **7989**: identifies him as Warren Talbert Wright; records
  that he is NOT renamed here (follow-up ruling); notes his
  wife is unnamed in the statements relied on, so no spouse or
  maternal link is made; names his death certificate as the
  settling record.
- **10538**: identifies her as Agnes V. Wright, daughter of
  David W. and Emily; flags stored spouse 8712 as the
  compilation's Harvey Morris (not proven to primary standard);
  records that Horace has no profile yet and that whether 8911
  is Horace is the immediate follow-up question.
- **12036**: records the father link to 7989, the unnamed
  mother (no maternal link), and that this completes the second
  documented line to Jequan through David W. Wright and Emily
  C. Johnson; names the settling records.
Full texts are in wright_line_package.json (notes_appends) and
are reproduced verbatim in the build report.

### Sources
NO new source rows. Citations and evidence texts reference only
existing sources: 611 (WrightDavid.htm), 615
(WrightWarrenTalbertFamily.htm), and 146
(EmilyCJohnsonWrightBible.htm, gated as an identity reference
for Emily; no fact in this package cites it). The apply gates
all three rows on exact title, url, and dataset.

### Expected deltas (armed in the package JSON)
Re-armed 2026-11-29: Bulk Batch 1 applies FIRST against the same
base state, so the gates below target the POST-Batch-1 state
(persons 3824, facts 25966, citations 35577, relationships 3939,
sources 2712, person_photos 3219, max person_id 12041), not the
original audit state recorded at the top of this spec. The
package's own deltas are unchanged (+1 person, +3 facts,
+3 citations, +6 relationships, sources and photos flat);
David's runtime id will be 12042.
- persons 3824 → 3825 (+1: David)
- facts 25966 → 25969 (+3: David's Name, Birth, Death)
- citations 35577 → 35580 (+3, all to source 611)
- relationships 3939 → 3945 (+6, listed above)
- sources 2712 → 2712 (0)
- person_photos 3219 → 3219 (0)
- Fact counts unchanged on every touched profile: 7941 = 7,
  7989 = 7, 10538 = 5, 12036 = 4 (post-state gated).

### Gates (all in the package JSON, read by the apply)
Global pre-state counts; the new name "David W. Wright" free;
sources 611/615/146 exact; per-profile gates on name, exact fact
set, and exact relationship rows in both directions for 7941
(facts 7346, 7347, 7348, 12339, 15895, 24100, 24101; no rows),
7989 (facts 7394, 7395, 7396, 12345, 24148, 24149, 24150; no
rows), 10538 (facts 9921, 9922, 9923, 26140, 26141; rows 1182
spouse 8712→10538, 1184 child_of 8911→10538, 31256 parent_of
10538→8911), 12036 (facts 28378–28381; rows 32239 spouse
790→12036, 32241 child_of 766→12036), and 493 (name; no rows —
fact set deliberately ungated, he is fenced out, not asserted).
Post-state: counts, David read back by name with his 3 facts and
3 citations to 611, each new row present exactly once, touched
profiles' fact counts unchanged, marker present in all four
notes appends, 493 still unlinked. Idempotency: a profile named
"David W. Wright" carrying the marker means ALREADY APPLIED.

## Deferred: the Horace follow-up package (immediate next)
- **Horace E. Wright is NOT created and 9964 gains NO father
  link in this package.** 10538's child 8911 (child_of 10538 via
  row 1184, stored reciprocal parent_of row 31256; child_of
  8712 via row 1183) may be Horace E. Wright, but the first audit
  never dumped 8911's person row, so his identity is unread.
  audit_wright.py now also dumps **8712 and 8911 in full** (row +
  facts + citations + relationships). Once that run identifies
  8911, the follow-up package arms: Horace's profile (or the
  identification of 8911 as Horace), child_of 9964 → Horace, and
  spouse Horace ↔ 9963.
- What still blocks it, from this audit: 8911's name, dates, and
  facts are entirely unknown; 8712's own facts were likewise
  never dumped (his spouse row 1182 and child rows 1183/4315 are
  known, his person row is not). Nothing else blocks it: 9964's
  pre-state is fully dumped (child_of 9963 only, row 4418, plus
  her parent_of rows to her Jackson children), and 9963's
  pre-state is fully dumped.

## Fenced out (untouched by this package)
- **493** (garbled David Johnson merge): no facts, no links, no
  notes. His own case, separately ruled.
- **9963 Arabella**: her correction (born Arabella B. Morris,
  daughter of John Wingate Morris and Sarah Adeline Hanzer
  9936; Wright is her married name) still needs Jequan's ruling
  on the name treatment before anything is armed. Untouched.
- **9964**: untouched; her Horace link is the follow-up above.
- **7941's facts**, including the 1904 marriage artifact and the
  Jul 1922 death: flagged in notes only, cleanup separately
  ruled.
- **7989's name**: rename to Warren Talbert Wright is a
  follow-up ruling.
- **2466** "Maria Sockum Wright" and the Warren/Nicholas anchor
  generation: named in David's notes only, unlinked.
- **Emily's parentage** (Whittington Johnson, Ann Rust Norwood):
  out of scope.
- **Lydia Ann Wright (410)**: NOT part of this family (report:
  NOT FOUND). Untouched.

## Audit (audit_wright.py, read-only)
Dumps: counts for persons, facts, citations, relationships,
sources, person_photos, plus max person_id and max source_id;
schema NOT NULL/defaults for persons, facts, citations, sources,
relationships; full person row + all facts with citations + all
relationships (both directions) for 12036, 9964, 9963, 10725,
12019, 9936, 766, 790, plus the candidates 10538, 7989, 7941,
493, 774, plus (added 2026-11-29) 8712 and 8911 for the Horace
follow-up; name searches for '%David%Wright%', '%Warren%Wright%',
'%Talbert%', '%Horace%Wright%', '%Agnes%Wright%',
'%Emily%Johnson%', '%Emily%Wright%', '%Nicholas%Wright%',
'%Maria%Sockum%', '%Harvey%Morris%', '%Arabella%',
'%John Wingate Morris%'; a relationships dump for every
additional person those searches surface; candidate source
searches for '%wright%', '%Wright%', '%paf%', '%PAF%',
'%Nicholas%', '%Whittington%', '%Handsor%'.

## Process after this spec
PC run of the apply (backup first, single transaction), verify
from origin, PR with all check runs green (combined status alone
is not the gate), merge under the temporary delegation, live
verify, update the accuracy board. Then the Horace follow-up:
re-run audit_wright.py (it now dumps 8712/8911), arm, build,
run on the same pattern.
