# transcription-apply-b8

Eighth and FINAL package of the transcription-apply program: puts the
document-text verification sweep's verified transcriptions for **batch 4i
(family trees, maps, draft registration cards, 41 verdicts)** and **batch
4j (miscellaneous, 34 verdicts)** into the live database, and ships one
formatted PDF per applied record. With b8 the program is complete: every
one of the sweep's 902 records is accounted for (reconciliation below).

- 70 records applied: batch 4i contributes 38 (13 CORRECTED, 25 CREATED);
  batch 4j contributes 32 (3 VERIFIED, 25 CORRECTED, 4 CREATED).
- 5 records gated unchanged (3481, 3578: Ancestry JSON metadata stubs
  with image_file null; 3664, 3653, 3661: no image served at the record,
  FILE_MISSING / HTML fallback; all 5 carry stored text today and the
  apply asserts they stay byte-identical).
- 0 display-title fixes (reasoning below).
- Non-empty `unified_photo_catalog.transcription` count: **873 -> 902**
  (the 29 CREATED records all sit at NONE today; measured, no exceptions).
- Expected live result, computed by the b7 lesson's rule (a record counts
  as already-at-post-state whenever its armed post text is byte-identical
  to its live stored text, pre_md5 == new_md5, for ANY verdict): the set
  is exactly the 3 VERIFIED records {2806, 3152, 3652}, so the line is
  **"APPLIED. 67 records updated (3 already at post state), 0 titles
  corrected."** No CORRECTED record in b8 is already at post state.
- Global baseline (post-b7, re-verified against the live export fetched
  2026-12-04): persons 3846, facts 25906, citations 35489, relationships
  3920, sources 2720, person_photos 3209, person_obituaries 122, personas
  23477, person_persona_links 23477, unified_photo_catalog 2886,
  photo_catalog 2886. The b8 id set was verified mechanically disjoint
  from the b1-b7 id sets.

Source of the texts: `document-sweep/BATCH4i_trees_maps_cards.md` and
`document-sweep/BATCH4j_misc.md` (2026-12-03 sweep, zoom reads).
Pre-states were armed from the transcription-apply audit
(`chore/transcription-apply-audit` @ bac5750, Section 2D) cross-checked
byte-for-byte against a fresh live `photos.json` export: audit md5 ==
live md5 for all 75 records. Extraction was mechanical (`extract_b8.py`
in the build scratch): the extracted verdict tallies equal both batch
files' own summary tallies and the SWEEP_SUMMARY tallies, and the
extracted id lists equal both batch files' in-file summary id lists
EXACTLY -- b8 has no summary-vs-section discrepancy of the kind b7 had
with photo 2916.

## Program reconciliation (the 717, closed)

The sweep summary's headline reads "717 of 902 records now hold a
trustworthy transcription ... where they previously had garbage or
none": 717 counts CORRECTED (417) + CREATED (300) only, because the 31
VERIFIED records already held trustworthy text. The packages apply
VERIFIED records too (their stored text stands; they ship PDFs and count
as already-at-post-state). Both bases reconcile exactly:

- Applicable (V + C + Cr): sweep total 748 = b1-b7 applied 678 + b8
  applied 70.
- Headline basis (C + Cr): sweep total 717 = b1-b7 applied 650 + b8
  applied 67.
- Gated NOT VERIFIABLE: sweep total 154 = b1-b7 gated 149 + b8 gated 5.
- Verdict-level grand totals across all eight packages equal the sweep's
  own totals exactly: VERIFIED 31, CORRECTED 417, CREATED 300, NOT
  VERIFIABLE 154; 748 + 154 = 902, the full sweep universe.

## What it does

For each of the 70 applied records, sets BOTH
`unified_photo_catalog.transcription` and `photo_catalog.transcript` to
the sweep's verified text (the exporter reads only the unified table; the
catalog table is a shadow kept in sync, as in b1-b7). No title fixes.
Ships 70 formatted PDFs (one per applied record) under
`frontend/public/assets/archive_media/transcriptions/<photo_id>.pdf`; the
apply verifies every PDF in `pdf_manifest.json` (present + md5) BEFORE
the database is touched.

Text constructions, where the sweep's form required one (all documented
here, none silent):

- Batch 4i CREATED records (22 pedigree charts / baby-book sheets and
  draft cards 2813, 2814, 2930): the sweep's bullet lines under the
  verdict, bullet marker stripped, verbatim -- including the quotation
  marks on 1376's diagram lines, which quote the Jesse Dean research
  diagram's own text.
- Batch 4i CORRECTED maps (2659, 2706, 2938, 2946): the label list after
  "Labels as printed:" in the verdict line, verbatim. 3199: the verdict
  line's text from "Section labels as printed:" onward (section labels
  plus direction labels), verbatim.
- 2915 (CORRECTED, Indiana map): the highlighted note quoted verbatim in
  the verdict line, its " / " line separators rendered as newlines, then
  the county list from the section's TYPE VERDICT and the town list from
  the verdict line, each rendered as a semicolon-separated label line in
  the maps' own style.
- Batch 4i CORRECTED draft cards: the card text after "Card text:" --
  on the verdict line itself for 3453, 3454, 3455, 3456, 3523; as the
  bullet block following the verdict line for 3476, 3482.
- Batch 4j records: the sweep's blockquote transcriptions verbatim
  (the 4e/4g shape).
- VERIFIED records (2806, 3152, 3652): the stored transcription stands;
  the applied text is the live stored text itself (new_md5 == pre_md5),
  so on the live run all three count as already-at-post-state (the
  b4/b7 pattern). 2806 and 3152 are watermark-only photographs whose
  stored text ("www.Mitsawokett.com") is byte-identical to the sweep's
  blockquote. 3652's stored value is a structured record (page header +
  "WARRANTY CLAUSE & TESTIMONIUM (VERBATIM):" + probate section) whose
  verbatim sections carry the deed page-64 text the sweep verified; the
  extractor asserted the sweep's anchor strings (parties, witnesses,
  clerk, court) all appear in the stored value.

## Documented exceptions and judgment calls

- **No pre-state exceptions.** The cross-tab is clean: every CORRECTED
  and VERIFIED record sits at PRESENT, every CREATED record at NONE, all
  5 NOT VERIFIABLE records at PRESENT.
- **Type/subject corrections ride the taxonomy migration, not this
  package** (the b3/b5/b6/b7 precedent): the nine Perry Caulk probate
  pages catalogued as a will (2714-2722), the draft cards catalogued as
  census households (3453-3456, 3476, 3482, 3523), 2930's WWI/WWII
  mislabel, 3148's pedigree chart catalogued as a probate will, 3150 /
  3152 / 3153's photographs under "Probate_Will" filenames, 2982's
  pension affidavit under a marriage-certificate filename, 3633's
  will-record index leaf under a census title, and 3666's composite
  (whose stored curator identifications are replaced here by the map
  lettering actually printed on the image) are all re-typed by the
  taxonomy program; this package corrects their transcription text only.
- **3148 note:** the sweep confirmed 3148 is a pedigree chart, not the
  probate will it was excepted as in the tree-hide package (PR #90); its
  transcription is created here. Any visibility follow-up is the
  tree-hide follow-up package's business, not this one's.

## Title fixes: 0 armed, all flagged cases NOT armed

Arming rule (the program's settled rule): the sweep explicitly corrects
the subject named in the DISPLAY title, the live display title carries
the wrong text, and a non-composed replacement exists (sweep-supplied
text, the record's own catalog filename per the b1/b7 mechanism, or a
direct substitution per b2/b3/b5). In b8 every flagged case fails the
third condition:

- 3453 (Lester Charles Davis draft card): the title names his father
  Charles Davis and the wrong type; the image path is an opaque scan
  number ("44003_01_00002-00584.jpg") and the sweep supplies no
  replacement title. Not armed.
- 3454, 3455, 3456, 3476, 3482, 3523 (draft cards): the census title is
  wrong as to type, but the registrant it names is the record's subject,
  and the image paths are opaque scan numbers supplying no replacement.
  Type-only error with a correct subject: not armed (b6/b7 precedent).
- 3633 (will-record index leaf): the title "Probate Federal Census -
  Levi Mosley Household" is wrong as to type and subject framing, but
  the image path is an opaque scan number ("007652946_00163.jpg") and
  the sweep supplies no replacement title. Not armed.
- Filename-titled records, where title_or_caption IS the catalog
  filename and the filename itself carries the flagged string, so the
  b1/b7 mechanism has nothing correct to substitute: 615 ("Davis" prefix
  not on the chart), 1919 ("Paxton" prefix), 2392 ("Webster" prefix),
  2495 ("Wilson" prefix; chart root is Pierce), 2222 (filename names
  Mary Munce; the chart's root is Perry William "Bill" SAMMONS Sr.),
  2930 (filename says WWI; the card is WWII), 3148 (filename says
  Probate_Will; the image is a pedigree chart), 2449 (filename names
  Hazel Williams; the diploma's graduate is Hazel Lucretia Chambers),
  2746 (filename spells "Rueben"; stone and card read REUBEN), 2982
  (filename says MarriageCertificate; the document is a pension
  affidavit), 3150, 3152, 3153 (filenames say Probate_Will; all three
  are photographs), 2714-2722 (filenames say Cork_Perry_Probate_Will;
  the file is the Perry Caulk administration, no will). Not armed.
- 3666: the sweep's finding targets the stored TEXT (curator metadata
  in place of the image's actual lettering), which this package
  corrects; its display title is catalogue titling, not a transcription
  title defect with a supplied replacement. Not armed.

## Gates (apply stops on any surprise)

1. Baseline counts equal the spec's armed baseline (all twelve counts).
2. PDF manifest verified (all 70 PDFs present in the pdf dir, md5 match)
   BEFORE the database is opened for writing.
3. Per-record pre-state: current transcription md5 equals the armed
   pre_md5, or already equals the new text (idempotent path).
4. Untouched gates: all 5 NOT VERIFIABLE records still at their armed
   pre-state md5.
5. Backup first (`<db>.bak-transcription-apply-b8-<timestamp>`), single
   transaction, post-count assertions inside the transaction (only the
   transcription count may move, by exactly the number of NONE-armed
   records actually updated; every other count byte-identical).

Expected live result: "APPLIED. 67 records updated (3 already at post
state), 0 titles corrected." and upc_transcription_nonempty 902. A re-run
prints "ALREADY APPLIED".

## Files

- `apply_transcription_apply_b8.py` -- the apply (default DB path = the PC
  preservation DB; default spec = the spec next to it; default pdf dir =
  `frontend/public/assets/archive_media/transcriptions` resolved from the
  script's own location in the repo).
- `transcription_apply_b8_spec.json` -- armed spec (baseline + expected
  post counts, per-record pre-state md5s and new texts, untouched gates,
  empty title_fixes list).
- `pdf_manifest.json` -- per-PDF byte counts and md5s.
- `harness_transcription_apply_b8.py` -- 22-check harness: builds a mock
  DB with the live schema's relevant constraints, re-arms a TEMP copy of
  the spec from the mock's own pre-state (the shipped spec is never
  modified), assembles a PRISTINE branch-only tree (package files + the
  70 PDFs at the repo asset path) in a temp location, and invokes the
  apply from that tree exactly as a bare runner in a checkout would (no
  --pdf-dir). Includes two tamper-abort checks (each asserts the abort
  NAMES the tamper) and supports the negative control
  `HARNESS_OMIT_PDF=<file>`, which must FAIL the harness.
- `pdfs/` -- the 70 formatted PDFs (build staging; the branch carries
  them at the asset path above).

## Run order on the PC

1. Harness first: `python harness_transcription_apply_b8.py` -- expect
   22/22 PASS.
2. Apply against the live DB (defaults resolve the spec, manifest, and
   PDFs from the checkout).
3. Exporter + stats check: persons 3846, relationships 3920,
   upc_transcription_nonempty 902.
