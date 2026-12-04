# Package transcription-apply-b6 — Batch 4e marriage + 4f bible transcriptions

Built 2026-12-04. Branch: `fix/transcription-apply-b6`. Folder: `fixes/transcription-apply-b6/`.

## What this package does

Applies the 2026-12-03 document-text verification sweep's batch 4e and 4f
verdicts (49 marriage records + 37 bible records) to the live catalog:

- **76 records** (66 CORRECTED + 10 CREATED):
  `unified_photo_catalog.transcription` is set to the sweep's verified text
  and `photo_catalog.transcript` is set to the same value so the
  exporter-read table and its shadow stay in sync. The exporter reads
  transcription text ONLY from `unified_photo_catalog.transcription`
  (audit, exporter lines 192/269/554/569).
  - **Verdict counts, cross-checked mechanically:** neither batch file
    carries an internal tally line, so the extractor's per-section tallies
    are checked against the sweep summary's own lines: batch 4e reads
    V0 / C37 / Cr2 / NV10 and batch 4f reads V0 / C29 / Cr8 / NV0, and the
    extractor agrees exactly on both. The audit cross-tab across all 86:
    every CORRECTED record sits at pre-state PRESENT and every NOT
    VERIFIABLE record at PRESENT; the CREATED records split 4 NONE /
    6 PRESENT (the exception documented below).
  - **Text extraction (the two files have different shapes):** batch 4e's
    texts are the blockquote blocks under each section's Transcription
    header, joined with newlines, " / " separators preserved verbatim.
    Three 4e records carry no blockquote of their own: **3542** and
    **3704** are duplicate images whose verdict lines read "Full
    transcription at photo 3536 / 3434"; their applied text is the source
    record's, byte-identical by construction (the b5 2823 precedent).
    **2997** (the annotated duplicate of the 2995 register page) carries
    its transcription inline on the header line: the sweep's composite
    statement incorporating 2995's row by reference plus this copy's own
    annotation-strip transcription; it is applied verbatim. Batch 4f's
    texts are the backtick-quoted entry bullets following each
    TRANSCRIPTION VERDICT line, backticks stripped, with everything else
    kept verbatim (column labels, group headers, bracketed annotations,
    and the CONFLICT FLAG note bullets on 2615 and 3004).
  - **The 2862 construction:** photo 2862 is the Gould Bible's printed
    marriage-certificate frontispiece, never filled in. The sweep gives it
    no transcription bullets because there is no handwriting to transcribe;
    its CORRECTED verdict rests on the stored compiled-metadata text
    describing people who are not on the page. Its applied text is the two
    printed-form fragments quoted verbatim in the sweep's own TYPE VERDICT
    ("WHAT GOD HATH JOINED TOGETHER LET NOT MAN PUT ASUNDER" / "This
    Certifies THAT THE RITE OF HOLY MATRIMONY WAS CELEBRATED BETWEEN ..."),
    one per line, ellipsis as the sweep prints it. Nothing is composed
    beyond joining the sweep's two quotations.
  - **The CREATED-at-PRESENT exception:** six of batch 4f's eight CREATED
    records (2918, 2919, 3001, 3002, 3003, 3004 — the James P. Muncey and
    James H. Muncey Bibles) carry short OCR scraps in the catalog
    (4–258 chars, e.g. "tearanrg", "p(C)") that the sweep's reader recorded
    as "no stored text". The audit and the live export agree byte-for-byte
    that the six sit at PRESENT. They keep the sweep's CREATED verdict
    label; their pre-states are armed from the live data, and the
    non-empty delta below is computed from the armed states.
  - **10 records are gated NOT VERIFIABLE** (all of batch 4e's Ancestry
    metadata stubs with no image: 3429, 3432, 3433, 3435, 3469, 3470,
    3471, 3472, 3473, 3480). They sit in the spec's `untouched` list at
    their armed pre-states (all PRESENT: the stubs' generated metadata
    cards) and the apply aborts if any of them has moved.
- **No title fixes** (see below).
- **76 formatted PDFs**, one per applied record (header: current display
  title, photo_id, sweep identification line; body: the transcription in a
  serif face), staged for `frontend/public/assets/archive_media/transcriptions/<photo_id>.pdf`
  with `pdf_manifest.json` mapping photo_id → path + md5. The PDFs are NOT
  in this branch push; they are uploaded to the branch separately and the
  apply verifies every one against the manifest before touching the DB.
  This package creates NO catalog rows for the PDFs; link wiring is a later
  exporter package.
- **No re-typing:** the sweep's TYPE verdicts reclassify many of these
  records (register pages and returns filed as certificates, a bond filed
  as a certificate, typed transcripts filed as Bible pages). Re-typing
  belongs to the taxonomy program, not this package; this package applies
  transcription text only.

## Title fixes (0)

A title fix is armed only where the sweep explicitly corrects the subject
named in the record's DISPLAY title, the live display title contains that
wrong text in both title fields, AND a replacement title exists that is
not composed by the builder: the record's own correctly-naming filename
(the b1 mechanism), a minimal string substitution inside the existing
title (b2/b5), or a replacement supplied verbatim by the sweep (b3).
Batch 4e's flagged titles fail that rule as follows:

- **The ten parent-as-subject marriage certificates** (3428 "Charles M.
  Davis", 3430 "Eliza Davis", 3431 "Elsie Rebecca Davis", 3434 "Hersel
  Davis", 3440 "George Alonzo Davis", 3519 "Bowen Harman", 3537 "Amanda
  Waples", 3541 "Charles Jackson", 3544 "Charles Jackson", 3639 "Charles
  L Coursey"): the sweep's TYPE verdicts establish that the catalogue
  title names a parent from the certificate's parent fields, not a party
  to the marriage, and both title fields do carry the identical wrong
  string ("Marriage/Record Federal Census - <Parent> Household", verified
  against the live export). But the sweep supplies no replacement title,
  and the records' filenames are opaque scan numbers (TH-266-…, 31091_…,
  43068_…, 48336_…), so the b1 filename mechanism has nothing to draw on.
  A corrected title would have to be composed, which no package in this
  program has done. NOT ARMED; the ten ride the taxonomy/title pass with
  the couples named in the sweep's verdicts (3428: Layton S. Davis &
  Janice B. Norwood; 3430: John H. Davis & Ella Harris; 3431: Arthur B.
  Johnson & Mildred B. Clark; 3434: Maurice Allen Mosley & Ardith P.
  Harmon; 3440: Willie Edward Lewis & Margaurite Helen Davis; 3519:
  Samuel Harman & Mary C. Davis; 3537: George Edward Waples & Helen
  Watiass; 3541: Raymond R. Hall & Rachel A. Jackson; 3544: Sidney Clark
  & Lillie May Jackson; 3639: Charles M. Coursey & Cecelia Sterrett).
- **3427**: the catalogue title ("Marriage Federal Census - Charles Davis
  Household") is a generated mislabel, but the sweep states the named
  person IS the groom; only the record-type label is wrong and no
  replacement title is supplied. NOT ARMED.
- **3443**: the title names "Harry E Davis"; the sweep's flag is an
  identity flag (the register page's Harry E. Davis is a Portland, Oregon
  man with nothing tying him to the Delaware family), not a title
  correction, and no replacement is supplied. NOT ARMED.
- **825 / 2811**: the catalogue names the bride "Geneva Cuff" (and 825's
  groom "Harry H. Durham") where the documents read Geneva M. Coombs /
  Harris H. Durham (825) and Geneva Durham (2811). The two title fields
  hold DIFFERENT strings (the filename in `title_or_caption`, a different
  generated string in `subject_names`), so the two-field gate cannot arm
  them — the same shape that governed b5's skips for 2854/3025. 825's
  corrected bride surname is also an uncertain reading in the sweep
  itself. NOT ARMED.
- **3065**: the filename-derived title says "Mass" for a New Jersey
  record; the two title fields hold different strings. NOT ARMED (same
  two-field shape).
- **2944 / 2874 / 3063**: the sweep flags `approximate_year` errors
  (1821 for 1832; 2002 for 1866; 2013 for 1873), not display titles.
  Metadata corrections, not title fixes; not this package.

Batch 4f carries no title flags.

## Gates (armed from the PC audit AND the live export, never hand-copied)

Source audit: branch `chore/transcription-apply-audit` @
`bac57508723f8ef3431e1219a2b2a28de96674f4`. Every per-record pre-state md5
in `transcription_apply_b6_spec.json` was taken from the live photos.json
export fetched fresh on 2026-12-04 and cross-checked mechanically against
that audit's Section 2D lines: the live export and the audit agree on all
86 records (state and md5). Batches b1, b2, b3, b4, and b5 touched disjoint
record sets (verified: zero overlap with b6's 86 ids), so no earlier apply
has moved any b6 pre-state.

- Baseline counts (must match before any write): persons 3846, facts 25906,
  citations 35489, relationships 3920, sources 2720, person_photos 3209,
  person_obituaries 122, personas 23477, person_persona_links 23477,
  unified_photo_catalog 2886, photo_catalog 2886,
  upc non-empty transcriptions **845** (post-b5; confirmed in the live
  export at build time).
- Per-record pre-state: each of the 76 records must sit at exactly its
  armed pre-state md5 (or already at its post-state md5, for idempotent
  re-runs); anything else aborts with no writes. The 10 untouched records
  are gated the same way.
- Expected non-empty transcription delta, computed from the armed
  pre-states: of the 76 targets, 72 are PRESENT (count unchanged) and
  exactly 4 are NONE (825, 1719, 2920, 2921 — all CREATED), so the
  non-empty count moves **845 → 849**. All other counts are unchanged;
  this package touches no persons/facts/citations/relationships rows.
- Post-state, verified inside the transaction before commit: all 76
  records at their new md5 in BOTH tables, all counts at expected.
- The apply is backup-first (timestamped copy beside the DB), single
  transaction, and idempotent: a re-run prints ALREADY APPLIED and writes
  nothing. The catalog fingerprint function materializes its outer query
  with fetchall before any inner query (shared-cursor rule). The apply's
  default `--pdf-dir` is the in-repo asset path resolved from the script's
  own location; every PDF in the manifest is verified present with a
  matching md5 BEFORE the DB is touched.

## Harness

`harness_transcription_apply_b6.py` builds a mock DB mirroring the live
schema (audited column sets; every live unique constraint mirrored, including
persons.name UNIQUE and relationships UNIQUE(person_a_id, person_b_id,
relationship_type)), re-arms a TEMP copy of the spec from the mock's own
pre-state (the shipped JSON is never modified and stays byte-identical with
the live-armed values), runs the apply, and gates the post-state, the
idempotent re-run, and two stop-on-surprise aborts (tampered pre-md5,
tampered baseline count; both tamper checks require the abort output to
NAME the tamper, so a PDF-missing abort fails them).

The apply under test is never the build-dir copy: the harness assembles a
pristine branch-only tree (package files + the 76 PDFs at
`frontend/public/assets/archive_media/transcriptions/`, sourced from the
repo asset path when it exists, else from the build staging folder) and runs
that copy with no `--pdf-dir`, exactly as a bare runner in a checkout would.

Results: **HARNESS COMPLETE: 22/22 checks passed**, run twice in the build
dir and once in a simulated checkout containing only branch contents (PDF
source reported as the repo asset path). Negative control: with
`HARNESS_OMIT_PDF=825.pdf` the harness FAILS (12/22, aborting on the
missing PDF by name, both tamper checks correctly failing; b5's control
failed at 11/22 — the one-check difference is this package's empty
title-fix list, whose check passes trivially even in the broken run);
restored, it returns to 22/22.
