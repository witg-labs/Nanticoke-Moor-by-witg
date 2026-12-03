# Package transcription-apply-b2 — Batch 2 census transcriptions

Built 2026-12-03. Branch: `fix/transcription-apply-b2`. Folder: `fixes/transcription-apply-b2/`.

## What this package does

Applies the 2026-12-03 document-text verification sweep's batch 2 verdicts
(census records, 203 records) to the live catalog:

- **123 records** (24 VERIFIED + 85 CORRECTED + 14 CREATED):
  `unified_photo_catalog.transcription` is set to the sweep's verified text,
  taken verbatim from `document-sweep/BATCH2a_census.md`, `BATCH2b_census.md`,
  `BATCH2c_census.md`, and `BATCH2d_census.md` (only the section scaffolding
  was stripped; `[illegible]` markers preserved), and
  `photo_catalog.transcript` is set to the same value so the exporter-read
  table and its shadow stay in sync. The exporter reads transcription text
  ONLY from `unified_photo_catalog.transcription` (audit, exporter lines
  192/269/554/569).
  - For the 24 VERIFIED records the sweep reproduced no text ("verified, no
    change"); their new text is the current stored text, taken from
    photos.json and proven identical to the live pre-state by md5 against
    the audit (all 24 matched).
  - Text shapes in the sweep files: 86 records carry their text as a
    blockquote; the 10 BATCH2c CORRECTED records carry it as the bullet list
    under the verdict (bullet markers stripped); 3 records (3392, 3393,
    3394) carry it as prose in the verdict paragraph, where only the
    stored-text commentary sentence was stripped and the content (the heads
    of household actually on the sheet) is applied.
  - Verdict/state quirks, checked and harmless: 2635 and 2639 are CORRECTED
    with an audit pre-state of NONE (the "stored text" the sweep saw, e.g.
    the placeholder "Image 5", lives in the exporter fallback, not in
    upc.transcription); 2638 and 2643 are CREATED with an audit pre-state of
    PRESENT (a title-repeat/synthetic stored value the sweep did not count
    as a transcription). All four are armed from the audit's measured state.
- **4 title fixes** (see below): `photo_catalog.title_or_caption` and
  `unified_photo_catalog.subject_names` are both set to a corrected title.
- **80 records are never written** (NOT VERIFIABLE — Ancestry JSON metadata
  stubs and records whose path serves no image). They are gated unchanged.
- **123 formatted PDFs**, one per applied record (header: corrected/current
  title, photo_id, sweep identification line; body: the transcription in a
  serif face), staged for `frontend/public/assets/archive_media/transcriptions/<photo_id>.pdf`
  with `pdf_manifest.json` mapping photo_id → path + md5. The PDFs are NOT
  in this branch push; they are uploaded to the branch separately and the
  apply verifies every one against the manifest before touching the DB.
  This package creates NO catalog rows for the PDFs; link wiring is a later
  exporter package.

## Title fixes (4)

A title fix is armed only where the sweep explicitly corrects the subject
named in the record's DISPLAY title and the live display title (checked
against the live photos.json on 2026-12-03, where `title_or_caption` and
`subject_names` carry the same wrong text for all four) contains that wrong
text:

| photo_id | current title (live) | sweep correction | new title |
|---|---|---|---|
| 3486 | Record Federal Census - Eli Harowood Household | the head of family on the sheet is written "Eli Norowood"; "Harowood" is a misreading of the handwriting | Record Federal Census - Eli Norowood Household |
| 3522 | Record Federal Census - Rowan Harrison Household | no "Rowan Harrison" appears on the sheet; the head of family entered is Rowen Harmon (1840, Indian River Hundred) | Record Federal Census - Rowen Harmon Household |
| 3573 | Record Federal Census - Clark Household | the image is the 1875 New Jersey State Census (Sussex County, NJ), not a U.S. federal census and not Delaware; the Clark household itself is correctly named | Record New Jersey State Census - Clark Household |
| 3599 | Record Federal Census - Jeremiah Streit Household | the sheet reads "Street"; the title's "Streit" is a misspelling | Record Federal Census - Jeremiah Street Household |

**Deliberately NOT title-fixed:** the sweep flags many more records' labels
as wrong on year, place, or household (the 2628–2645 Miller fragments, the
3382–3397 Davis group, 3118/3119, 3396, and others). For those records the
titles the sweep quoted are subject labels, and the live DISPLAY titles do
not carry the quoted wrong text (spot-verified live: photo 2638 displays as
`X_Indian_Harmons_Census_1930.jpg`, not "Debrix Miller household"; photo
3385 displays as "1940 Federal Census - Charles Davis Household", which
matches its sheet). There is no verified false display title to replace for
them, so their titles are left alone; the sweep's corrected year, place, and
household facts ride along in the applied transcription texts. If a later
pass wants the subject_names labels corrected for those records, that is a
separate package armed from a fresh audit of both title fields.

## Gates (armed from the PC audit, never hand-copied)

Source audit: branch `chore/transcription-apply-audit` @
`bac57508723f8ef3431e1219a2b2a28de96674f4`. Every per-record pre-state md5 in
`transcription_apply_b2_spec.json` was extracted mechanically from that
audit's Section 2D lines and cross-checked against them by script. Batch 1
(transcription-apply-b1, live 2026-12-03) touched only death certificates,
so every census pre-state in that audit is still the live pre-state; the
global baseline is re-armed post-b1.

- Baseline counts (must match before any write): persons 3846, facts 25906,
  citations 35489, relationships 3920, sources 2720, person_photos 3209,
  person_obituaries 122, personas 23477, person_persona_links 23477,
  unified_photo_catalog 2886, photo_catalog 2886,
  upc non-empty transcriptions **613** (post-b1).
- Per-record pre-state: each of the 203 batch-2 records must sit at exactly
  its armed pre-state md5 (or already at its post-state md5, for idempotent
  re-runs); anything else aborts with no writes.
- Expected non-empty transcription delta, computed from the audit's
  per-record states: of the 123 targets, 109 are PRESENT (count unchanged)
  and exactly 14 are NONE (the 12 CREATED records with no stored text, plus
  CORRECTED 2635 and 2639), so the non-empty count moves **613 → 627**. All
  other counts are unchanged; this package touches no
  persons/facts/citations/relationships rows.
- Post-state, verified inside the transaction before commit: all 123 records
  at their new md5 in BOTH tables, all 4 titles at their new value in BOTH
  tables, all 80 untouched records still at their pre-state md5, all counts
  at expected.
- The apply is backup-first (timestamped copy beside the DB), single
  transaction, and idempotent: a re-run prints ALREADY APPLIED and writes
  nothing. The catalog fingerprint function materializes its outer query
  with fetchall before any inner query (shared-cursor rule). The apply's
  default `--pdf-dir` is the in-repo asset path resolved from the script's
  own location; every PDF in the manifest is verified present with a
  matching md5 BEFORE the DB is touched.

## Harness

`harness_transcription_apply_b2.py` builds a mock DB mirroring the live
schema (audited column sets; every live unique constraint mirrored, including
persons.name UNIQUE and relationships UNIQUE(person_a_id, person_b_id,
relationship_type)), re-arms a TEMP copy of the spec from the mock's own
pre-state (the shipped JSON is never modified and stays byte-identical with
the live-armed values), runs the apply, and gates the post-state, the
idempotent re-run, and two stop-on-surprise aborts (tampered pre-md5,
tampered baseline count; both tamper checks require the abort output to
NAME the tamper, so a PDF-missing abort fails them).

The apply under test is never the build-dir copy: the harness assembles a
pristine branch-only tree (package files + the 123 PDFs at
`frontend/public/assets/archive_media/transcriptions/`, sourced from the
repo asset path when it exists, else from the build staging folder) and runs
that copy with no `--pdf-dir`, exactly as a bare runner in a checkout would.

Results: **HARNESS COMPLETE: 22/22 checks passed**, run twice in the build
dir and once in a simulated checkout containing only branch contents (PDF
source reported as the repo asset path). Negative control: with
`HARNESS_OMIT_PDF=3496.pdf` the harness FAILS (11/22, aborting on the
missing PDF, both tamper checks correctly failing); restored, it returns to
22/22.
