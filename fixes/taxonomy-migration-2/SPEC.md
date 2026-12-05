# SPEC — taxonomy-migration-2 (screen-capture removals + duplicate merges)

Second migration of the photo taxonomy program. Migration-1 (live
2026-12-04, PR #110) recategorized all 2,886 catalog records onto the
canonical categories. This package executes the two structural rulings
that migration-1 deliberately left out:

- **R1 — screen captures are REMOVED from the catalog** (ruling of
  2026-12-03, recorded in TAXONOMY_DRAFT_2026-12-03.md): the 9 ruled
  records are deleted from the database catalogs and their image
  files are removed from the repo in the same PR.
- **R3 — duplicate images of the same page MERGE into one record**
  (same ruling): 10 pairs retire one record each into the survivor
  chosen from the arming audit + PAIR_READS.md image verdicts. The
  retired record's links re-point to the survivor; the retired rows
  are preserved verbatim in RETIRED_RECORDS.md, never silently
  deleted.

**Photos 2903 and 2905 are NOT in this package.** Ruling M3
(2026-12-04) keeps both: they are two different physical copies of
the Perry Hughes article (2903 annotated in red ink, 2905 the clean
copy). The R3 merge ruling does not apply to them.

Armed from: the migration-2 arming audit
(`AUDIT_OUTPUT_migration2_arming.txt`, branch
`chore/taxonomy-migration-2-arming-audit` @
`1dc39a5f36dad09938808975f16fc0e44349e19f`, run against the
post-migration-1 live DB), `register_removals.csv`,
`register_duplicates.csv`, and `PAIR_READS.md` (image verdicts for
the four contested pairs). Every armed value in
`taxonomy_migration_2_spec.json` was parsed mechanically from the
audit output; nothing was hand-copied. Baseline = post-migration-1
live counts (persons 3846, unified_photo_catalog 2886,
photo_catalog 2886, person_photos 3165, non-empty upc
transcriptions 891).

## What the apply does (one transaction, backup first)

### Removals (R1) — 9 records

295, 296, 1000, 1001, 1002, 2014, 2609, 2610, 3069. For each: delete
its auxiliary rows (below), then delete the row from
`unified_photo_catalog` AND `photo_catalog`. The audit verified for
all 9: 0 person_photos rows, `primary_person_id` NULL in both
catalogs, and zero references from any other catalog row by
sha256_hash, local_image_path, normalized_filename, canonical_photo_id,
or duplicate_cluster_id.

### Merges (R3) — 10 pairs

| Pair | Retired → Survivor | Basis | Texts |
|---|---|---|---|
| P01 | 2638 → 3396 | Same 1930 census page (Sheet 11-B, ED 3-36); 3396 is the better scan and the linked record | **TEXT CARRY** (below) |
| P02 | 2995 → 2997 | Same page, two scans; 2997 is the larger scan (2,685,751 vs 324,442 bytes) | Survivor keeps its 517; retired 520 preserved in register |
| P03 | 3536 → 3542 | Same page, two scans (audit P03) | Identical texts (1,196) |
| P04 | 3434 → 3704 | Same page, two scans; links on both sides | Identical texts (1,543) |
| P05 | 2822 → 2823 | Same page, two scans | Identical texts (1,797) |
| P06 | 3078 → 3064 | Pair read: 3078 is a cropped enlargement of entry 98 out of 3064's full Boston marriage register page | Survivor keeps its 4,063; retired 275-char strip text in register |
| P07 | 3574 → 3442 | Stub-vs-image pair: 3442 is the image side | Stub's 572-char card text does NOT carry; preserved in register; survivor keeps 1,525 |
| P08 | 3642 → 3640 | Stub-vs-image pair: 3640 is the image side | Stub's 571-char card text does NOT carry; preserved in register; survivor keeps 2,154 |
| P09 | 2615 → 2864 | Pair read: SAME Gould Bible Births page (identical X cross-out, same entries); 2864 is the color full-page photo | **Variant readings**: survivor keeps its 1,137-char reading; the retired 1,174-char reading is a second reading of the same page and is preserved in the register |
| P10 | 2617 → 2865 | Pair read: SAME Gould Bible Marriages page; 2865 is the color full-page photo | **Variant readings**: survivor keeps its 472; retired 317 preserved in the register |

Per pair, inside the transaction:

1. **Text carry (P01 only — the one text-carry merge).** Photo 3396's
   transcription is REPLACED by retired photo 2638's fuller verified
   text (2,223 chars) in BOTH catalogs (`upc.transcription` and
   `pc.transcript`). The pair read established the same page, with
   3396's own 288-char text covering only the first household. Both
   texts are printed in RETIRED_RECORDS.md (the carried text as the
   retired record's own text; the replaced 288-char text under
   "Survivor's replaced 288-char text").
2. **Person links re-point by row id** (accounting below). If the
   same person already holds a row on the survivor, the retired row
   is DELETED as a duplicate instead of moved, and noted.
3. **Tombstone links** re-point the same way (armed live set is
   EMPTY — see the waiver below).
4. **Auxiliary rows on the retired record are deleted with it**
   (enumerated below, preserved verbatim in RETIRED_RECORDS.md).
   The survivor's own auxiliary rows are verified byte-identical
   before and after.
5. The retired row is deleted from both catalogs.

### Per-pair person_photos accounting — all 7 rows in scope

The audit found exactly 7 person_photos rows across all 20 merge
records. Every one is accounted for by row id:

| Row id | On | Person | Action |
|---|---|---|---|
| 208132 | 3396 (survivor P01) | 10813 | untouched |
| 208167 | 3434 (retired P04) | 8158 Hersel R. Davis | **MOVE to 3704** |
| 208448 | 3704 (survivor P04) | 8589 | untouched |
| 208304 | 3574 (retired P07) | 8192 Ethel Gwendolyn Clark | **MOVE to 3442** |
| 208175 | 3442 (survivor P07) | 8159 | untouched |
| 208288 | 3642 (retired P08) | 8575 Charles Davis Jr | **DELETE AS DUPLICATE** — survivor 3640 already holds row 208286 for the same person |
| 208286 | 3640 (survivor P08) | 8575 Charles Davis Jr | untouched |

Totals: **2 moved, 1 deleted as duplicate, 4 untouched.**
person_photos 3165 → **3164** (exactly −1, the P08 duplicate).

### Auxiliary references and their handling

Deleted WITH their record (each preserved verbatim in
RETIRED_RECORDS.md):

- Removals: 295 photo_surnames (295,Carney,1) + face_embeddings 278;
  296 (296,Carney,1) + face_embeddings 279; 1000 (1000,Loatman,0);
  1001 (1001,Loatman,0); 1002 (1002,Loatman,0); 2014 (2014,Pierce,1)
  + (2014,William,0); 2609 face_embeddings 1636; 2610 face_embeddings
  1637; 3069 document_records 322 + (3069,Pierce,0).
- Retired merge records: 2638 document_records 512; 2995 document_records
  618 + photo_surnames (2995,Cork,0), (2995,Munce,0), (2995,Sarah,0);
  3536 (3536,Davis,1); 3434 (3434,Davis,1) + face_embeddings 2863
  (person 8158 — the face row dies with the record; the person's link
  survives via moved row 208167); 2822 document_records 137; 3078
  document_records 330 + (3078,Pierce,0); 3574 (3574,Davis,1); 3642
  (3642,Davis,1); 2615 document_records 496 + (2615,Gould,0); 2617
  document_records 498 + (2617,Gould,0).

**Primary pointers.** Retired records 3434, 3574, 3642 carry a
non-NULL `primary_person_id` (8158, 8192, 8575 respectively) in both
catalogs. The pointer is a field of the deleted row and dies with it;
it is NOT transferred to the survivor (each survivor keeps its own
armed pointer: 3396→10813, 3704→8589, 3442→8159, 3640→8575). Each
affected person keeps their connection to the surviving record
through the person_photos accounting above (8158 and 8192 via moved
rows; 8575 via its pre-existing row 208286 on the survivor). Records
3536/3542 both name "Amanda Jackson" as primary_person_name with a
NULL id on both sides; nothing to transfer.

**Within-row references.** `canonical_photo_id` is the record itself
or NULL for all 29 records. `duplicate_cluster_id` is non-null only
on retired 2995 (`cluster_2e57d6f97343`, its own hash prefix; no
other row shares it). The apply's reference pre-flight scans for any
SURVIVING row referencing a deleted photo via canonical_photo_id or
a shared duplicate_cluster_id and aborts naming it (armed
expectation: zero).

**Tombstone waiver (stated, not silent).** `tombstone_cemetery_links`
carries ZERO rows on all 29 involved records (audit-verified), so no
live tombstone re-point exists to arm. The apply implements the
re-point and duplicate-delete paths generically from the spec's
`tombstone_actions`, and the harness exercises both paths on
synthetic pairs (SYN1 move, SYN2 duplicate), including the
person-link duplicate case. Note the table's shape: `photo_id` is
its PRIMARY KEY, so a record holds at most one tombstone link.

## Safety shape (migration-1 standard, carried over)

- Backup-first, single transaction, idempotent: a full re-run prints
  ALREADY APPLIED and changes nothing; a partial re-run classifies
  each record pre/post and counts already-at-post honestly.
- Every spec entry carries an `entry_digest` (sha256 over the armed
  entry), verified before the DB is opened for writing.
- **Constraint pre-flight**: parses sqlite_master CHECK bodies for
  every table written to or deleted from; validates every armed
  written value (survivor ids written to person_photos.photo_id, the
  carried text written to both transcription columns) against
  CHECK ... IN (...) constraints on the written columns; aborts
  NAMING any CHECK in another form that touches a written column.
  (This is the gate migration-1's first live run taught: the live
  `upc.category` CHECK that its harness mock had omitted.)
- **Reference pre-flight**: before writing, every record's FULL
  reference set is verified against the armed spec — catalog rows
  byte-equal to the armed pre rows in both catalogs, every
  person_photos / tombstone / auxiliary row armed by row identity,
  zero surviving-row canonical/cluster references — and any unarmed
  reference aborts the run NAMING the record. No silent orphans.
- The count gate accepts each count at its armed baseline OR armed
  post value (this package changes counts; per-record classification
  decides what still has to move) and the final verification inside
  the transaction requires the exact post counts.

## Expected post counts (arithmetic stated)

- unified_photo_catalog: 2886 − 9 removals − 10 retired = **2867**
- photo_catalog: 2886 − 9 − 10 = **2867**
- person_photos: 3165 − 1 (the P08 duplicate row 208288; the 2 moves
  are count-neutral) = **3164**
- Non-empty upc transcriptions: **891 − 9 − 10 = 872.** All 9
  removals and all 10 retired records carry non-empty text, and
  their texts leave with them. The P01 text carry moves no count:
  3396 stays non-empty (its 288-char text is replaced by 2638's
  2,223-char text, which was already counted on the retired side).
  No other record's text changes.
- Unchanged: persons 3846, facts 25906, citations 35489,
  relationships 3920, sources 2720, person_obituaries 122, personas
  23477, person_persona_links 23477, fact_quality_flags 79,
  cemeteries 14.

## Predicted apply output (fresh live run)

    APPLIED. 19 records deleted (9 removals, 10 merge retirements), 0 already at post state, 2 person_photos rows re-pointed, 1 duplicate person_photos rows deleted, 0 tombstone links re-pointed, 0 duplicate tombstone links deleted, 1 transcriptions carried. Post counts: {"persons": 3846, "facts": 25906, "citations": 35489, "relationships": 3920, "sources": 2720, "person_photos": 3164, "person_obituaries": 122, "personas": 23477, "person_persona_links": 23477, "fact_quality_flags": 79, "cemeteries": 14, "unified_photo_catalog": 2867, "photo_catalog": 2867, "upc_transcription_nonempty": 872}

Full re-run:

    ALREADY APPLIED. 19/19 records at post state (9 removals, 10 merges); counts match. No changes made.

## Repo files removed in the same PR (git rm — the apply touches only the DB)

The 9 removal records' image files (from each record's armed
`local_image_path`, under `frontend/public/`):

- assets/archive_media/people/Carney_Seth_Abdul_Hakim_1.jpg (photo 295)
- assets/archive_media/people/Carney_Seth_Abdul_Hakim_2.jpg (photo 296)
- assets/archive_media/people/Free_Find_Glendon_Loatman_1.jpg (photo 1000)
- assets/archive_media/people/Free_Find_Glendon_Loatman_2.jpg (photo 1001)
- assets/archive_media/people/Free_Find_Glendon_Loatman_3.jpg (photo 1002)
- assets/archive_media/people/Pierce_William_Sojourner_Article_2.jpg (photo 2014)
- assets/archive_media/people/Page_Example_1.jpg (photo 2609)
- assets/archive_media/people/Page_Example_2.jpg (photo 2610)
- assets/archive_media/people/Pierce_Phillip_Smiths_Child.jpg (photo 3069)

The 10 retired merge records' image files STAY in the repo (only
their catalog records retire; the files remain the surviving
record's duplicate-scan evidence and stay reachable by path). They
are listed in the spec's per-pair entries and in RETIRED_RECORDS.md.

## Run order (PC)

1. `python3 fixes/taxonomy-migration-2/harness_taxonomy_migration_2.py`
   — expect `HARNESS COMPLETE: 26/26 checks passed`.
2. `python3 fixes/taxonomy-migration-2/apply_taxonomy_migration_2.py`
   against the live DB — expect the APPLIED line above, verbatim.
3. Re-run the exporter; spot checks: photos.json holds 2,867
   records; photo 3396 carries the 2,223-char text; none of the 19
   deleted ids appear; person 8575 shows exactly one link (to photo
   3640); stats.json still reads persons 3846 / relationships 3920;
   live non-empty transcription count 872.
4. `git rm` the 9 files above; commit the package files, the export,
   and the file removals on branch `fix/taxonomy-migration-2`; push.
