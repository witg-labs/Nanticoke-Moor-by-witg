# Phase 1: Persona Layer. Design for Review

Status: APPROVED by Jequan 2026-11-30, all three decisions below as designed (cluster key (person, source); persona_facts empty at backfill; Phase 3 items fenced out). PC audit ran clean 2026-11-30: 23,458 clusters, core counts at the post-Hersel baseline, 25 fingerprints captured in AUDIT_RESULTS_2026-11-30.md. Package build follows.
Source brief: `~/workspace/your_files/archive-architecture-upgrades-2026-11-30.md`
(approved by Jequan 2026-11-30). This design follows the usual
discipline: audit first (script ships with this design), design
review, then package build with harness, PC apply, PR, production
counts.

Baseline note: the brief's baseline (3,831 persons) predates the
Hersel merge (PR #74, live 2026-11-30). The Phase 1 audit
re-baselines; the package arms its counts from that audit, as
always. Post-Hersel expectations: persons 3830, facts 25942,
citations 35542, relationships 3943, sources 2714,
person_photos 3215.

## Schema (three new tables, nothing altered)

```sql
CREATE TABLE personas (
    persona_id       INTEGER PRIMARY KEY,
    source_id        INTEGER,          -- the source of the mention
    citation_id      INTEGER,          -- single-citation mentions (new ingest); NULL for backfill clusters
    name_as_recorded TEXT,             -- the name as the record gives it
    recorded_text    TEXT,             -- JSON: what the record states (see below)
    created_by       TEXT NOT NULL,    -- package that created the persona
    created_at       TEXT NOT NULL
);
CREATE TABLE persona_facts (
    persona_fact_id  INTEGER PRIMARY KEY,
    persona_id       INTEGER NOT NULL,
    fact_type        TEXT NOT NULL,    -- mirrors facts.fact_type (NOT NULL, same rule)
    date_string      TEXT,
    place_string     TEXT,
    value_string     TEXT,
    place_id         INTEGER
);
CREATE TABLE person_persona_links (
    link_id     INTEGER PRIMARY KEY,
    persona_id  INTEGER NOT NULL,
    person_id   INTEGER NOT NULL,
    status      TEXT NOT NULL,         -- accepted / rejected / unreviewed
    rationale   TEXT,
    decided_in  TEXT,                  -- package that decided; NULL while unreviewed
    decided_at  TEXT,
    UNIQUE (persona_id, person_id)
);
CREATE INDEX idx_personas_source ON personas (source_id);
CREATE INDEX idx_persona_facts_persona ON persona_facts (persona_id);
CREATE INDEX idx_links_person ON person_persona_links (person_id);
CREATE INDEX idx_links_persona ON person_persona_links (persona_id);
CREATE INDEX idx_links_status ON person_persona_links (status);
```

No foreign keys, matching the existing schema's style (the current
tables declare none; integrity is enforced by package gates and
the exporter's checks, as today). No existing table is altered,
so the exporter and the site cannot notice this phase.

## Backfill (the package's one big move)

Unit: one persona per **citation cluster**, keyed
(person_id, source_id) through citations -> facts -> person. A
cluster is every citation from one source on one profile: the
closest thing the current data has to "one mention of this person
in one source."

- `personas.source_id` = the cluster's source; `citation_id` =
  NULL (a cluster can hold many citations; they are listed in
  recorded_text).
- `name_as_recorded`: the value of a Name fact among the
  cluster's facts when one exists (the audit counts how often);
  otherwise the profile's concluded name, with recorded_text
  marking `"name_from": "profile"` versus `"name_fact"` so the
  two are never confused later.
- `recorded_text` JSON: `{"citation_ids": [...], "fact_ids": [...],
  "evidence_texts": {citation_id: text-or-null}, "name_from": ...}`.
  Everything the cluster's citations say, verbatim, nothing
  interpreted.
- `persona_facts` is **not** populated by the backfill. The
  concluded facts stay exactly where they are; copying them into
  persona_facts would manufacture a second, divergent fact store
  and would force arbitrary choices when one fact is cited by two
  sources. Persona_facts earns its rows from new ingest, where a
  record's statements are captured before anyone concludes.
- One link per persona: status `accepted`, rationale
  "accepted-by-backfill: this source's citations already sit on
  this profile; the link records the pre-layer state unchanged",
  decided_in `persona-layer-phase1`.
- created_by `persona-layer-phase1` on every backfill persona.

Expected size: the audit reports the cluster count (likely in the
tens of thousands). Personas and links grow by that count each;
persons, facts, citations, relationships, sources, person_photos
do not change at all.

## The gate that proves the backfill moved nothing

The audit fingerprints 25 profiles (six conflation alumni: 439,
3591, 8158, 10097, 10098, 12019; plus evenly spaced ids) as
sha256 over each profile's full fact rows, citation rows, and
touching relationship rows. The package arms those fingerprints
from the audit; its verify step recomputes them after the
backfill and aborts unless all 25 are identical, on top of the
usual exact-count gates for the six core tables.

## Ingest rule (effective with this package)

The archive's real ingest path today is the package discipline
itself (fixes/ applies) plus one-off pipeline scripts. The rule:

1. New record material enters as personas first: one persona per
   mention, its statements in persona_facts, its citation on the
   persona.
2. A persona joins a profile only through a person_persona_links
   row. Name-only matches are created `unreviewed`, never
   auto-accepted. Acceptance requires the prevention rule's test
   (the record's text matches the profile's own life: name plus a
   date, place, spouse, or parent) and is recorded with rationale
   and deciding package.
3. Rejected links are kept. A rejection is the evidence that
   stops the next identical name match from being re-proposed.
4. Concluded facts are added to a profile only from accepted
   personas (or, as today, directly by a correction package that
   cites its record; the package then also files the persona and
   the accepted link, so the buffer stays complete).
5. The legacy pipeline/clean auto-merge scripts
   (auto_merge_duplicates, auto_merge_all_duplicates_and_purge_junk,
   merge_duplicate_persons and kin) predate the layer and merge
   concluded persons directly. They are not re-run against the
   layered database without a fresh review; this design records
   that as a standing caution, and the package's SPEC will list
   them by name.

## Harness plan

Mock at live counts with the real constraints (including the new
tables' NOT NULLs). Seeds: three profiles with citation clusters
of different shapes (single-source, multi-source fact, null-text
citations), runs the backfill logic, and checks: persona and link
counts equal the mock's cluster count; every link accepted with
the backfill rationale; the six core tables byte-identical
(fingerprint check on the seeded profiles); a second run is a
no-op (idempotency keyed on created_by = 'persona-layer-phase1'
plus cluster uniqueness in code: a persona already exists for
(source_id, person) with an accepted link); a tampered mock
(a concluded fact edited after arming) aborts on the fingerprint
gate.

## Decisions for Jequan

1. **Cluster key**: (person, source) as above. Alternative is one
   persona per citation (finest grain, several times more rows,
   most clusters are multi-citation mentions of the same record).
   Recommendation: (person, source).
2. **persona_facts empty at backfill** (above). Alternative is
   copying concluded facts into every claiming persona, which
   duplicates the fact store. Recommendation: empty.
3. **Scope fence**: change_events (Phase 3.2) and evidence grades
   (Phase 3.1) stay out of this package even though both are
   small; Phase 1 lands alone so its gate stays clean.
   Recommendation: keep fenced.

## After approval

Build order: finalize counts and fingerprints from the PC audit,
write apply + harness, run harness here, push to branch
`feat/persona-layer-phase1`, PC apply, verify from origin, PR,
all check runs green, merge, production counts unchanged
(persons 3830, facts 25942, citations 35542, relationships 3943)
with personas/links present in the DB (the export does not carry
them in this phase; DB counts verified from the apply register).
