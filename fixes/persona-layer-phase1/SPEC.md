# Phase 1: Persona Layer. Package Spec

Status: APPROVED by Jequan 2026-11-30 (all three design decisions
as designed in DESIGN.md). Audit armed from the PC run of
2026-11-30 (AUDIT_RESULTS_2026-11-30.md).

## What this package does

Creates three new tables (personas, persona_facts,
person_persona_links) and backfills one persona per citation
cluster, keyed (person_id, source_id) through citations -> facts,
each with one accepted link recording the pre-layer state. No
existing table is altered. persona_facts is created empty; it
earns rows from future ingest only. The exporter does not read
the new tables in Phase 1, so the site cannot change.

## Armed expectations (persona_layer_package.json)

- Core counts: persons 3830, facts 25942, citations 35542,
  relationships 3943, sources 2714, person_photos 3214.
- Clusters: 23,458 personas and 23,458 links; 3,821 persons with
  at least one cluster; all 35,542 citations covered.
- 25 profile fingerprints from the audit; the apply recomputes
  them before and after the backfill, inside the transaction,
  and aborts unless all 25 are identical.
- The 9 persons with no citations (12008-12016, the Whittington
  Clark split scaffolding) get no persona; they are named in the
  spec and the register so the coverage gap is on record.

## Gates

Backup first; single transaction; pre-flight exact counts,
fingerprints, cluster count; post-insert counts (personas,
links, persona_facts = 0, all links accepted); counts and
fingerprints re-verified before commit. Stop-on-surprise: a
personas table holding rows from any other creator, or a partial
prior state from this package, aborts the run. Idempotent re-run
keyed on created_by = 'persona-layer-phase1' verifies and exits
0 without writing.

## Ingest rule (effective with this package)

Per DESIGN.md: new record material enters as personas first;
name-only matches are created unreviewed, never auto-accepted;
acceptance requires the prevention rule's test and is recorded
with rationale and deciding package; rejected links are kept;
concluded facts come only from accepted personas or from a
correction package that also files the persona and link.

Standing caution: the legacy pipeline/clean auto-merge scripts
(auto_merge_duplicates.py,
auto_merge_all_duplicates_and_purge_junk.py,
merge_duplicate_persons.py and kin) predate the layer and merge
concluded persons directly. They are not to be re-run against
the layered database without a fresh review.

## Null evidence_text

7,423 citations carry NULL evidence_text. They stay NULL in the
personas' recorded_text. No text is generated for them, ever;
the gap shrinks only when a later package touches the same
record for real work and captures the text then. See
AUDIT_RESULTS_2026-11-30.md.

## Files

- DESIGN.md: the approved design.
- AUDIT_RESULTS_2026-11-30.md: the PC audit and its analysis.
- audit_persona_layer.py: the read-only audit (already run).
- persona_layer_package.json: the armed spec (live values; the
  harness re-arms its own temp copy for the mock and never
  touches this file).
- apply_persona_layer.py: the apply.
- harness_persona_layer.py: the mock harness (never name a
  harness test_*.py; CI collects those).
- persona_layer_register.json: written by the apply at run time.
