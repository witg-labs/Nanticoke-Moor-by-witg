# SPEC — `photo-detach-2`

Execute Jequan's 2026-12-04 ruling on **Ruling Packet 2**: detach **34** misattributed `person_photos` links (21 Class A, 13 Class B) and clear **4** `primary_person_id` pointers in **both** `unified_photo_catalog` and `photo_catalog`. Runs strictly AFTER `taxonomy-migration-2`.

- **Catalog records retained**: No rows are deleted from `unified_photo_catalog` or `photo_catalog` (`2,867 / 2,867` preserved). Only the `34` `person_photos` links and the `4` `primary_person_id` pointers change.
- **Row ID correction documented**: Class B `(7372, 2084)` carries live `person_photos.id = 205453` (`is_primary = 0`); `207453` in the first prompt draft was a prompt typo (`207453` belongs to `(6334, 1269)` and is untouched).
- **4 Pointer Clears (BOTH catalogs: `unified_photo_catalog` AND `photo_catalog`)**:
  - `photo_id = 2164`: `primary_person_id = 5242` → `NULL`
  - `photo_id = 629`: `primary_person_id = 3962` → `NULL`
  - `photo_id = 2084`: `primary_person_id = 7351` → `NULL`
  - `photo_id = 2342`: `primary_person_id = 6334` → `NULL`
- **Zero-photo profiles after detach (6 of 29 affected profiles)**:
  `[2791, 2951, 3962, 4653, 7850, 10440]` (`Thorpe Durham`, `Alexander Ward`, `Robert Bobby`, `Pinkett Davis`, `William Elwood Wilson`, `Eliza Jane Jack Ridgeway`).

## Baseline & Post Gates
- **Order Gate / Baseline (post-`taxonomy-migration-2`)**:
  `persons=3846`, `facts=25906`, `citations=35489`, `relationships=3920`, `sources=2720`, `person_photos=3164`, `unified_photo_catalog=2867`, `photo_catalog=2867`, `fact_quality_flags=79`, `upc_transcription_nonempty=872`, `cemeteries=14`.
- **Expected Post**:
  `person_photos=3130` (`-34`); every other baseline count unchanged (`unified_photo_catalog=2867`, `photo_catalog=2867`, `upc_transcription_nonempty=872`).
- **Expected `APPLIED` line**:
  `APPLIED. 34 links detached, 4 pointers cleared. Post counts: person_photos 3130`

## Safety Gates
1. **Digest integrity**: Verify `entry_digest` (SHA-256) on all 34 links, 4 pointers, and 29 affected profiles before opening the DB for writing.
2. **Backup first**: Copy `--db` to `<db>.bak-photo-detach-2-<timestamp>` beside the DB.
3. **Schema & constraint pre-flight**: Discover columns via `PRAGMA table_info` (including nullable `primary_person_id`), parse `sqlite_master` `CHECK(...)` bodies for `person_photos`, `unified_photo_catalog`, and `photo_catalog`, validate all written values against `CHECK ... IN (...)`, and abort naming any unrecognized constraint touching written columns.
4. **Biographical fingerprints & row verification**: Verify all 29 affected profile fingerprints and all 34 `(row_id, person_id, photo_id, is_primary, confidence_score)` + 4 `(photo_id, pre_primary_person_id)` values across both catalogs before writing; single `BEGIN IMMEDIATE` transaction; idempotent re-run reports `ALREADY APPLIED`.
