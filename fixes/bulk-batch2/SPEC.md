# Bulk Phase 2 Batch 2 split package — SPEC (armed 2026-11-29)

Five conflation splits from the Bulk Accuracy Ruling Sheet,
Section 1 (profiles 337, 409, 6307, 75, 5091). Jequan Davis
approved the whole ruling sheet as recommended on 2026-11-28,
including the TENTATIVE 6307 line. Case files:
BULK_ACCURACY_PHASE1_CASES.md. Fact and citation ids were
armed from the live export of the five profiles (the export
carries true DB fact/citation ids — verified against Batch
1), cross-checked against the case files. Global counts are
armed at the current live state (post-Batch-1, post-Wright:
persons 3825, facts 25969, citations 35580, relationships
3945, sources 2712, person_photos 3219, max person_id 12042).
The audit (audit_bulk2.py) re-dumps the full live state of
the five profiles plus the stored relationship and
person_photos rows with their DB ids; every armed id must be
confirmed against that dump before the apply is sent.
Harness: harness_bulk2.py (the harness re-arms its spec copy
from the mock it builds — the shipped JSON keeps its
live-armed ids as the record of the real run).

Prevention rule binds throughout: no fact stays on or moves
to a profile unless a citation on it quotes text matching
that profile's own life. Boilerplate citations quoting
neither life are marked SUPERSEDED in place or detached to
the register with their fact, per the case files.

## Batch boundary (read first)

This package implements ONLY the Section 1 split lines for
these five profiles. Two Section 3 combined rulings touch
profiles in this batch and are **Batch 3 scope, deliberately
untouched here**:

- **75 Sarah Carter:** Marriage facts 11687 and 12014 and
  the Burt Schroeder spouse link stay on 75 exactly as they
  are. The apply gates on them being present before and
  after; the harness asserts they survive.
- **409 Robert B. Jackson:** Death facts 11742 and 11743
  ("8 January, 1939", his son John A. Jackson's death) stay
  on 409. Same treatment.

## Relationship and photo arming note

Relationship storage in this DB is not uniform (single
forward 'spouse' rows, reciprocal pairs, and stored
'parent_of' reciprocals all occur), and neither the export
nor the case files expose DB relationship row ids: the
export's rel_id is the counterpart's person id (verified
against Batch 1 — profile 2470's export rel_ids are its
parents' person ids 8603/8941, while its DB rows were
2853/2854). This package therefore arms relationship rows by
endpoints and rendered type; the apply resolves the actual
stored rows between each pair at gate time, gates on the
exact rendered set touching every split profile before and
after, and records every detached stored row in full.
audit_bulk2.py's ARMED IDS section prints the live stored
rows with their DB ids for the pre-run confirmation.
person_photos rows are resolved by (person_id, photo_id),
which the pre-gates require to match exactly one row.
Consequence: `relationships_after` is not a fixed number in
the spec — it is pre-count minus the number of stored rows
the Perry Cork detach resolves to (1 or 2), and the apply
asserts exactly that identity plus the per-profile rendered
sets.

## The five splits (persons 3825 → 3830)

- **337 Hannah Durham** keeps the woman who died 6 Sep 1941
  (the life the person row carries): Death fact 540, Burial
  16571, Census 16572, and the generic Marriage boilerplate
  16573 (no quoted text, unassignable between the women;
  kept with the retained profile on the Batch 1 / profile
  2470 precedent). The pre-1788 Hannah — daughter of John
  Durham, wife of Elijah Concilor — becomes **Hannah Durham
  (wife of Elijah Concilor)**, taking Name 538, Birth 539,
  and the Document Mentions whose citations quote her own
  life (12953 concl-e1, 13002 concl-j1, 13011 concl-w1,
  13700 hewes-e1, 15063 sisco), plus the Elijah Concilor
  spouse link, re-pointed. Qualified name: plain "Hannah
  Durham" stays with 337.
- **409 Robert B. Jackson** keeps the adult (b. 15 Feb 1842,
  son of Wesley Jackson, m. Lydia Ann Wright): Name 658,
  the three census Racial Classification facts (15664,
  15764, 15872), Marriage 16663, the spouse and child
  links, portrait photo 3248 — and the Batch 3-fenced 1939
  death facts 11742/11743. The infant becomes **Robert B.
  Jackson (1883-1886)**, taking Birth 659, Death 660 and
  Burial 16662. The person row, which carried the infant's
  vitals, is rebuilt to the adult's dates (birth_info
  "15 Feb 1842", death_info "29 Dec 1915", both stated in
  the case files; no Birth/Death fact is created — the
  census facts stay as his evidence). This mirrors Batch
  1's person-row rebuild on 7356.
- **6307 Patience Wright** keeps the Johnson-page woman
  (b. 1793, d. 4 Dec 1858): facts 5560, 5561, 5562, Burial
  22396, Census 22397, Marriage 22398, and photo 1434. The
  Harmon-page woman becomes **Patience Wright (died
  1897)**, taking Name 5217, Birth 5218, Death 5219.
  TENTATIVE line, approved as recommended: this package
  implements the SPLIT. The ruling's fallback (detach
  5217–5219 to the register, no new profile) applies only
  if pre-run inspection of the Harmon page shows its
  Patience is a mention of the same woman with an erroneous
  date; if that inspection lands before the run, do not run
  this package as armed — it must be re-armed to the
  fallback.
- **75 Sarah Carter** keeps the woman who died 22 Mar 1841
  (the life the person row carries): facts 142, 143, 144,
  Document Mention 12604, Burial 16274, Census 16275,
  photo 3051 — and the Batch 3-fenced Schroeder facts
  11687/12014 and spouse link. **Sarah Catherine Ridgeway
  Carter** (the full name her own Name fact 3200 carries;
  plain "Sarah Carter" stays with 75) takes Name 3200,
  Birth 3201, Death 3202 and photo 376 (the Ridgeway
  photograph, about 1857, which excludes the 1841 death),
  re-pointed. The Hall Thomas spouse link is unassigned
  between the two women and stays on 75 (Batch 1 / profile
  2470 precedent for unassignable links).
- **5091 Robert John** keeps the 1848–1914 man (burial and
  census trail): facts 4405, 4406, 4407, Burial 21154,
  Census 21155, Marriage 21156, and photo 907. The
  1862–1916 man becomes **Robert John (1862-1916)**,
  taking Name 4431, Birth 4432, Death 4433. Photo 907
  (1908) is armed as staying with the 1848 man; the ruling
  leaves its final placement to the source page's caption
  on inspection, and audit_bulk2.py dumps photo 907's
  catalog caption for that check before the apply is sent.

## Detached to the unassigned-evidence register

Recorded in full (rows + citations) in
unassigned_evidence_register.json at run time; deleted from
the live tables only after recording.

- Facts 11568 and 12518 (337) — the Joel Petition material
  about a third Hannah, Jeremiah Concilor's daughter, who
  married Perry Cork. Fits neither woman in the split.
- Facts 13299, 13591 (337) — mentions naming a Hannah
  Durham as daughter of Benjamin Durham and Elizabeth
  Hansor; fact 13350 (337) — a Hannah among Daniel
  Durham's children. A fourth candidate identity; fits
  neither woman in the split.
- The spouse link(s) between 337 and Perry Cork (186) —
  every stored row, recorded in full. They belong to the
  third Hannah above.
- Photos 3275, 3276, 3277 (from 6307) — "Elizabeth_Patience_
  Wright.jpg" and variants. The subjects carry a fuller
  name neither Patience on 6307 bears; unassigned. (A
  possible connection to Elizabeth Patience Wright, later
  Harmon, b. 1895, profile 12036, is a research lead noted
  in the register reasons, not an assignment.)
- Photo 82 (from 5091) — a 1931 Bard family group
  photograph; both Robert Johns died before 1931.

Facts 25969 → 25964 (−5), citations 35580 → 35575 (−5, the
detached facts' citations), person_photos 3219 → 3215 (−4),
sources unchanged at 2712, relationships 3945 → 3945 minus
the stored Perry Cork rows the detach resolves (1 or 2).

## Marked SUPERSEDED in place

- Citation 540 (on 337's Death fact 540): the quoted
  durhm-j1.htm passage records the first Hannah's marriage
  to Elijah Concilor, not this profile's 1941 death.
- Citation 26765 (on the moved Birth fact 5218): the
  vital-records text states "born 1793", the other woman's
  birth year; this profile's birth is unknown.
- Citation 26766 (on the moved Death fact 5219): the
  vital-records text states the 4 Dec 1858 death, which
  belongs to the woman who kept 6307.

Each gains the marker "[Marked SUPERSEDED by bulk-batch2
package 2026-11-29: …]" appended to its evidence_text. The
page citations and the matching vital citations on the same
facts are untouched.

## Gates

Pre-state: global counts (3825 / 25969 / 35580 / 3945 /
2712 / 3219); name-collision check on all five new names;
each split profile's exact person row (name, birth_info,
death_info), exact fact set, exact rendered relationship
set, and exact photo set; every detach fact on its armed
profile; every detach/repoint relationship pair resolving
to at least one stored row of the armed rendered type;
every detach/repoint photo resolving to exactly one
person_photos row; the unified_photo_catalog nullability
check before any catalog primary is cleared; every
supersede citation on its armed fact.
Post-state: global counts (3830 / 25964 / 35575 / 2712 /
3215, and relationships = pre-count minus the detached
stored rows); each retained profile's fact set equals its
keep set and each new profile's equals its move set; each
new profile read back by name; retained profiles' rendered
relationship sets equal the armed sets minus the detached
and re-pointed entries; new profiles hold exactly the
re-pointed links (only the new Hannah: Elijah Concilor);
photo sets per profile as armed (6307 keeps only 1434, 75
keeps only 3051, the new Carter profile holds 376, 5091
keeps only 907); the SUPERSEDED markers present on
citations 540, 26765, 26766; 409's person row reads
("Robert B. Jackson", "15 Feb 1842", "29 Dec 1915");
PRAGMA integrity_check. Backup first, single transaction,
rollback on any gate failure, idempotent on the
created-by marker in the new profiles' notes (a partial
application aborts rather than resuming). The apply then
runs the pipeline export (export_static_build_for_vercel.py
at the repo root, or pipeline/export/…).

## Disagreements between the export/case files and the ruling sheet

None on fact assignment. Three refinements are recorded in
the package: (1) 337's Marriage fact 16573 is pure
boilerplate naming no spouse and no date; it is kept with
the retained profile as unassignable, on the Batch 1
precedent for unassignable material (profile 2470's GEDCOM
child_of rows). (2) 75's Hall Thomas spouse link is likewise
unassignable between the two Sarahs and stays on 75.
(3) 409's adult death date (29 Dec 1915) is not stated in
409's own case file; it comes from the ruling sheet's
Section 2 line for his father (profile 416), which gives
the stray facts on 416 as "Robert B. Jackson's 15 Feb 1842
birth and 29 Dec 1915 death". Only the person-row display
fields use it; no fact is created from it.
