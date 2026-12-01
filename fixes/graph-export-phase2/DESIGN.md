# Phase 2 design: documented-links graph export (APPROVED 2026-11-30)

Status: approved by Jequan 2026-11-30 (all three decisions as recommended). Sized by the Stage 1 and Stage 1B audits (AUDIT_RESULTS_2026-11-30.md in this folder). This package changes no schema and no existing table. It adds one export script, two generated output files, and a register.

## What it produces
- `frontend/public/api/documented-links.json`: nodes and edges for the whole family graph, every edge labeled with its evidence class.
- `frontend/public/api/documented-links.graphml`: the same graph for Gephi/Cytoscape, scalar attributes only.
- `fixes/graph-export-phase2/graph_export_register.json`: the reconciliation record for the run.
- The legacy `graph.json` is not touched. The static paths view is a follow-on package, not this one. The export script is standalone; it is not wired into `export_static_build_for_vercel.py`.

## Classification (approved precedence, exactly as sized in Stage 1B)
Each relationship row is classified by the first rule that matches:
1. type `cross_dataset_match` → **excluded** (identity link, not kinship; listed in the register, never an edge).
2. evidence_text contains "gedcom" (case-insensitive) → **asserted** (tree layer; by Jequan's 2026-11-28 ruling, tree/GEDCOM alone never counts as documented).
3. certainty `inferred_nlp`, or evidence_text NULL/empty → **asserted**.
4. certainty `census_confirmed` or `census_and_research` → **documented** (basis `census_certainty`).
5. evidence_text contains a 4-digit year (1650-2099 pattern as audited) → **documented** (basis `record_text_year`).
6. evidence_text contains a record keyword (census, certificate, deed, probate, obituary, bible, register, church, court, will; word boundaries) → **documented** (basis `record_text_keyword`).
7. Otherwise → **compiled** (basis `compiled_statement`): a one-line assertion from a compiled source page. Secondary evidence; never the terminal citation, so not documented, and not tree, so not asserted.

Armed live counts (Stage 1B): rows documented 863, compiled 953, asserted 2,029, excluded 98 (total 3,943). Asserted reconciles as GEDCOM 2,019 + inferred 2 + no-evidence 8.

## Edges and nodes
- One edge per unique unordered pair whose strongest row class is documented, compiled, or asserted (rank in that order). Pairs whose only rows are cross_dataset_match (97) get no edge. Family edges: 2,529 of 2,626 unique pairs.
- Edge fields: source/target person ids; `class` (strongest); `classes_present`; `relationship_types` (stored types verbatim); `parent_child` ({parent, child} when child_of/parent_of rows agree on direction, else null, conflicts counted in the register); `spouse` boolean; `shared_source_count` and `shared_source_ids`: the persona-layer sources attesting both endpoints through accepted links (NULL-source personas excluded), labeled in the file header as exactly that measure, not as the edge's citation count (no such count exists; citations hang on facts, not relationships); `rows`: every family row on the pair with id, type, certainty, class, basis, and evidence_text verbatim.
- Node fields: id, name, fact_count, citation_count (citations on the person's facts), persona_count (accepted persona links). No birth or death strings on nodes: the graph is a links view, and omitting dates keeps the file clear of the living-people redaction question entirely.
- Nodes are the endpoints of family edges. The register also gates the wider count of persons appearing in any relationship pair (1,875, armed from Stage 1).

## Gates (the export aborts and writes nothing on any failure)
- Baseline: persons 3,830; relationships 3,943; personas 23,458; person_persona_links 23,458.
- Row class counts equal the armed Stage 1B counts.
- The 8 NULL-evidence rows are exactly ids 25294-25301 (the duplicate-Lydia scaffolding cluster named in the audit).
- Pair counts by strongest class equal the armed counts; total pairs 2,626; family edges 2,529; persons in any pair 1,875.

## Spot-checks (report-only in the register; hand check by Orbit after the run)
Documented-graph path counts (simple paths, length <= 4, over documented-strongest pairs) for three pairs picked from the Stage 1 multi-path results: Agnes Beatrice Wright 9964 <-> Samuel Jackson 10725; Isaac W. Harmon 5921 <-> Lillie White 11872; John W Thompson 8679 <-> Mary Thompson 8837. After the run, Orbit hand-checks one path per pair against the live profiles before merge.

## Known limitation, stated on the record
The `record_text_year` basis over-captures: compiled narrative prose that mentions years lands in documented alongside genuine record quotations (Stage 1B Section 10 shows both kinds). The basis field keeps the subclass visible on every edge, and the outputs are labeled an evidence-text classification, not a per-link proof audit. Tightening this is Phase 3.1 (fact-level evidence grades), not this package.

## Standing cautions
- The export opens the database read-only and writes only its three output files.
- Package scripts from earlier phases (legacy auto-merge tooling) stay untouched and unrun.
