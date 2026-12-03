# Media dedup removal package (2026-12-02)

Re-verified against current main (a8baff0d, tree API, not truncated) on 2026-12-02 by Orbit, per Jequan's go-ahead in the Archive Photo Intake chat.

## Re-verification result
- Snapshot (stale local tree): 3,383 files, 438 duplicate groups, 521 extra copies.
- Current main: 3,344 asset files, 379 duplicate groups, 451 extra copies.
- 369 snapshot groups are byte-identical in shape at main (same path sets, same keepers). 57 snapshot groups have already shrunk to their keeper only at main (nothing to do). 9 groups shrank but still hold extras (included below). 3 snapshot keepers reported gone (Pierce genealogy sheets 01/02, Durham_Sarah_Vancestry_2) all resolve: the content lives at main under the documents/ copy and the photo records (3051, 3052, 912) point at existing files. No broken references.
- No group at main has more than one catalog-referenced copy: there are no class B or C shapes. Every removal candidate is referenced by zero photo records.
- Code check (48 frontend source files read at main): the only hardcoded asset paths in code are four keeper/unique photos (all safe, none in this manifest) and the site maps. `assets/delmarva_historical_map_v2.jpg` (assets root) is referenced 4 times in code; its archive_media copy is referenced nowhere, so that one copy IS in this manifest. `historical_clan_map.jpg` is referenced nowhere in code or catalog; with no evidence distinguishing a keeper, BOTH of its copies stay out of this package and are reported as held.

## Removal set
450 files listed in removal_manifest.txt (paths relative to frontend/public/). Every one is an extra copy whose byte-identical keeper stays in place and stays referenced. No photo records, no profiles, no keepers change. Post-removal asset file count: 2,894.

## Run
On the PC, branch chore/media-dedup-removal: git rm each manifest path under frontend/public/, confirm the removed count is 450 and no keeper path was touched, commit, push. Then PR, full CI, merge under the standing delegation, and production spot-checks (media count, keeper profiles, the migration map page).
