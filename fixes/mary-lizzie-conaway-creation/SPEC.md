# mary-lizzie-conaway-creation — SPEC

Package: `mary-lizzie-conaway-creation` (2026-12-03).
Arming audit: `fixes/conaway-minnie-audit/AUDIT_OUTPUT.txt` (branch `chore/conaway-minnie-audit`).
Apply: `apply_mary_lizzie_conaway_creation.py`, armed by `mary_lizzie_conaway_creation.json`;
harness: `harness_mary_lizzie_conaway_creation.py`.

## Run order

**This package runs AFTER `minnie-dickerson-fix`.** The Minnie package is net-zero on
every counted table, so this package's baseline is armed at the same live counts
(persons 3845, facts 25907, citations 35490, relationships 3913, sources 2719,
person_photos 3209, person_obituaries 122, personas 23476, person_persona_links 23476).
If this package ran first, its +1 person would break the Minnie package's persons
baseline.

## Problem

Robert James Conaway (8378) and his children William Thomas Conaway (8380), Sarah
Luvenia Conaway (8379), and Annie Conaway (10193) have no mother/wife profile. The
GEDCOM layer formerly attached the children to profile 8382 (Mary Elizabeth Dickerson)
as their mother; the Thompson 8382 disentangle (PR #91) detached those rows to its
register because 8382 is a different woman. The children's actual mother is Mary Lizzie
Conaway: FamilySearch Family Tree person LVZQ-5V1 records her as Robert's wife and the
children's mother (Tree spelling "Conoway" for Robert), born 1885; William Thomas
Conaway's 1970 Delaware death record index entry (FamilySearch ark QGNT-ZNB9) names
his mother as Mary E Conaway. The arming audit's Dump 3 confirms no stored archive
evidence names her — the link rests on the compiled Tree person and that index entry,
and every artifact this package creates says so.

## Operations

1. New source: "FamilySearch Family Tree: Mary Lizzie Conaway (LVZQ-5V1)",
   url `https://www.familysearch.org/tree/person/details/LVZQ-5V1`, dataset
   `familysearch_tree` (decision below).
2. New person "Mary Lizzie Conaway" (first Mary, middle Lizzie, maiden name empty —
   unknown; married name Conaway; birth "abt 1885", death "unknown", evidence level 1,
   dataset_source `familysearch_tree`), with a creation note recording the evidence,
   its compiled/index-only character, the unknown maiden name, and that the profile
   restores the mother link detached from 8382.
3. Two facts on the new profile: a Name fact and a Birth fact ("abt 1885"), each with
   one citation to the new source quoting the Tree person and labeling it a compiled
   tree source, not a primary record.
4. One persona (`name_as_recorded` "Mary Lizzie Conaway", source = the new source,
   citation = the Name fact's citation) and one accepted persona link, following the
   choir-name-only-profiles convention: `created_by` and `decided_in` name this
   package, `recorded_text` is the JSON cluster record, and the rationale names this
   package and the Tree source.
5. Seven relationship rows: spouse (8378 → new profile); `child_of` from each child
   (8380, 8379, 10193) to the new profile; `parent_of` from the new profile to each
   child — mirroring the father's stored row pattern (3255/3257/3259 and
   31685/31686/31687). The spouse row's evidence text cites the Tree person; the six
   child rows share an evidence text naming the Tree person, William's death-record
   index entry, and the 8382 disentangle register.

## Decisions (recorded, not silent)

- **Dataset.** The audit evidence shows these `sources.dataset` values:
  `davis_family_gedcom`, `Delaware Federal Census`, `delaware_vital_records`,
  `social_security_administration` (Dump 3), plus `mitsawokett_delaware` and
  `lynncjackson` (Dump 2 / name search). None is a FamilySearch value, so the new
  source — and the new profile's `dataset_source` — uses **`familysearch_tree`**.
- **Certainty.** Every relationship row printed in the audit (Dumps 1 and 4, 27 rows)
  carries certainty `confirmed`, and the `relationships.certainty` column default is
  `confirmed`. No weaker value (such as `probable`) is evidenced anywhere in the audit
  output, so the seven new rows use **`confirmed`**. The weakness of the evidence is
  carried where a reader will see it: each new row's `evidence_text` states that the
  basis is a compiled tree source and an index entry, not a primary record. If a
  primary record later contradicts the link, the rows are corrected like any other.
- **Name form.** Her maiden name is unknown. Under the archive's maiden-name rule the
  married name is dropped from a display name when the maiden name is known; here it
  is not, so "Mary Lizzie Conaway" carries the married name, and the profile note says
  exactly that. If a marriage record is read, the profile should be renamed to the
  maiden name.
- **`source_page`** is empty: the Tree person is identified by the new source's URL
  and by LVZQ-5V1 in the note, the facts, and the persona.

## Gates

- Baseline counts must equal the armed live baseline (above). Post-state: persons
  3846, facts 25909, citations 35492, relationships 3920, sources 2720, person_photos
  3209, person_obituaries 122, personas 23477, person_persona_links 23477.
- Fingerprints of the four subjects (8378, 8380, 8379, 10193) and the four Conaway
  bystanders (6674 Mary Conaway, 9394 Lillie M Conaway, 10009 Lucy A. Conaway, 10203
  Elizabeth Conaway) must equal their Dump 1 / Dump 2 audit values before and after
  the write. Bystander 6674 in particular is a different, earlier Mary Conaway
  (1890–1932, Mitsawokett layer) and must not be touched or merged.
- Exact person-row gates on all eight gated profiles; exact relationship-id sets
  touching 8378, 8380, 8379, 10193, and 10203; the seven pre-existing relationship
  rows (2398, 3255, 3257, 3259, 31685, 31686, 31687) must be present and unchanged
  after the write.
- Name-collision pre-check: no person named "Mary Lizzie Conaway" may exist
  (`persons.name` is UNIQUE); no source may already carry the new title.
- Backup first, single transaction, stop-on-surprise, idempotent re-run
  (a second run reports ALREADY APPLIED and writes nothing).

## Follow-ups recorded in the register

- Rename to her maiden name if a marriage record for Robert James Conaway is read.
- Read the image of William Thomas Conaway's 1970 Delaware death record
  (ark QGNT-ZNB9), so far read only as an index entry.
- The `familysearch_tree` dataset value is new to the sources table.
