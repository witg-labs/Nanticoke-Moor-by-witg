# Package transcription-apply-b1 — Batch 1 death-certificate transcriptions

Built 2026-12-03. Branch: `fix/transcription-apply-b1`. Folder: `fixes/transcription-apply-b1/`.

## What this package does

Applies the 2026-12-03 document-text verification sweep's batch 1 verdicts
(death certificates, 52 records) to the live catalog:

- **50 records** (45 CORRECTED + 5 CREATED: 1521, 2908, 2909, 2910, 2986):
  `unified_photo_catalog.transcription` is set to the sweep's verified text,
  taken verbatim from `document-sweep/BATCH1_death_certificates.md` (only the
  section scaffolding was stripped; `[illegible]` markers preserved), and
  `photo_catalog.transcript` is set to the same value so the exporter-read
  table and its shadow stay in sync. The exporter reads transcription text
  ONLY from `unified_photo_catalog.transcription` (audit, exporter lines
  192/269/554/569).
- **12 title fixes** (see below): `photo_catalog.title_or_caption` and
  `unified_photo_catalog.subject_names` are both set to a corrected title.
  The exporter composes titles as
  `COALESCE(photo_catalog.title_or_caption, upc.subject_names, upc.normalized_filename)`,
  so both fields are set.
- **2 records are never written**: 3547 and 3596 (NOT VERIFIABLE — Ancestry
  JSON metadata stubs, no image exists). They are gated unchanged instead.
- **50 formatted PDFs**, one per applied record (header: corrected/current
  title, photo_id, sweep identification line; body: the transcription in a
  serif face), staged for `frontend/public/assets/archive_media/transcriptions/<photo_id>.pdf`
  with `pdf_manifest.json` mapping photo_id → path + md5. This package creates
  NO catalog rows for the PDFs; link wiring is a later exporter package.

## Title pattern used

The correctly titled batch-1 records carry descriptive filename-style titles
of the form `<Surname>_<Given names>_DC_DeathCertificate_<death year>.jpg`
(e.g. photo 2679: `Carney_James_H_DC_DeathCertificate_1921.jpg`; photo 3092:
`Reed_Allen_DC_4_DeathCertificate_1929.jpg`). All 12 corrected titles follow
that dominant form, naming the record's ACTUAL deceased per the sweep's
zoom read, with the death year from the certificate.

## Title fixes (12)

The last 14 batch-1 records (3438–3643) all carried false
"Record Federal Census - X Household" titles; two of them (3547, 3596) are
the untouched NOT VERIFIABLE stubs, leaving 12 fixes. In 9 of the 12 the
titled person was not the deceased (a parent, spouse, or mother named on the
certificate); in the other 3 the titled person was the deceased but the
document kind in the title was still false.

| photo_id | old title (audit) | deceased (sweep) | new title |
|---|---|---|---|
| 3438 | Record Federal Census - Eliza Davis Household | Eliza Davis, d. 1889 | Davis_Eliza_DC_DeathCertificate_1889.jpg |
| 3479 | Record Federal Census - Mary Davis Household | Morris Davis, d. 1916 | Davis_Morris_DC_DeathCertificate_1916.jpg |
| 3515 | Record Federal Census - Bane Harmon Household | Daniel Harmon, d. 1920 | Harmon_Daniel_DC_DeathCertificate_1920.jpg |
| 3517 | Record Federal Census - Berttha Simon Household | Beatha Simon, d. 1960 | Simon_Beatha_DC_DeathCertificate_1960.jpg |
| 3518 | Record Federal Census - Boan Harmon Household | Lillie Jane Harmon, d. 1927 | Harmon_Lillie_Jane_DC_DeathCertificate_1927.jpg |
| 3543 | Record Federal Census - Bessie Hemby Household | Bessie Hemby, d. 1964 | Hemby_Bessie_DC_DeathCertificate_1964.jpg |
| 3546 | Record Federal Census - Charles Jackson Household | Lillie M. Clark, d. 1916 | Clark_Lillie_M_DC_DeathCertificate_1916.jpg |
| 3595 | Record Federal Census - Armelia Household | David P. Street, d. 1911 | Street_David_P_DC_DeathCertificate_1911.jpg |
| 3601 | Record Federal Census - Mary E Household | John W. Thompson, d. 1945 | Thompson_John_W_DC_DeathCertificate_1945.jpg |
| 3604 | Record Federal Census - Naomi Thompson Household | John W. Thompson, d. 1921 | Thompson_John_W_DC_DeathCertificate_1921.jpg |
| 3635 | Record Federal Census - Sina Ridgway Household | Matilda Johnson, d. 1913 | Johnson_Matilda_DC_DeathCertificate_1913.jpg |
| 3643 | Record Federal Census - John Coursey Household | Alberta Marcella Coursey, d. 1971 | Coursey_Alberta_Marcella_DC_DeathCertificate_1971.jpg |

The other 38 touched records' current titles were each checked against the
sweep's named deceased for that record: all 38 name the record's own deceased,
so no further title fixes are included. Two are name variants of the same
person, not wrong-person titles, and are left as-is: photo 2679's title says
"James H" where the certificate reads "Jno. H. Carney"; photo 2989's title
says "Lavinia" where the certificate reads "Luvenia Miller [as written]".

## Gates (armed from the PC audit, never hand-copied)

Source audit: branch `chore/transcription-apply-audit` @
`bac57508723f8ef3431e1219a2b2a28de96674f4`. Every per-record pre-state md5 in
`transcription_apply_b1_spec.json` was extracted mechanically from that
audit's Section 2D lines and cross-checked against them by script.

- Baseline counts (must match before any write): persons 3846, facts 25906,
  citations 35489, relationships 3920, sources 2720, person_photos 3209,
  person_obituaries 122, personas 23477, person_persona_links 23477,
  unified_photo_catalog 2886, photo_catalog 2886,
  upc non-empty transcriptions 608.
- Per-record pre-state: each of the 52 batch-1 records must sit at exactly its
  armed pre-state md5 (or already at its post-state md5, for idempotent
  re-runs); anything else aborts with no writes.
- Expected non-empty transcription delta, computed from the audit's
  per-record states: 45 of the 50 targets are PRESENT (count unchanged) and
  exactly 5 are NONE (1521, 2908, 2909, 2910, 2986), so the non-empty count
  moves **608 → 613**. All other counts are unchanged; this package touches
  no persons/facts/citations/relationships rows.
- Post-state, verified inside the transaction before commit: all 50 records
  at their new md5 in BOTH tables, all 12 titles at their new value in BOTH
  tables, 3547/3596 still at their pre-state md5, all counts at expected.
- The apply is backup-first (timestamped copy beside the DB), single
  transaction, and idempotent: a re-run prints ALREADY APPLIED and writes
  nothing. The catalog fingerprint function materializes its outer query
  with fetchall before any inner query (shared-cursor rule).

## Harness

`harness_transcription_apply_b1.py` builds a mock DB mirroring the live
schema (audited column sets; every live unique constraint mirrored, including
persons.name UNIQUE and relationships UNIQUE(person_a_id, person_b_id,
relationship_type)), re-arms a TEMP copy of the spec from the mock's own
pre-state (the shipped JSON is never modified and stays byte-identical with
the live-armed values), runs the apply, and gates the post-state, the
idempotent re-run, and two stop-on-surprise aborts (tampered pre-md5,
tampered baseline count). Result: **HARNESS COMPLETE: 22/22 checks passed**,
run twice.
