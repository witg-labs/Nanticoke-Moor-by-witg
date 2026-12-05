# SPEC: `harmony-cemetery-atlas`

## Problem & Audit Basis
Armed from `chore/combined-audit-detach-harmony-treehide` (`3010b2e89a3984e372e0c8c00496278fcaaa146b`) and `ARMING.md`:
- `places.place_id = 89` holds `"Harmony United Methodist Cemetery"` (`Millsboro, Sussex County, Delaware`, `38.612, -75.215`), referenced by `13` `Burial` facts in `facts`.
- `cemeteries` holds `13` rows (`cemetery_id` 1..13, linked to `place_id` 75..87) and has no row for `place_id = 89`.
- Both `pipeline/export/export_static_build_for_vercel.py` (lines 799–818) and `server.py` (lines 1313–1322, 1422–1440) build `/api/cemeteries.json` exclusively from `cemeteries` left-joined to `tombstone_cemetery_links`. Because Harmony has no `cemeteries` row, the Atlas omits it completely.
- The combined audit verified `0` burial/tombstone photos attached to the `13` persons buried at `place_id = 89` and `0` tombstone/cemetery photos catalog-wide mentioning Harmony. Therefore Harmony ships with `0` rows in `tombstone_cemetery_links` (`tombstones: []`, `tombstone_count: 0`). Do NOT fabricate tombstone links from `Burial` facts.

## Armed Row (`cemeteries`)

| Field | Armed Value | Convention Notes vs Existing UM Rows (`76`, `79`, `80`) |
| --- | --- | --- |
| `name` | `Harmony United Methodist Cemetery` | Verbatim from `places[89].name`. |
| `locality` | `Millsboro / Indian River Hundred` | Matches existing UM neighbor `cemetery_id = 5` (`Israel United Methodist Cemetery`, `place_id = 79`, also `parent_place_id = 30` Indian River Hundred), combining `Millsboro` from `places[89].standardized_name` with `Indian River Hundred` from `places[89].parent_place_id` / `historical_notes`. |
| `county` | `Sussex` | Verbatim from `places[89].county` (matches UM rows `79` and `80`). |
| `state` | `DE` | Verbatim from `places[89].state` (matches UM rows `76`, `79`, `80`). |
| `latitude` | `38.612` | Verbatim from `places[89].latitude`. |
| `longitude` | `-75.215` | Verbatim from `places[89].longitude`. |
| `affiliation` | `United Methodist` | Existing UM rows use three distinct community labels (`Moor Community Church`, `Nanticoke Indian Community`, `African American & Moor`) with no single UM convention, whereas AME/Episcopal rows use denominational labels; package decision prompt Steps 2 & 5 explicitly specify `'United Methodist'`, grounded in `places[89].historical_notes`. |
| `historical_notes` | `Historic cemetery of Harmony United Methodist Church in Indian River Hundred.` | Verbatim from `places[89].historical_notes`. |
| `place_id` | `89` | Foreign key to `places.place_id = 89`. |

## Execution Contract
1. **Required package files**: `SPEC.md`, `ARMING.md`, `harmony_cemetery_spec.json`, `apply_harmony_cemetery.py`. Missing any required file aborts immediately.
2. **Integrity & tamper verification**: Verify `arming_digest_sha256` over the armed payload AND cross-check every `places[89]`-derived field (`name`, `county`, `state`, `latitude`, `longitude`, `historical_notes`) against live `places[89]` inside the transaction. Any mismatch aborts naming the exact tampered field and value.
3. **Backup first**: Copy `--db` to `<db>.bak-harmony-cemetery-atlas-<timestamp>` before opening the write transaction.
4. **Schema discovery**: Read `PRAGMA table_info(cemeteries)` and verify all insert target columns exist before composing `INSERT INTO cemeteries (...)`.
5. **Baseline & collision gates** inside `BEGIN IMMEDIATE`:
   - `persons=3846`, `facts=25906`, `citations=35489`, `relationships=3920`, `sources=2720`, `person_photos=3165`, `unified_photo_catalog=2886`, `fact_quality_flags=79`, `upc_transcription_nonempty=891`, `tombstone_cemetery_links=111`.
   - `cemeteries=13` on initial apply (or `14` on idempotent re-run when `place_id = 89` already exists with identical armed field values).
   - Check `UNIQUE(name, state)` collision on `(name, state)` where `place_id != 89`; abort & rollback on any collision or partial drift.
6. **Expected output**:
   `APPLIED. 1 cemetery row inserted (0 already present). Post counts: cemeteries 14`
   with every other baseline count unchanged.
