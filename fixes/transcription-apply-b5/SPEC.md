# Package transcription-apply-b5 — Batch 4c document_page + 4d tombstone transcriptions

Built 2026-12-04. Branch: `fix/transcription-apply-b5`. Folder: `fixes/transcription-apply-b5/`.

## What this package does

Applies the 2026-12-03 document-text verification sweep's batch 4c and 4d
verdicts (50 document_page records + 45 tombstone records) to the live
catalog:

- **81 records** (37 CORRECTED + 44 CREATED):
  `unified_photo_catalog.transcription` is set to the sweep's verified text
  and `photo_catalog.transcript` is set to the same value so the
  exporter-read table and its shadow stay in sync. The exporter reads
  transcription text ONLY from `unified_photo_catalog.transcription`
  (audit, exporter lines 192/269/554/569).
  - **Verdict counts, cross-checked mechanically:** batch 4c's own header
    tally and closing summary both read VERIFIED 0 / CORRECTED 6 / CREATED
    44 / NOT VERIFIABLE 0, and the extractor's per-section tally agrees
    exactly (the summary's named CORRECTED set {1628, 1933, 1935, 1939,
    3662, 3663} matches the extracted set). Batch 4d's closing summary
    reads VERIFIED 0 / CORRECTED 31 / CREATED 0 / NOT VERIFIABLE 14 and
    the extractor agrees. The audit cross-tab is perfect across all 95:
    every CORRECTED record sits at pre-state PRESENT, every CREATED record
    at NONE, and every NOT VERIFIABLE record at PRESENT.
  - **Text extraction (the b5 files carry no blockquotes):** batch 4c's
    texts are prose-embedded, so the applied text is the section's
    transcription bullet joined and stripped of only its verdict clause
    (and, for CORRECTED records, of the stored-defect description, cut at
    the sweep's own content marker); the sweep's structural lead-ins
    (Heading:/Captions:/Body text (full-substance summary): etc.) are
    preserved verbatim. Photo **2823** is a duplicate scan of 2822 and the
    sweep gives it no text of its own ("Text identical to 2822"); its
    applied text is 2822's, asserted byte-identical by construction.
    Batch 4d's texts are the backtick-quoted inscription lines of each
    transcription bullet, backticks stripped, with the sweep's note lines
    that follow an inscription block (epitaph and obscured-surname notes
    on 39/40, the worn-letter note on 2677, the adjacent-stone note on
    2702) kept verbatim. Photo 2872's verdict is CORRECTED (partial) in
    the sweep and counts in its CORRECTED 31.
  - **14 records are gated NOT VERIFIABLE** (all of batch 4d's weathered
    stones: 18, 22, 23, 24, 25, 27, 28, 29, 30, 32, 33, 34, 1312, 2875).
    They sit in the spec's `untouched` list at their armed pre-states
    (all PRESENT: stored watermark scraps and OCR garbage) and the apply
    aborts if any of them has moved.
- **1 title fix** (see below).
- **81 formatted PDFs**, one per applied record (header: current display
  title, photo_id, sweep identification line; body: the transcription in a
  serif face), staged for `frontend/public/assets/archive_media/transcriptions/<photo_id>.pdf`
  with `pdf_manifest.json` mapping photo_id → path + md5. The PDFs are NOT
  in this branch push; they are uploaded to the branch separately and the
  apply verifies every one against the manifest before touching the DB.
  This package creates NO catalog rows for the PDFs; link wiring is a later
  exporter package.
- **No re-typing:** the sweep found that zero of batch 4c's 50 records is
  an actual document page and that batch 4d's 2854/3025 are tombstones
  filed as probate wills. Re-typing belongs to the taxonomy program, not
  this package; this package applies transcription text and the one armed
  title fix only.

## Title fixes (1)

A title fix is armed only where the sweep explicitly corrects the subject
named in the record's DISPLAY title and the live display title (checked
against the live photos.json on 2026-12-04) contains that wrong text, with
both title fields carrying it (the b1/b2/b3 rule).

- **1945 — ARMED.** Survey plate page (Revivalism / The Families). The
  sweep's TYPE verdict: the catalogue title gives "Ondella Burton"; the
  printed caption reads "FONDELLA BURTON". The live export shows
  `photo_catalog.title_or_caption` and `unified_photo_catalog.subject_names`
  both carrying the identical string "Thomas Burton, Ondella Burton &
  Barrentine Family Portraits", so the gate arms:
  → "Thomas Burton, Fondella Burton & Barrentine Family Portraits".

Not armed (documented, per the same rule):

- **2854 / 3025** (the two tombstone photographs filed as "Probate_Will"
  records): the sweep refutes the titles outright (TYPE EXCEPTION), but
  `title_or_caption` carries the bare filename
  (`Goldsboro_William_Probate_Will.jpg`, `Murray_william_Probate_Will.jpg`)
  while `subject_names` holds a different string ("William Goldsboro
  (Historical Document)", "William Murray (Historical Document)") that does
  not carry the wrong text. The two title fields hold different strings, so
  the single-pre-title gate cannot arm them — the same shape that governed
  b4's skips for 3164/3165 and b3's for 2894-2897. Re-typing these records
  belongs to the taxonomy program.
- **2999**: the stone carves the married surname MUNGY; the catalogue calls
  her Hester Munce. A name-spelling flag, not a corrected display title;
  the two title fields also differ (filename vs "Hester Gravestone
  Tombstone Munce"). Not armed; the inscription text applied by this
  package carries the carved spelling.
- **2297**: the plate caption reads only "MRS. WILLIAM STEWARD"; the
  catalogue title names "Sarah Pierce". The sweep flags that the name does
  not appear on the page; it does not supply a corrected title, and the two
  title fields differ (filename vs "Sarah Pierce Steward"). Not armed.
- **409**: the catalogue filename implies a 1941 school photograph; the
  item is a typed appraisal page (p. 332) and no date appears on the page.
  The sweep supplies no corrected title and the two title fields differ
  (filename vs "Cheswold Colored School"). Not armed.
- **1933 / 1935**: catalogue titles are modern descriptive titles, not the
  pages' own headings (the pages have no headings). The sweep notes this
  but supplies no replacement title. Not armed.
- **1976**: the catalogue title's "Helen Street Alexandra" is NOT ruled
  wrong: the publication itself prints both ALEXANDRA and ALEXANDER on the
  one page. No fix.

## Gates (armed from the PC audit AND the live export, never hand-copied)

Source audit: branch `chore/transcription-apply-audit` @
`bac57508723f8ef3431e1219a2b2a28de96674f4`. Every per-record pre-state md5
in `transcription_apply_b5_spec.json` was taken from the live photos.json
export fetched fresh on 2026-12-04 and cross-checked mechanically against
that audit's Section 2D lines: the live export and the audit agree on all
95 records (state and md5). Batches b1, b2, b3, and b4 touched disjoint
record sets (verified: zero overlap with b5's 95 ids), so no earlier apply
has moved any b5 pre-state.

- Baseline counts (must match before any write): persons 3846, facts 25906,
  citations 35489, relationships 3920, sources 2720, person_photos 3209,
  person_obituaries 122, personas 23477, person_persona_links 23477,
  unified_photo_catalog 2886, photo_catalog 2886,
  upc non-empty transcriptions **801** (post-b4; confirmed in the live
  export at build time).
- Per-record pre-state: each of the 81 records must sit at exactly its
  armed pre-state md5 (or already at its post-state md5, for idempotent
  re-runs); anything else aborts with no writes. The 14 untouched records
  are gated the same way.
- Expected non-empty transcription delta, computed from the armed
  pre-states: of the 81 targets, 37 are PRESENT (count unchanged) and
  exactly 44 are NONE (all of them CREATED), so the non-empty count moves
  **801 → 845**. All other counts are unchanged; this package touches no
  persons/facts/citations/relationships rows.
- Post-state, verified inside the transaction before commit: all 81
  records at their new md5 in BOTH tables, photo 1945 at its new title in
  BOTH title fields, all counts at expected.
- The apply is backup-first (timestamped copy beside the DB), single
  transaction, and idempotent: a re-run prints ALREADY APPLIED and writes
  nothing. The catalog fingerprint function materializes its outer query
  with fetchall before any inner query (shared-cursor rule). The apply's
  default `--pdf-dir` is the in-repo asset path resolved from the script's
  own location; every PDF in the manifest is verified present with a
  matching md5 BEFORE the DB is touched.

## Harness

`harness_transcription_apply_b5.py` builds a mock DB mirroring the live
schema (audited column sets; every live unique constraint mirrored, including
persons.name UNIQUE and relationships UNIQUE(person_a_id, person_b_id,
relationship_type)), re-arms a TEMP copy of the spec from the mock's own
pre-state (the shipped JSON is never modified and stays byte-identical with
the live-armed values), runs the apply, and gates the post-state, the
idempotent re-run, and two stop-on-surprise aborts (tampered pre-md5,
tampered baseline count; both tamper checks require the abort output to
NAME the tamper, so a PDF-missing abort fails them).

The apply under test is never the build-dir copy: the harness assembles a
pristine branch-only tree (package files + the 81 PDFs at
`frontend/public/assets/archive_media/transcriptions/`, sourced from the
repo asset path when it exists, else from the build staging folder) and runs
that copy with no `--pdf-dir`, exactly as a bare runner in a checkout would.

Results: **HARNESS COMPLETE: 22/22 checks passed**, run twice in the build
dir and once in a simulated checkout containing only branch contents (PDF
source reported as the repo asset path). Negative control: with
`HARNESS_OMIT_PDF=19.pdf` the harness FAILS (11/22, aborting on the
missing PDF, both tamper checks correctly failing); restored, it returns
to 22/22.
