# Package transcription-apply-b4 — Batch 4a+4b funeral program transcriptions

Built 2026-12-04. Branch: `fix/transcription-apply-b4`. Folder: `fixes/transcription-apply-b4/`.

## What this package does

Applies the 2026-12-03 document-text verification sweep's batch 4 funeral
verdicts (funeral programs, 67 records) to the live catalog:

- **67 records** (2 VERIFIED + 49 CORRECTED + 16 CREATED):
  `unified_photo_catalog.transcription` is set to the sweep's verified text,
  taken verbatim from `document-sweep/BATCH4a_funeral.md` and
  `BATCH4b_funeral.md` (blockquote text; only the section scaffolding was
  stripped; `[illegible]` markers and bracketed page notes preserved), and
  `photo_catalog.transcript` is set to the same value so the exporter-read
  table and its shadow stay in sync. The exporter reads transcription text
  ONLY from `unified_photo_catalog.transcription` (audit, exporter lines
  192/269/554/569).
  - **Verdict counts, cross-checked three ways:** batch 4a's own closing
    tally line reads VERIFIED 0 / CORRECTED 22 / CREATED 12 / NOT VERIFIABLE
    0 and the extractor's per-section tally agrees exactly; batch 4b carries
    no closing tally, and its verdict lines sum to VERIFIED 2 / CORRECTED 27
    / CREATED 4 / NOT VERIFIABLE 0. The audit cross-tab is perfect across
    all 67: every VERIFIED/CORRECTED record sits at pre-state PRESENT, every
    CREATED record at NONE, zero exceptions.
  - **The 2 VERIFIED records** (3682, 3685) are "verified, no change" in the
    sweep and quote no replacement text: their applied text is their own
    stored text, so the apply classifies them as already at post state and
    writes nothing for them. They are in the records list (and carry PDFs)
    so the post-state verification covers them.
  - **0 records are gated** — batches 4a+4b contain no NOT VERIFIABLE
    verdicts, so the untouched set is empty.
- **No title fixes** (see below).
- **67 formatted PDFs**, one per applied record (header: current display
  title, photo_id, sweep identification line; body: the transcription in a
  serif face), staged for `frontend/public/assets/archive_media/transcriptions/<photo_id>.pdf`
  with `pdf_manifest.json` mapping photo_id → path + md5. The PDFs are NOT
  in this branch push; they are uploaded to the branch separately and the
  apply verifies every one against the manifest before touching the DB.
  This package creates NO catalog rows for the PDFs; link wiring is a later
  exporter package.

## Title fixes (0)

A title fix is armed only where the sweep explicitly corrects the subject
named in the record's DISPLAY title and the live display title (checked
against the live photos.json on 2026-12-04) contains that wrong text, with
both title fields carrying it (the b1/b2/b3 rule). No batch-4 record
qualifies:

- **3164 / 3165** (the William Carlos Mosley Jr funeral program pages
  catalogued as "Probate Will"): the sweep refutes the title outright
  (TYPE EXCEPTION: "NOT a probate will... The catalogue title 'Probate
  Will' is wrong"). But the live fields cannot arm the gate:
  `photo_catalog.title_or_caption` carries the bare filename
  `William_Carlos_Mosley_309_Probate_Will.jpg` (resp. `_310_`), while
  `unified_photo_catalog.subject_names` holds a different, shuffled string
  ("Carlos Mosley 309 William (Historical Document)") that does not carry
  the wrong text. The two title fields hold different strings, so the
  single-pre-title gate cannot arm them — the same shape that governed
  b3's skips for 2894-2897 and 2655/2656. The corrected identification
  (funeral program for William Carlos Mosley Jr, 22 Feb 1929 – 30 Nov
  2010) rides in the applied transcription texts. Re-typing these records
  (they are also miscatalogued as a will) belongs to the taxonomy program.
- No other batch-4 TYPE verdict flags a title or subject error; the
  remaining catalogue-subject notes are confirmations or image-content
  notes (e.g. 3134's "Smith" is absent from the card but the sweep rules
  the catalogue subject matches; 3690's cover misprints its own sunrise
  year, which is the program's error, not the catalogue's).

## Gates (armed from the PC audit AND the live export, never hand-copied)

Source audit: branch `chore/transcription-apply-audit` @
`bac57508723f8ef3431e1219a2b2a28de96674f4`. Every per-record pre-state md5
in `transcription_apply_b4_spec.json` was taken from the live photos.json
export fetched fresh on 2026-12-04 and cross-checked mechanically against
that audit's Section 2D lines: the live export and the audit agree on all
67 records (state and md5). Batches b1, b2, and b3 touched disjoint record
sets (verified: zero overlap with b4's 67 ids), so no earlier apply has
moved any b4 pre-state.

- Baseline counts (must match before any write): persons 3846, facts 25906,
  citations 35489, relationships 3920, sources 2720, person_photos 3209,
  person_obituaries 122, personas 23477, person_persona_links 23477,
  unified_photo_catalog 2886, photo_catalog 2886,
  upc non-empty transcriptions **785** (post-b3; confirmed in the live
  export at build time).
- Per-record pre-state: each of the 67 records must sit at exactly its
  armed pre-state md5 (or already at its post-state md5, for idempotent
  re-runs); anything else aborts with no writes.
- Expected non-empty transcription delta, computed from the armed
  pre-states: of the 67 targets, 51 are PRESENT (count unchanged) and
  exactly 16 are NONE (all of them CREATED), so the non-empty count moves
  **785 → 801**. All other counts are unchanged; this package touches no
  persons/facts/citations/relationships rows.
- Post-state, verified inside the transaction before commit: all 67
  records at their new md5 in BOTH tables, all counts at expected.
- The apply is backup-first (timestamped copy beside the DB), single
  transaction, and idempotent: a re-run prints ALREADY APPLIED and writes
  nothing. The catalog fingerprint function materializes its outer query
  with fetchall before any inner query (shared-cursor rule). The apply's
  default `--pdf-dir` is the in-repo asset path resolved from the script's
  own location; every PDF in the manifest is verified present with a
  matching md5 BEFORE the DB is touched.

## Harness

`harness_transcription_apply_b4.py` builds a mock DB mirroring the live
schema (audited column sets; every live unique constraint mirrored, including
persons.name UNIQUE and relationships UNIQUE(person_a_id, person_b_id,
relationship_type)), re-arms a TEMP copy of the spec from the mock's own
pre-state (the shipped JSON is never modified and stays byte-identical with
the live-armed values), runs the apply, and gates the post-state, the
idempotent re-run, and two stop-on-surprise aborts (tampered pre-md5,
tampered baseline count; both tamper checks require the abort output to
NAME the tamper, so a PDF-missing abort fails them).

The apply under test is never the build-dir copy: the harness assembles a
pristine branch-only tree (package files + the 67 PDFs at
`frontend/public/assets/archive_media/transcriptions/`, sourced from the
repo asset path when it exists, else from the build staging folder) and runs
that copy with no `--pdf-dir`, exactly as a bare runner in a checkout would.

Results: **HARNESS COMPLETE: 22/22 checks passed**, run twice in the build
dir and once in a simulated checkout containing only branch contents (PDF
source reported as the repo asset path). Negative control: with
`HARNESS_OMIT_PDF=1371.pdf` the harness FAILS (12/22, aborting on the
missing PDF, both tamper checks correctly failing); restored, it returns
to 22/22.
