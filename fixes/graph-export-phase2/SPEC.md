# Phase 2 package spec: documented-links graph export

Design: DESIGN.md (approved 2026-11-30). Sizing audits: AUDIT_RESULTS_2026-11-30.md; audit scripts audit_graph_phase2.py and audit_graph_phase2b.py are the exact scripts that produced them.

## Files
- export_documented_links.py: the export. Opens the DB read-only (mode=ro), classifies every relationship row by the approved precedence, collapses rows to unique pairs, and writes frontend/public/api/documented-links.json, frontend/public/api/documented-links.graphml, and graph_export_register.json in this folder.
- graph_export_spec.json: the armed expectations (baseline, row classes, pair classes, totals, the 8 NULL-evidence row ids, spot-check pairs). The shipped file carries the live-armed values and is never rewritten by a run.
- harness_graph_export.py: mock-database harness (29 checks, including a tampered-spec negative test). Never name it test_*.py; repo CI collects bare pytest at the root.

## Run order
1. python3 fixes/graph-export-phase2/harness_graph_export.py (must print HARNESS COMPLETE, 29/29).
2. python3 fixes/graph-export-phase2/export_documented_links.py (must print EXPORT COMPLETE; any gate failure aborts before writing).
3. Read graph_export_register.json: gates_passed true; row_classes documented 863 / compiled 953 / asserted 2029 / excluded 98; family_edges 2529; nodes_exported reported (endpoints of family edges); spot_checks carry the three pairs' documented path counts.

## Commit scope
Stage selectively, never git add -A: fixes/graph-export-phase2 and frontend/public/api/documented-links.json and frontend/public/api/documented-links.graphml. The two audit scripts stay in the folder as the sizing record. Untracked *-audit.txt logs or other stray files are not part of this package.
