# transcription-fix-1

Transcription CORRECTION package, built on the transcription-apply-b8
template. After the b1-b8 apply program completed (PRs #97-#105), the
user spotted a live newspaper transcription that was definitely wrong,
and a two-stage audit followed on 2026-12-04: a zoom-read audit of all
33 sweep-typed newspaper records, then a widened gibberish screen over
all 902 live transcriptions (mechanical screen, 327 flagged, the 150
worst read in zoom: 100 SOUND, 23 ERRORS, 8 NONSENSE, 19 NO TEXT
NEEDED). This package applies the audits' corrections. The corrected
texts are taken VERBATIM from the two registers:

- `transcription-audit-2026-12-04/GIBBERISH_SCREEN.md`
- `transcription-audit-2026-12-04/NEWSPAPER_AUDIT.md`

## What it does

- **33 replacements** — sets BOTH `unified_photo_catalog.transcription`
  and `photo_catalog.transcript` to the register's corrected text:
  - GIBBERISH_SCREEN ERRORS (23): 33, 2515, 2517, 2668, 2894, 2895,
    2896, 2897, 3042, 3067, 3120, 3424, 3426, 3429, 3432, 3435, 3538,
    3571, 3628, 3629, 3630, 3631, 3632.
  - GIBBERISH_SCREEN NONSENSE (8): 23, 25, 27, 28, 29, 30, 1124, 2875.
    Headline: **1124**, the user's sighting — its live text was an
    entirely different Hansor record (Townsend, Delaware) than its
    image (Milan / London Township, Michigan clippings). 23, 25, 27,
    28, 29, 30, 2875 are weathered tombstones whose "transcriptions"
    were watermark fragments; the corrected texts are the partial
    inscriptions the audit read in zoom.
  - NEWSPAPER_AUDIT ERRORS (2): 2273 (one clause misattributing Earl
    Rickman's board election to his father Lewis), 2905 (its text was
    byte-identical to 2903's, including an annotation block that is
    only on 2903's copy).
  - The 12 stub-card ERRORS (3424-3632 group) are no-image Ancestry
    metadata stubs whose live text was a generated skeleton card; the
    corrected texts are faithful cards built from each record's own
    stub metadata.
- **11 clearings** — watermark-only fragment texts the screen verdicted
  NO TEXT NEEDED are set to EMPTY in both tables: 18, 22, 24, 32, 34,
  1312, 1379, 2648, 2806, 2916, 3152.
- **0 title fixes.**
- Non-empty `unified_photo_catalog.transcription` count: **902 -> 891**
  (the 11 clearings; all 33 replacements stay non-empty — asserted at
  build time, none of the corrected texts is empty).
- Expected live result, computed by the b7 rule (already-at-post-state =
  pre_md5 == new_md5 across all 44 records): the set is EMPTY, so the
  line is **"APPLIED. 44 records updated (0 already at post state), 0
  titles corrected."**
- Global baseline (post-b8, re-verified against a fresh live export
  fetched 2026-12-04, 902 non-empty): persons 3846, facts 25906,
  citations 35489, relationships 3920, sources 2720, person_photos
  3209, person_obituaries 122, personas 23477, person_persona_links
  23477, unified_photo_catalog 2886, photo_catalog 2886. All 44 records
  sit at PRESENT pre-state (the bad texts and watermark fragments are
  live today); per-record pre-state md5s were armed from that export.

## Files to remove (PDFs of cleared records)

Five of the cleared records carry a formatted PDF on main (verified via
the GitHub connector against main @ 61144727; the transcriptions folder
holds exactly 748 PDFs, the b1-b8 total):

- `frontend/public/assets/archive_media/transcriptions/1379.pdf`
- `frontend/public/assets/archive_media/transcriptions/2648.pdf`
- `frontend/public/assets/archive_media/transcriptions/2806.pdf`
- `frontend/public/assets/archive_media/transcriptions/2916.pdf`
- `frontend/public/assets/archive_media/transcriptions/3152.pdf`

The other six cleared records (18, 22, 24, 32, 34, 1312) have no PDF on
main (they were sweep-gated or never applied with one). The apply never
touches files: the removals are a separate run-block step (git rm + its
own commit on the branch) AFTER the apply/export commit. No PDF is
generated for a cleared record; the package ships 33 PDFs, one per
replacement (uploading overwrites the 13 same-name PDFs already on main
for records corrected once before).

## Explicitly NOT in this package

- The 8 FILE_MISSING records (3653, 3654, 3656, 3657, 3658, 3661,
  3664, 3665), also verdicted NO TEXT NEEDED: their served "image" is
  the site's own HTML index page and their texts remain unverifiable;
  they ride the pipeline filter retirement item, not this package.
- The 178 flagged-but-unread records in the screen's appendix: no
  verdict, no correction. The 26 garble-signal records among them are
  the first candidates if the screen is extended.

## Gates (apply stops on any surprise)

1. Baseline counts equal the spec's armed baseline (all twelve counts).
2. PDF manifest verified (all 33 PDFs present in the pdf dir, md5 match)
   BEFORE the database is opened for writing.
3. Per-record pre-state for all 44 records: current transcription md5
   equals the armed pre_md5, or already equals the new text/md5
   (idempotent path; for clearings the post state is md5 "NONE").
4. Backup first (`<db>.bak-transcription-fix-1-<timestamp>`), single
   transaction, post-count assertions inside the transaction (only the
   transcription count may move, 902 -> 891; every other count
   byte-identical).

Expected live result: "APPLIED. 44 records updated (0 already at post
state), 0 titles corrected." and upc_transcription_nonempty 891. A
re-run prints "ALREADY APPLIED".

## Files

- `apply_transcription_fix_1.py` -- the apply (default DB path = the PC
  preservation DB; default spec = the spec next to it; default pdf dir =
  `frontend/public/assets/archive_media/transcriptions` resolved from
  the script's own location in the repo).
- `transcription_fix_1_spec.json` -- armed spec (baseline + expected
  post counts, 33 replacement records, 11 cleared records, empty
  untouched and title_fixes lists, files_to_remove list).
- `pdf_manifest.json` -- per-PDF byte counts and md5s (33 replacements).
- `harness_transcription_fix_1.py` -- 22-check harness: builds a mock
  DB with the live schema's relevant constraints, re-arms a TEMP copy
  of the spec from the mock's own pre-state (the shipped spec is never
  modified), assembles a PRISTINE branch-only tree (package files + the
  PDFs at the repo asset path) in a temp location, and invokes the apply
  from that tree exactly as a bare runner in a checkout would (no
  --pdf-dir). Includes an explicit check that all 11 cleared records
  end EMPTY in both tables, two tamper-abort checks (each asserts the
  abort NAMES the tamper), and supports the negative control
  `HARNESS_OMIT_PDF=<file>`, which must FAIL the harness.
- `pdfs/` -- the 33 formatted PDFs (build staging; the branch carries
  them at the asset path above).

## Run order on the PC

1. Harness first: `python harness_transcription_fix_1.py` -- expect
   22/22 PASS.
2. Apply against the live DB (defaults resolve the spec, manifest, and
   PDFs from the checkout).
3. Exporter + stats check: persons 3846, relationships 3920,
   upc_transcription_nonempty 891; photo 1124 carries the corrected
   Hansor text; photo 18's transcription is empty.
4. Commit + push the exporter output (`frontend/public/api` only).
5. PDF removals: `git rm` exactly the 5 files listed above, separate
   commit, push.
