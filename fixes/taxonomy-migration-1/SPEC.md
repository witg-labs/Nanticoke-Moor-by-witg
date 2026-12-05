# taxonomy-migration-1

Taxonomy migration, package 1 of 2: RECATEGORIZATION, plus the 72
RECORD title fixes ruling M4 ships with it. Built from the completed
2026-12-04 mapping (2,886 of 2,886 records carry a ruled category after
rulings M1–M5). Nothing is deleted or merged by this package. Removals
(the 9 RULED9 screen captures) and duplicate merges are migration-2's
work.

FIX ROUND (2026-12-04, after the first live apply aborted): the live
`unified_photo_catalog.category` column carries
`CHECK(category IN ('people', 'documents', 'family_trees', 'tombstones'))`,
which the first build's semantics (category = canonical category mirror)
violated, and which its harness mock omitted. The live DB rolled back
cleanly; no data changed. This build changes the category semantics to
the broad bucket (see below), re-arms the spec, mirrors the CHECK in
the harness mock, and adds a constraint pre-flight to the apply that
validates every armed post value against the live CHECK constraints
before any write.

Sources, all read at build time and armed mechanically (no hand-copied
values):

- `taxonomy-audit-2026-12-04/mapping_register.csv` — pre values for BOTH
  catalogs, all 2,886 records (the PC audit's live register).
- `taxonomy-audit-2026-12-04/mapping_completed.csv` — the per-record
  proposed category and basis. Cross-checked at build time: its upc pre
  values equal the register's for all 2,886 rows (0 mismatches).
- `taxonomy-audit-2026-12-04/FINAL_POOL_READS.md` — the last 98 reads
  (88 assignments; the 10 UNRESOLVED are settled by ruling M5).
- `taxonomy-audit-2026-12-04/title_fixes.csv` — 250 candidate title
  fixes (72 RECORD, 178 COMPOSED).
- `document-sweep/TAXONOMY_DRAFT_2026-12-03.md` — the taxonomy itself,
  the 2026-12-03 rulings Q1–Q4, and migration rulings M1–M5
  (2026-12-04).
- For the title arming: `document-sweep/BATCH*.md` (the sweep verdicts
  for the 7 census sheets), the 65 stubs' own JSON metadata in
  `document-sweep/batch*-images/*.json` (63 on disk; the stubs for
  3481/3578 are quoted verbatim in BATCH4i), and
  `transcription-audit-2026-12-04/GIBBERISH_SCREEN.md` (the corrected
  stub-faithful cards for 12 of the stubs).

## Column semantics after migration

The draft settles the design: "ONE canonical category per record,
replacing the current document_type. The subtype field is retired...
The old top-level category (people / documents / family_trees /
tombstones) is also retired as a classification." The migration
implements that as far as the live schema allows:

- `unified_photo_catalog.document_type` = the canonical category.
- `unified_photo_catalog.subtype` = the canonical category (mirror).
  Retired as an independent classification: it carries no information
  beyond document_type. It is mirrored, not nulled, because live
  consumers still key on it (the exporter's person-photo ordering, the
  current photoVisibility rule) and must keep working until they are
  migrated to document_type in this same run (see Frontend below).
- `unified_photo_catalog.category` = the canonical category's BROAD
  BUCKET, one of 'people', 'documents', 'family_trees', 'tombstones',
  per the bucket table below. The draft wanted this field abolished as
  a classification, but the live column carries
  `CHECK(category IN ('people', 'documents', 'family_trees',
  'tombstones'))`: the bucket vocabulary is the only vocabulary the
  column accepts, so the bucket is what the field now honestly carries
  — derived from the canonical category by a fixed table, never set
  independently. `surnames.json` category_counts and the portal
  payloads therefore keep reporting the four buckets (now correctly
  derived), while kind-level truth lives in document_type.
- `photo_catalog.document_type` = the canonical category.
- `photo_catalog.subtype` = the canonical category (mirror).
  (`photo_catalog` has NO category column; the apply asserts its absence
  and aborts if the live schema has grown one.)

### The bucket table (all 77 values)

Derived from the draft's section structure (its categories were
designed against these buckets) under four rules: pedigree_chart and
the family-tree kinds → family_trees; tombstone/cemetery kinds →
tombstones; document and record kinds → documents; photographs of
people → people. The draft's "Photographs and graphics" section (I)
holds the non-people photographs; those take the catalog's photograph
bucket, 'people' (see judgment calls).

- **people (11):** portrait_photo, group_photo, church_building_photo,
  historical_marker_photo, object_photo, composite_image,
  photo_identification_key, scene_photograph, building_photograph,
  artwork_image, sign_photograph
- **family_trees (2):** pedigree_chart, research_diagram
- **tombstones (4):** tombstone_photo, cemetery_sign_photo,
  cemetery_record_book_page, memorial_wall_photo
- **documents (60):** death_certificate, death_certification_letter,
  birth_certificate, delayed_birth_certificate, birth_register_page,
  death_register_page, birth_index_page, marriage_certificate,
  marriage_license, marriage_bond, marriage_return,
  marriage_register_page, marriage_index_page, ss5_application,
  ssdi_index_record, census_sheet, state_census_sheet,
  census_research_abstract, cmsr_page, military_discharge_certificate,
  descriptive_book_page, pension_file_paper, draft_registration_card,
  last_will_testament, probate_administration_paper,
  will_record_index_page, land_deed, survey_plat, indenture,
  orphans_court_record, tax_list, bible_record_page, bible_title_page,
  bible_front_matter_page, bible_entry_transcript, baby_book_page,
  funeral_program, memorial_card, funeral_notice_card,
  funeral_register_page, newspaper_obituary, newspaper_article,
  published_plate_page, journal_article_page, magazine_page,
  book_cover, published_book_page, compiled_genealogy, research_notes,
  letter, receipt, diploma, school_record_page, event_flyer,
  church_directory_page, press_release_caption_sheet, map_printed,
  map_screenshot, web_screenshot, no_image_index_stub

Judgment calls (bucket decided where the draft gives no explicit
placement; each is named, none is silent):

- **memorial_wall_photo → tombstones.** The M5 category (engraved
  memorial name-wall close-ups, photos 2701/3107) postdates the draft.
  A memorial wall is a cemetery/memorial artifact, kin to the draft's
  section F (Cemetery records and photographs); its two records
  currently sit in 'people', but no person is pictured — the bucket
  follows the artifact, not the legacy filing.
- **cemetery_record_book_page → tombstones.** Draft section F is the
  cemetery section and the cemetery rule governs, even though all 12
  records currently sit in 'people'.
- **baby_book_page → documents.** Draft section E groups it with the
  Bible and family-register pages (a handwritten family-record page is
  a document kind, like bible_record_page); both its records currently
  sit in 'documents'. It is not a tree kind despite arriving under the
  old family_tree value.
- **church_building_photo, historical_marker_photo, object_photo,
  composite_image, photo_identification_key, scene_photograph,
  building_photograph, artwork_image, sign_photograph → people.** The
  draft's section I is "Photographs and graphics": these are
  photographs, and 'people' is the bucket the catalog has always used
  for photographs generally (the modal current bucket for every one of
  these kinds). The minority of church/marker records currently in
  'tombstones' arrived there via the cemetery_memorial subtype, which
  the draft itself corrects (a church sign is not a cemetery sign).
- **map_printed, map_screenshot, web_screenshot → documents.** The
  draft's section J groups maps and captures with trees, but as kinds
  they are documents (a printed reference map, a map image, a page
  capture); their current buckets are the noise the draft flags in
  hard case 11 (maps filed under 'tombstones').
- **survey_plat → documents.** Draft section D (court, probate, land):
  a drawn plat is a land document, including the one cemetery section
  plat (3199).
- **no_image_index_stub → documents.** All 140 stub records currently
  sit in 'documents' (140/140), and a stub is an index record for a
  document; the holding class takes that bucket.

Bucket moves (a record whose post bucket differs from its current
bucket; the change is deliberate and counted, over the 2,877 migrated
records; the 9 excluded records do not move): **418 total** —
people→documents 258, people→tombstones 105, people→family_trees 31,
documents→people 9, tombstones→people 7, tombstones→documents 5,
documents→tombstones 2, documents→family_trees 1. Post-migration bucket
distribution over the full 2,886-row catalog: documents 800,
family_trees 414, people 1,515, tombstones 157.

No other column is touched, with ONE exception: the 72 armed title
fixes write `photo_catalog.title_or_caption` (only that column; see
Title fixes below). Transcriptions, `subject_names`, and filenames are
byte-identical after the apply; the apply asserts the whole-catalog
transcription fingerprint is unchanged inside its transaction. Note
the deliberate narrowing against the b-program precedent: b1/b2 set
BOTH `title_or_caption` and `upc.subject_names` for their title fixes;
this package writes `title_or_caption` only, because the exporter's
title COALESCE reads `photo_catalog.title_or_caption` first, and
`subject_names` is the archive's subject label, not a title.

Resolution mix for the 2,877 migrated records: SWEEP verdicts 750,
VALUE_RULE 1,523, ruled_R2_stub 132, documented_spec_verdict 10,
M1 363, FINAL_POOL_READ 88, M5 10, M2 1.

## Excluded and deferred

- **The 9 RULED9 screen captures** (295, 296, 1000, 1001, 1002, 2014,
  2609, 2610, 3069) are EXCLUDED from recategorization. The apply
  verifies each one still sits at its armed pre values and leaves it
  byte-identical. Removal executes in migration-2 (the audit's
  hard-delete vs export-suppression question is migration-2's to
  settle; this package takes no position by touching them).
- **Duplicate-merge pairs**: BOTH members are recategorized normally
  here; the merges themselves are migration-2. Pairs (from
  duplicates.csv): 2638/3396, 2995/2997, 3536/3542, 3434/3704,
  2822/2823, 3078/3064, 3574/3442, 3642/3640. Photos 2903/2905 are
  recategorized (both newspaper_article) and, per ruling M3, are NOT a
  merge pair at all: two different physical copies, both kept. The
  UNPROVEN Gould Bible candidates (2615/2864, 2617/2865) are not pairs;
  each is recategorized on its own mapping.
- **Title fixes — the 72 RECORD rows, ARMED (ruling M4).** Ruling M4
  ships the 72 RECORD rows of title_fixes.csv and parks the 178
  COMPOSED rows. The register arms NO post title for the 72
  (`proposed_title` is empty for all 72 RECORD rows; it is populated
  for only 10 rows in the whole file, all COMPOSED), so the post
  titles were derived from the records themselves, never composed
  from general knowledge. All 72 are armed in the spec's title_fixes
  section with `arming_status: "ARMED"` and a `source_class`;
  `title_fixes_deferred` is empty.
  - **7 census sheets (source_class `sweep_verdict`)**: photos 3385,
    3386, 3571, 3668, 3669, 3672, 3673. The sweep verdicts (BATCH2a,
    BATCH2c, BATCH2d) record the correct household heads; the post
    title keeps the sweep-confirmed census year and catalogued person
    and adds the sweep-stated place (e.g. photo 3385 becomes "1940
    Federal Census - Charles Davis Household, Sussex County,
    Delaware").
  - **65 no-image stubs (source_class `stub_metadata`)**: each stub's
    own JSON metadata (collection_title, citation, and its stated
    fields — person, record kind, dates as the stub states them)
    supplies the title, cross-checked against the stub's sweep
    section and, for 12 of them, the GIBBERISH_SCREEN corrected
    cards. Examples: photo 3578's WWII draft card is titled for its
    registrant Harry Edward Davis, not for the wife Ethel named in
    its pre title; photos 3444/3478 follow their stub citations (VA
    BIRLS death file), which govern over BATCH3e's looser SSDI
    wording; photo 3469's stub metadata governs over BATCH2c's "son
    of Bertha" slip (her stub names the head George C. Williams).
    Where a stub names nothing beyond an index citation (3420, 3421,
    3423, 3425), the title uses the sweep's own verbatim
    characterization of the record.
  The apply classifies each armed title as pre (to write) or post
  (already applied), aborts naming the record on any other live
  value, writes the post titles to `photo_catalog.title_or_caption`
  inside the same transaction, and verifies all 72 at post state
  before committing. Each armed entry carries the same sha256
  `entry_digest` tamper gate as the records. The 178 COMPOSED ids
  are carried in the spec as `title_fixes_parked_composed_ids`;
  nothing about them is verified or written.

## Draft-vs-mapping divergences, flagged not papered over

1. **Stub provisional kind.** Draft §71 says a no-image record gets the
   holding class `no_image_index_stub` "plus a provisional kind taken
   from its index text." The completed mapping assigns stubs only
   `no_image_index_stub`; it never recorded a per-record provisional
   kind. This package implements the mapping: the 140 stubs
   (132 ruled_R2_stub + 8 sweep FILE_MISSING records) carry
   `no_image_index_stub` alone. If the provisional kind is wanted, it
   needs its own arming pass; it is not recoverable from the mapping.
2. **Title register arming — RESOLVED by the arming pass** (above):
   the register carries no post titles for the 72, so they were
   derived from the records themselves under ruling M4 (sweep
   verdicts for the 7 census sheets, stub metadata for the 65
   stubs). Two source conflicts were resolved in favor of the stub's
   own metadata over the sweep prose: 3444/3478 (stub citation says
   VA BIRLS; BATCH3e said SSDI) and 3469 (stub names the head George
   C. Williams; BATCH2c's "son of Bertha" was a slip).
3. **Category semantics — the draft's design overridden by the live
   schema (fix round).** The draft retires the top-level category as a
   classification, and the first build implemented that by mirroring
   the canonical category into `unified_photo_catalog.category`. The
   live column carries `CHECK(category IN ('people', 'documents',
   'family_trees', 'tombstones'))`, so the mirror semantics are
   illegal there and the first live apply aborted on the constraint
   (the DB rolled back cleanly). The field therefore keeps the bucket
   vocabulary, re-derived from the canonical category by the fixed
   bucket table above. Abolishing the bucket would require a schema
   migration (table rebuild) that no ruling has called for; it is not
   smuggled into this package.

## Post-migration photoVisibility hide rule

Current rule (`frontend/src/utils/photoVisibility.js`):
`photo.subtype === 'pedigree_chart'`. After migration the subtype is a
mirror, and the surname payload carries no subtype field at all (the old
rule silently never fired there). The rule MUST key on the canonical
field:

```js
export function isHiddenTreePhoto(photo) {
  return !!photo && photo.document_type === 'pedigree_chart';
}
```

Post-migration hidden set: **413 records** (every record whose canonical
category is pedigree_chart), against 363 hidden today. Diff, computed
from the armed spec:

- **Newly hidden: 50.** Nineteen are the sweep-read charts of the
  tree-hide follow-up 22 (615, 912, 1266, 1626, 1835, 1919, 2046, 2218,
  2222, 2308, 2322, 2362, 2364, 2392, 2472, 2479, 2491, 2495, 3148);
  the other **31 were NOT in the follow-up set** — they are the
  final-pool family_tree remainder, read image-by-image on 2026-12-04
  and all found to be pedigree charts or Mitsawokett family group
  sheets: 78, 94, 112, 117, 131, 133, 155, 158, 251, 282, 333, 482,
  575, 694, 860, 954, 955, 1021, 1651, 2163, 2183, 2289, 2353, 2368,
  2676, 2713, 2990, 3005, 3006, 3066, 3103.
- **Follow-up records that stay VISIBLE: 3.** Photo 1376
  (research_diagram) and photos 3051, 3052 (baby_book_page) were in the
  tree-hide follow-up 22, but they are not pedigree charts, so the new
  rule does not hide them. That follows the draft (the hide targets
  pedigree charts; a parentage-argument diagram and baby-book pages are
  different kinds). Named here so the change of coverage is a decision
  on record, not a side effect: if they should hide too, that is a
  separate ruling.
- **No longer hidden: 0.** Every record hidden today (subtype
  pedigree_chart, 363) is in the post set by ruling M1.

## Frontend requirements (same PR, PC run)

The new vocabulary must land with the data; the site must never serve
the new document_type values against the old lists.

1. `frontend/src/utils/photoVisibility.js` — replace the subtype check
   with the document_type check above.
2. `frontend/src/components/PhotoGallery.jsx` and
   `frontend/src/components/SurnamePortalView.jsx` — replace the
   PHOTOGRAPHIC_TYPES / DOCUMENT_TYPES constants (wherever they are
   defined — per-file or shared module, update every definition) with
   exactly:

   PHOTOGRAPHIC_TYPES (14 — photo modal):
   portrait_photo, group_photo, tombstone_photo, cemetery_sign_photo,
   church_building_photo, historical_marker_photo, object_photo,
   composite_image, photo_identification_key, scene_photograph,
   building_photograph, artwork_image, memorial_wall_photo,
   sign_photograph

   DOCUMENT_TYPES (62 — document viewer):
   death_certificate, death_certification_letter, birth_certificate,
   delayed_birth_certificate, birth_register_page, death_register_page,
   birth_index_page, marriage_certificate, marriage_license,
   marriage_bond, marriage_return, marriage_register_page,
   marriage_index_page, ss5_application, ssdi_index_record,
   census_sheet, state_census_sheet, census_research_abstract,
   cmsr_page, military_discharge_certificate, descriptive_book_page,
   pension_file_paper, draft_registration_card, last_will_testament,
   probate_administration_paper, will_record_index_page, land_deed,
   survey_plat, indenture, orphans_court_record, tax_list,
   bible_record_page, bible_title_page, bible_front_matter_page,
   bible_entry_transcript, baby_book_page, cemetery_record_book_page,
   funeral_program, memorial_card, funeral_notice_card,
   funeral_register_page, newspaper_obituary, newspaper_article,
   published_plate_page, journal_article_page, magazine_page,
   book_cover, published_book_page, compiled_genealogy, research_notes,
   letter, receipt, diploma, school_record_page, event_flyer,
   church_directory_page, press_release_caption_sheet, pedigree_chart,
   research_diagram, map_printed, map_screenshot, web_screenshot

   The two lists together cover all 76 canonical categories exactly
   once. `no_image_index_stub` is in NEITHER list, deliberately: a stub
   has no image and must not open either viewer as if it were the
   document it indexes (draft §71).
3. In both components, DELETE the `|| photo.category === 'documents'`
   fallback in the isDoc expression: after migration `category` holds
   the broad bucket, a coarser axis than kind; whether a record opens
   in the document viewer is a property of its document_type, and the
   lists above are exhaustive over image-bearing kinds. A bucket-based
   fallback would misroute by bucket instead of by kind.
4. Known consequence to verify in the same pass: category tabs/filters
   keyed on the old values ('people', 'documents', 'family_trees',
   'tombstones') keep working, because `category` remains the 4-value
   bucket by design (the live CHECK requires it) — but the bucket
   contents are now honestly derived: family_trees = pedigree_chart +
   research_diagram; tombstones includes cemetery_record_book_page and
   memorial_wall_photo; documents includes the no-image stubs.
   SurnamePortalView's `p.category === 'family_trees'` tree filter
   therefore still matches (the pedigree charts it catches are hidden
   by photoVisibility regardless; the research diagram stays visible
   and matches, which is correct for a tree filter). Any filter that
   needs kind precision must key on document_type, not category.

## Gates (apply stops on any surprise)

1. Spec integrity: every record entry's `entry_digest` (sha256 over its
   armed pre+post values) verifies before the DB is opened for writing.
   A tampered spec aborts NAMING the tampered photo_id.
2. Schema discovery: both catalogs exist with the expected columns;
   photo_catalog must NOT have a category column.
3. Baseline counts equal the armed baseline (all twelve): persons
   3846, facts 25906, citations 35489, relationships 3920, sources
   2720, person_photos 3165, person_obituaries 122, personas 23477,
   person_persona_links 23477, unified_photo_catalog 2886,
   photo_catalog 2886, upc_transcription_nonempty 891.
4. Constraint pre-flight (fix round): before any write, the apply reads
   sqlite_master for both catalog tables, extracts every CHECK
   constraint of the form `column IN (...)` on the columns it writes
   (upc document_type/subtype/category; pc document_type/subtype), and
   validates EVERY armed post value against them. A violation aborts
   NAMING the column, the constraint, and the first offending
   photo_id. A CHECK in any other form that touches a written column
   aborts as unrecognized — the apply never proceeds blind past a
   constraint it does not understand. (This gate exists because the
   first build's harness mock omitted the live category CHECK and the
   apply met it live instead.)
5. Per-record state for all 2,877 records: live values equal the armed
   pre values (to write) or the armed post values (already migrated);
   anything else aborts naming the record. Photo 3708's live
   photo_catalog document_type/subtype are NULL and are armed as such.
6. The 9 excluded records sit exactly at their armed pre values; each
   of the 72 armed title fixes sits at its armed pre title (to write)
   or its armed post title (already corrected); any other live title
   aborts naming the record.
7. Backup first (`<db>.bak-taxonomy-migration-1-<timestamp>`), single
   transaction; inside it: every record verified at post values, all
   72 titles verified at post titles, the 9 excluded verified
   unchanged, the transcription fingerprint verified unchanged, and
   all twelve counts verified equal to the baseline (this package
   moves NO count).

Expected live result, computed from the armed spec (already-at-post =
armed post values byte-identical to live stored values, counted across
BOTH catalogs). Under the bucket semantics the set is no longer empty:
photos 3021 and 3022 (death_certificate) and 3651 and 3652 (the
land_deed pair) already carry the canonical category in every written
field of both catalogs, bucket included, so they classify as already
at post state:

**"APPLIED. 2873 records updated (4 already at post state), 72 titles
corrected, 0 title fixes deferred."**

A re-run prints "ALREADY APPLIED. 2877/2877 records at post state;
counts match. No changes made."

## Files

- `apply_taxonomy_migration_1.py` — the apply (default DB path = the PC
  preservation DB; default spec = the spec next to it).
- `taxonomy_migration_1_spec.json` — armed spec: baseline + expected
  post counts (identical; no count moves), 2,873 record entries to
  write plus the 4 already-at-post-state entries (3021, 3022, 3651,
  3652) with per-catalog pre/post values and entry digests, the bucket
  table (all 77 values) and the bucket-move counts (418, by pair), the
  9 excluded RULED9 entries, the 72 armed title fixes (pre + post
  titles, source class, entry digests), the empty
  title_fixes_deferred list, the 178 parked COMPOSED ids, and the
  computed hidden-set diff.
- `harness_taxonomy_migration_1.py` — harness: mock DB mirroring the
  live catalog schemas and EVERY live constraint (unique constraints
  AND the upc.category CHECK), built at full catalog size from the
  shipped spec's armed pre values (including the live NULL shapes);
  re-arms a TEMP spec copy from the mock and requires it to equal the
  shipped spec; assembles a PRISTINE branch-only tree and invokes the
  apply from it, once with the re-armed spec and once bare (no
  --spec); verifies all 2,877 records at post values including bucket
  categories and the post-apply bucket distribution against the SPEC;
  six tamper-abort checks (three classification, three title:
  pre-value digest, post-value digest, and a re-digested pre value
  caught by the live-state gate), each asserting the abort NAMES the
  tamper; a pre-flight proof (a mock variant with an additional
  unexpected CHECK on upc.subtype must abort the apply in pre-flight,
  naming the constraint, writing nothing); negative control
  `HARNESS_OMIT_FILE=<file>`, which must FAIL the harness.
- `package_manifest.json` — md5s of the package files.

## Run order on the PC

1. Frontend edits (above) on branch `fix/taxonomy-migration-1`.
2. Harness: `python harness_taxonomy_migration_1.py` — expect all
   checks PASS, final line "HARNESS COMPLETE: N/N checks passed".
3. Apply against the live DB (defaults resolve the spec beside the
   script). Expect the APPLIED line above, verbatim in its counts.
4. Exporter + spot checks: stats.json unchanged (persons 3846,
   relationships 3920); photos.json carries 2,886 records with the new
   document_type vocabulary; photo 3148 exports as pedigree_chart;
   photo 3708 exports as portrait_photo; a RULED9 record (e.g. 1000)
   exports with its OLD values untouched; surnames.json category_counts
   keys are the four buckets with the post-migration distribution
   (documents 800, family_trees 414, people 1,515, tombstones 157);
   title spot checks: photo 3571
   exports titled "1850 Federal Census - Boen Clark Household, Indian
   River Hundred, Delaware" and photo 3385 "1940 Federal Census -
   Charles Davis Household, Sussex County, Delaware".
5. Commit + push: package folder, frontend edits, and the exporter
   output (`frontend/public/api` only) on the one branch.
