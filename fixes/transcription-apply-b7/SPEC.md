# transcription-apply-b7

Seventh package of the transcription-apply program: puts the document-text
verification sweep's verified transcriptions for **batch 4g (vital records,
38 verdicts)** and **batch 4h (news and photographs, 46 verdicts)** into the
live database, and ships one formatted PDF per applied record.

- 62 records applied: batch 4g contributes 16 (11 CORRECTED, 5 CREATED);
  batch 4h contributes 46 (2 VERIFIED, 25 CORRECTED, 19 CREATED).
- 22 records gated unchanged (all batch 4g: Ancestry metadata stubs with no
  image, swept NOT VERIFIABLE; all 22 carry stored text today and the apply
  asserts they stay byte-identical).
- 2 display-title fixes (3442, 3514; reasoning below).
- Non-empty `unified_photo_catalog.transcription` count: **849 -> 873**
  (the 24 CREATED records all sit at NONE today; measured, no exceptions).
- Global baseline (post-b6, re-verified against the live export fetched
  2026-12-04): persons 3846, facts 25906, citations 35489, relationships
  3920, sources 2720, person_photos 3209, person_obituaries 122, personas
  23477, person_persona_links 23477, unified_photo_catalog 2886,
  photo_catalog 2886. The b7 id set was verified mechanically disjoint from
  the b1-b6 id sets.

Source of the texts: `document-sweep/BATCH4g_vital.md` and
`document-sweep/BATCH4h_news_photo.md` (2026-12-03 sweep, zoom reads).
Pre-states were armed from the transcription-apply audit
(`chore/transcription-apply-audit` @ bac5750, Section 2D) cross-checked
byte-for-byte against a fresh live `photos.json` export: audit md5 == live
md5 for all 84 records. Extraction was mechanical (`extract_b7.py` in the
build scratch): the extracted verdict tallies equal both batch files' own
summary tallies and the SWEEP_SUMMARY tallies, and the extracted id lists
equal the batch files' in-file summary id lists (one documented exception,
photo 2916, below).

## What it does

For each of the 62 applied records, sets BOTH
`unified_photo_catalog.transcription` and `photo_catalog.transcript` to the
sweep's verified text (the exporter reads only the unified table; the
catalog table is a shadow kept in sync, as in b1-b6). For the 2 title
fixes, also sets `photo_catalog.title_or_caption` AND
`unified_photo_catalog.subject_names` to the corrected title. Ships 62
formatted PDFs (one per applied record) under
`frontend/public/assets/archive_media/transcriptions/<photo_id>.pdf`; the
apply verifies every PDF in `pdf_manifest.json` (present + md5) BEFORE the
database is touched.

Text constructions, where the sweep's form required one (all documented
here, none silent):

- Batch 4g texts are the sweep's blockquote transcriptions verbatim
  (the 4e shape: the blockquote under the record's Transcription header).
- Batch 4h full-text records: the backticked lines after the verdict,
  verbatim; labelled lines (Caption:, Navigation links:, headline-for-an-
  adjacent-item, Pencil note:) are kept whole as part of the page's text;
  parenthetical sweep commentary lines are not record text and are dropped.
- Batch 4h summary records (10: 679, 2013, 2273, 2440, 2442, 2903, 2980,
  3059, 3060, 3061): the sweep gives a full-substance summary rather than a
  full transcription (long articles read in full; the stored text was a
  one-line topic label). The applied text is the article's headline block
  (each headline string asserted verbatim in the sweep's own TYPE VERDICT
  line for that record) followed by the sweep's summary verbatim. For 2980
  the "headline block" is the one sentence the sweep quotes as the item's
  substance. For 2903 the page's handwritten annotations block is appended
  after the summary, as the sweep records it.
- 2905 (CREATED) is the second scan of the 2903 newspaper page (sweep:
  "Same newspaper page as 2903"); it takes 2903's text byte-identical,
  the 2823/3536 cross-reference construction from b3/b5/b6.
- Watermark-only records (1379, 2648 CORRECTED; 2916 CORRECTED): the only
  text on the image is the source watermark; applied text is
  `www.Mitsawokett.com`, replacing the generated census boilerplate
  (1379, 2648) or the longer boilerplate variant (2916).
- 2647 (CREATED, Pierce Bible cover): the cover's gilt letters survive
  only as the fragments the sweep's verdict records ("Ho..." / "Bi...");
  applied text is those two fragments plus the sweep's own [illegible]
  remainder marker, one per line. Nothing is completed or guessed.
- 2860 (CREATED, Gould Bible blank presentation page): no lettering is
  legible on the cover in the image; the applied text is the scripture
  fragment the sweep's verdict quotes from the page, verbatim.
- 2622 (CREATED, cemetery sign): applied text is the sign's two heading
  lines plus [illegible] for the changeable-letter board, exactly as the
  sweep's verdict records them.
- 2733 / 2734 (CREATED, Cott Bible rulers): applied text is the
  backticked spans in each verdict line, verbatim (2733 one line, slashes
  as printed; 2734 two lines).

## Documented exceptions and judgment calls

- **Photo 2916 (batch 4h): summary-vs-section discrepancy.** Batch 4h's
  own summary lists 2916 under CREATED (and SWEEP_SUMMARY repeats it),
  but 2916's record section gives the verdict CORRECTED, and its stored
  text (the Mitsawokett watermark boilerplate) is live at PRESENT in both
  the audit and the fresh export. Section verdict and live data agree, so
  2916 is armed as CORRECTED at PRESENT. The applied set and totals are
  identical either way (46 records); only the verdict label differs. The
  extractor asserts this is the ONLY id-list difference between the
  extraction and the batch file's summary lists.
- **VERIFIED records (3659, 3660).** The stored transcription stands; the
  applied text is the live stored text itself (new_md5 == pre_md5), so on
  the live run both count as already-at-post-state (the b4 pattern). 3660's
  verdict quotes the item's verbatim text; the stored value is a structured
  record (header lines + "VERBATIM TEXT:" + that text, with the print dash
  rendered "--" where the sweep's quote prints an em dash); the extractor
  asserts the quote appears in the stored text under that one rendering
  substitution.
- **No pre-state exceptions.** The cross-tab is clean: every CORRECTED and
  VERIFIED record sits at PRESENT, every CREATED record at NONE, all 22
  NOT VERIFIABLE records at PRESENT. (Contrast b6's Muncey Bible records,
  which needed measured-state arming; b7 needs none.)
- **approximate_year / dates_mentioned metadata** on the 4g records (the
  sweep notes "Record" placeholders and year errors, e.g. 2873's 1835 for
  1836) is export metadata, not transcription text and not a title; not
  touched, per the b6 precedent.

## Title fixes: 2 armed, 9 flagged cases NOT armed

Arming rule (the program's settled rule): the sweep explicitly corrects
the subject named in the DISPLAY title, the live display title carries the
wrong text, and a non-composed replacement exists. Both armed fixes use
the b1 mechanism: new_title = the record's own catalog filename, which
correctly names the subject and the document. (That these sweep-header
names are the records' catalog filenames is verified by the catalog-wide
pattern: across batch 4h the sweep header equals the live title_or_caption
for 42 of 46 records, and b1's precedent record 3438 has the same shape --
an opaque scan-number local_image_path under a descriptive catalog
filename. Both records' title fields -- photo_catalog.title_or_caption AND
unified_photo_catalog.subject_names -- carry the identical census string
today, and the apply's title gate requires every current value to be the
armed pre-title or the new title.)

ARMED:
- 3442: "Record Federal Census - Harry Davis Household" ->
  "Harry_Davis_Marriage_Index_NJ.jpg". Sweep: catalogue title wrong as to
  type; the Harry Davis association is real (he is a groom in the 1938 New
  Jersey bride index: Ethel Clark married Harry Davis). The filename names
  the subject and the actual document.
- 3514: "Record Federal Census - Anna Miller Harmon Household" ->
  "Anna_Miller_Harmon_Delayed_Birth_Certificate.jpg". The record IS her
  Delaware delayed birth certificate (No. 20174, b. 20 Sep 1907); the
  filename names her and the document.

NOT ARMED (each flagged by the sweep; no fix written):
- 3439 (Eliza Johnson marriage register page), 3477 (John M. Davis
  marriage register page), 3487 (Eli Nawood marriage register page): the
  census title is wrong as to type, but the person it names is a genuine
  party to the record (bride/groom), and the records' filenames are opaque
  scan numbers ("31091_177986-00807.jpg" etc.) that supply no replacement.
  Type-only error with a correct subject: not armed (b6 precedent).
- 3513 (Martha E. Sammons delayed birth certificate): the catalogue title
  names Albert Harmon, who appears nowhere on the page -- the subject is
  wrong, not just the type -- but the filename is an opaque scan number
  ("i2252918-00009.jpg") and the sweep supplies no replacement title. Not
  armed.
- 3545 (Rachel Ann Jackson birth register page): the title names Charles
  Jackson; he is on the page but as a parent, not the register subject,
  and the record's filename ("Charles_Jackson_Birth_Register_Delaware.jpg")
  names the same man -- it does not correctly name the record's subject.
  Not armed.
- 3640 (Charles Marshall Coursey delayed birth certificate): the title
  names Charles L. Coursey, the father; the filename
  ("Charles_L_Coursey_Delayed_Birth_Certificate.jpg") names the father
  too, not the certificate's subject. Not armed.
- 3603 (Jeremiah Thompson delayed birth certificate): the title names the
  mother, Mary E. Thompson; the filename is an opaque scan number.
  Parent-as-subject with no replacement: not armed (the 4e precedent).
- 3634 (James Carmean marriage license): the title's "Ellen Hensley" is a
  misreading of Ellen (Hendley), a bride's mother named in the parents
  column; the filename is an opaque scan number and any corrected title
  would be composed, not supplied. Not armed.
- 2873 (William Gould birth certificate, 1836): the title fields do not
  carry the identical-string shape (title_or_caption is the filename;
  subject_names is a filename-derived string), the sweep's flag is a year
  error (1835 in the filename vs the certificate's 1836) plus a type
  label, and the filename itself carries the wrong year, so no valid
  new_title exists. Year errors are metadata, not titles (b6 precedent).
  Not armed.
- Batch 4h: no title fixes. The sweep's 4h title findings are type/subtype
  mismatches (obituaries filed as historical_document, cemetery
  photographs, the Sojourner masthead at 2014) with the subjects correctly
  named and no replacement title supplied; re-typing rides the taxonomy
  migration, as in b3/b5/b6.

## Gates (apply stops on any surprise)

1. Baseline counts equal the spec's armed baseline (all twelve counts).
2. PDF manifest verified (all 62 PDFs present in the pdf dir, md5 match)
   BEFORE the database is opened for writing.
3. Per-record pre-state: current transcription md5 equals the armed
   pre_md5, or already equals the new text (idempotent path).
4. Untouched gates: all 22 NOT VERIFIABLE records still at their armed
   pre-state md5.
5. Title gates: each title-fix record's current title values are the armed
   pre-title or the new title.
6. Backup first (`<db>.bak-transcription-apply-b7-<timestamp>`), single
   transaction, post-count assertions inside the transaction (only the
   transcription count may move, by exactly the number of NONE-armed
   records actually updated; every other count byte-identical).

Expected live result: "APPLIED. 60 records updated (2 already at post
state), 2 titles corrected." and upc_transcription_nonempty 873. A re-run
prints "ALREADY APPLIED".

## Files

- `apply_transcription_apply_b7.py` -- the apply (default DB path = the PC
  preservation DB; default spec = the spec next to it; default pdf dir =
  `frontend/public/assets/archive_media/transcriptions` resolved from the
  script's own location in the repo).
- `transcription_apply_b7_spec.json` -- armed spec (baseline + expected
  post counts, per-record pre-state md5s and new texts, untouched gates,
  title fixes).
- `pdf_manifest.json` -- per-PDF byte counts and md5s.
- `harness_transcription_apply_b7.py` -- 22-check harness: builds a mock
  DB with the live schema's relevant constraints, re-arms a TEMP copy of
  the spec from the mock's own pre-state (the shipped spec is never
  modified), assembles a PRISTINE branch-only tree (package files + the 62
  PDFs at the repo asset path) in a temp location, and invokes the apply
  from that tree exactly as a bare runner in a checkout would (no
  --pdf-dir). Includes two tamper-abort checks (each asserts the abort
  NAMES the tamper) and supports the negative control
  `HARNESS_OMIT_PDF=<file>`, which must FAIL the harness.
- `pdfs/` -- the 62 formatted PDFs (build staging; the branch carries them
  at the asset path above).

## Run order on the PC

1. Harness first: `python harness_transcription_apply_b7.py` -- expect
   22/22 PASS.
2. Apply against the live DB (defaults resolve the spec, manifest, and
   PDFs from the checkout).
3. Exporter + stats check: persons 3846, relationships 3920,
   upc_transcription_nonempty 873.
