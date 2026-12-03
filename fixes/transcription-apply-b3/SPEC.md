# Package transcription-apply-b3 — Batch 3 historical document transcriptions

Built 2026-12-03. Branch: `fix/transcription-apply-b3`. Folder: `fixes/transcription-apply-b3/`.

## What this package does

Applies the 2026-12-03 document-text verification sweep's batch 3 verdicts
(historical documents, 240 records) to the live catalog:

- **219 records** (61 CORRECTED + 158 CREATED):
  `unified_photo_catalog.transcription` is set to the sweep's verified text,
  taken verbatim from `document-sweep/BATCH3a_historical.md` through
  `BATCH3e_historical.md` (only the section scaffolding was stripped;
  `[illegible]` markers preserved), and `photo_catalog.transcript` is set to
  the same value so the exporter-read table and its shadow stay in sync. The
  exporter reads transcription text ONLY from
  `unified_photo_catalog.transcription` (audit, exporter lines
  192/269/554/569).
  - **Verdict-count note:** the sweep's own summary file tallies batch 3 as
    CORRECTED 62 / CREATED 157. A record-by-record recount from the five
    batch files gives **CORRECTED 61 / CREATED 158** (per file — 3a: Cr44/C4;
    3b: Cr32/C16; 3c: Cr43/C5; 3d: Cr38/C10; 3e: Cr1/C26/NV21 — and batch 3e's
    own closing tally line agrees with the recount for that file). The
    recount is armed here because it cross-tabulates perfectly against the
    audit's measured pre-states: every CORRECTED record sits at pre-state
    PRESENT, every CREATED record at NONE, all 21 NOT VERIFIABLE at PRESENT,
    with zero exceptions across the 240. The applied total is 219 either way.
  - Text shapes in the sweep files: batch 3a carries its texts as plain text
    under a `- TRANSCRIPTION:` / `- CORRECTED TRANSCRIPTION:` marker (one
    record, 1844, uses a parenthetical marker variant); batches 3b, 3c, 3d
    carry theirs as blockquotes (in 3c, trailing parenthetical commentary
    after a quote block is NOT part of the text and is excluded, e.g. 2842);
    batch 3e carries its texts as plain text under a
    `Corrected/Created transcription (...):` lead-in (the SS-5 `- ` field
    lines are content). In 1927 the `- STORED (for the record):` line is the
    old OCR text quoted for the record and is NOT applied; the corrected text
    under its marker is.
  - Shared/split texts, exactly as the sweep directs: **2610** takes 2609's
    text verbatim (the sweep verified the visible page text identical);
    **2895, 2896, 2897** take 2894's plat text verbatim (the same plat in
    four rotations); **2517** takes the p. 654 portion of 2516's combined
    pp. 654-655 text and **2518** the p. 655 portion (split at the
    `p. 655.` paragraph in 2516's text; 2518's own section describes a
    Pattasahook conclusion on p. 655 while 2516's split places Pattasahook
    wholly on p. 654 — the split follows 2516, as the original extraction
    did); **2646**'s text is its verdict-line remainder (the drawing itself
    has no text; the created text is the sweep's descriptive sentence about
    the numbered outlines 1-65); **2971**'s text is its verdict-paragraph
    remainder (the manuscript portion plus the Notes 1-8 summary); the
    **Porter set 3079-3089** (one set entry in batch 3d, verdict CREATED for
    all eleven) is split by the `**NNNN (Porter_N):**` lead-ins, lead-in
    stripped, each paragraph being that record's summary text. Photo 436's
    short text ("Thomas Clark / No. 2047.") is genuine: the image is a
    docket cover sheet.
- **1 title fix** (see below): `photo_catalog.title_or_caption` and
  `unified_photo_catalog.subject_names` are both set to a corrected title.
- **21 records are never written** (NOT VERIFIABLE — 20 Ancestry JSON
  metadata stubs with no image, plus 3665, whose image is not retrievable).
  They are gated unchanged.
- **219 formatted PDFs**, one per applied record (header: corrected/current
  title, photo_id, sweep identification line; body: the transcription in a
  serif face), staged for `frontend/public/assets/archive_media/transcriptions/<photo_id>.pdf`
  with `pdf_manifest.json` mapping photo_id → path + md5. The PDFs are NOT
  in this branch push; they are uploaded to the branch separately and the
  apply verifies every one against the manifest before touching the DB.
  This package creates NO catalog rows for the PDFs; link wiring is a later
  exporter package. (Two sweep glyphs sit outside the PDF base font's
  encoding — the "⊙" mark symbol in 2651/2653/2656 and the "č" in 3027 —
  and are rendered in those PDFs with a serif fallback font; the database
  text is the verbatim unicode either way.)

## Title fix (1)

A title fix is armed only where the sweep explicitly corrects the subject
named in the record's DISPLAY title and the live display title (checked
against the live photos.json on 2026-12-03) contains that wrong text, with
both title fields carrying it. Exactly one batch-3 record qualifies:

| photo_id | current title (live) | sweep correction | new title |
|---|---|---|---|
| 3485 | Probate Federal Census - Lydia Clark Household | the image is a handwritten alphabetical surname index book spread (pp. 34-35), the index to the Sussex County will abstracts; the title is wrong on every element (not a census, not a probate record, not a Lydia Clark household); the only Lydia Clark connection is one index line on page 35, "Clark Lydia 318" | Surname Index Book - Sussex County Will Abstracts (Pages 34-35) |

**Deliberately NOT title-fixed** (the corrected facts ride along in the
applied transcription texts in every case):

- **2515** (the "1742 Winnesoccum Treaty" that is actually the Chicacoan
  treaty): the sweep-quoted wrong title does not appear in the live display
  fields; the live title is the bare filename `Winnesoccum_652.jpg` and
  subject_names `652 Winnesoccum`. No verified false display title to
  replace (the same rule that governed b2's skips).
- **2518**: live title is the bare filename `Winnesoccum_655.jpg`; the sweep
  flag was incompleteness only ("names only the Sam Isaac examination…
  otherwise matches"), not a false title.
- **2894-2897** (the Andrew L. Thomas survey plat catalogued as Harmon
  Emmanuel Land): the live titles are the image filenames themselves and
  subject_names are shuffled filename derivatives, so the two title fields
  hold different strings and the b1/b2 single-pre-title gate cannot arm
  them; the plat's true subject rides in the applied texts.
- **2655 / 2656** (the Walter Wright indenture pages are swapped: 2655 is
  page 2, 2656 is page 1): same filename-title shape as 2894-2897; the
  corrected page order rides in the applied texts.
- **2739** (the Cott Bible's printed title page, catalogued
  `Cott_Family_Bible_Scan_01`), **2861** (the Gould Bible's title
  page/frontispiece, no record entries), **3000** (the 1892 Holman Bible
  title page, no family record entries): filename titles whose fields
  differ, and the sweep gives no replacement title string; what each image
  actually is rides in the applied texts.
- **3178** (the Carson City church directory; "Cott" appears nowhere on the
  page): filename title only; no replacement title given.
- **3324** (SS-5 filename spells "Elllis"; the form reads ELLIS): filename
  title, fields differ; the correct spelling rides in the applied text.
- **1853** (the delinquency list reads "Robert Montell," catalogued as
  Robert Munts): the sweep notes the as-written name but gives no title
  correction.
- **2712** (the entry reads "Cook Perry" or "Cork Perry"): ambiguous on the
  image; no title correction given.
- **2751, 2762, 2842, 2950, 3069**: flagged in passing by the sweep but no
  title-subject error on inspection.
- All subtype-only mismatches (e.g. 2619, 2621, 2651-2654, 2666):
  re-typing belongs to the taxonomy program, not this package.
- The 21 NOT VERIFIABLE stubs' false "Federal Census" titles: gated
  unchanged, never title-fixed (same treatment as b2's stubs).

## Gates (armed from the PC audit, never hand-copied)

Source audit: branch `chore/transcription-apply-audit` @
`bac57508723f8ef3431e1219a2b2a28de96674f4`. Every per-record pre-state md5 in
`transcription_apply_b3_spec.json` was extracted mechanically from that
audit's Section 2D lines and cross-checked against them by script. Batches
b1 (death certificates) and b2 (census) touched disjoint record sets
(verified: zero overlap with b3's 240 ids), so every batch-3 pre-state in
that audit is still the live pre-state; the global baseline is re-armed
post-b2.

- Baseline counts (must match before any write): persons 3846, facts 25906,
  citations 35489, relationships 3920, sources 2720, person_photos 3209,
  person_obituaries 122, personas 23477, person_persona_links 23477,
  unified_photo_catalog 2886, photo_catalog 2886,
  upc non-empty transcriptions **627** (post-b2).
- Per-record pre-state: each of the 240 batch-3 records must sit at exactly
  its armed pre-state md5 (or already at its post-state md5, for idempotent
  re-runs); anything else aborts with no writes.
- Expected non-empty transcription delta, computed from the audit's
  per-record states: of the 219 targets, 61 are PRESENT (count unchanged)
  and exactly 158 are NONE (all of them CREATED), so the non-empty count
  moves **627 → 785**. All other counts are unchanged; this package touches
  no persons/facts/citations/relationships rows.
- Post-state, verified inside the transaction before commit: all 219
  records at their new md5 in BOTH tables, the 1 title at its new value in
  BOTH tables, all 21 untouched records still at their pre-state md5, all
  counts at expected.
- The apply is backup-first (timestamped copy beside the DB), single
  transaction, and idempotent: a re-run prints ALREADY APPLIED and writes
  nothing. The catalog fingerprint function materializes its outer query
  with fetchall before any inner query (shared-cursor rule). The apply's
  default `--pdf-dir` is the in-repo asset path resolved from the script's
  own location; every PDF in the manifest is verified present with a
  matching md5 BEFORE the DB is touched.

## Harness

`harness_transcription_apply_b3.py` builds a mock DB mirroring the live
schema (audited column sets; every live unique constraint mirrored, including
persons.name UNIQUE and relationships UNIQUE(person_a_id, person_b_id,
relationship_type)), re-arms a TEMP copy of the spec from the mock's own
pre-state (the shipped JSON is never modified and stays byte-identical with
the live-armed values), runs the apply, and gates the post-state, the
idempotent re-run, and two stop-on-surprise aborts (tampered pre-md5,
tampered baseline count; both tamper checks require the abort output to
NAME the tamper, so a PDF-missing abort fails them).

The apply under test is never the build-dir copy: the harness assembles a
pristine branch-only tree (package files + the 219 PDFs at
`frontend/public/assets/archive_media/transcriptions/`, sourced from the
repo asset path when it exists, else from the build staging folder) and runs
that copy with no `--pdf-dir`, exactly as a bare runner in a checkout would.

Results: **HARNESS COMPLETE: 22/22 checks passed**, run twice in the build
dir and once in a simulated checkout containing only branch contents (PDF
source reported as the repo asset path). Negative control: with
`HARNESS_OMIT_PDF=3485.pdf` the harness FAILS (11/22, aborting on the
missing PDF, both tamper checks correctly failing); restored, it returns to
22/22.
