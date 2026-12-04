# photo-detach-1

**Package**: Execute Jequan's 2026-12-04 ruling to detach **44** misattributed `person_photos` links (40 from By-Eye Batch 1 Ruling Packet 1 + 4 previously ruled links) and clear **2** stale `unified_photo_catalog.primary_person_id` pointers (`2560 -> 9292`, `1166 -> 5887`).

- **Photo records retained**: Every row in `unified_photo_catalog` and `photo_catalog` remains in the catalog (`unified_photo_catalog = 2886`). No photo is re-homed to any lead profile.
- **Detached links**:
  - **Packet 1 (40 links)** across Classes 1–4 (`RULING_PACKET_1.md`):
    `106/2418`, `631/4646`, `919/3247`, `919/4885`, `1356/787`, `1413/3722`, `2084/7062`, `2261/2350`, `2560/9292`, `721/4682`, `797/2638`, `839/10690`, `1754/11219`, `2084/11223`, `1834/6686`, `629/4960`, `629/8632`, `643/10619`, `643/6096`, `643/8519`, `721/4680`, `880/5525`, `880/5405`, `904/5534`, `1099/6580`, `1099/5699`, `1166/8913`, `1166/8914`, `1166/5887`, `1211/5921`, `1211/5839`, `1211/9726`, `1221/5921`, `1221/5839`, `1221/9726`, `1263/6117`, `1292/4861`, `1324/9967`, `1324/6130`, `1329/6156`.
  - **Previously ruled links (4 links)**:
    `688/8609`, `690/8609` (ruled 2026-12-02); `366/132`, `367/132` (ruled 2026-12-03).
  - Of these 44 links, **17** carry `is_primary = 1` (the 15 listed from Packet 1 plus `688/8609` and `366/132`).
- **Pointer clears (`unified_photo_catalog`)**:
  - `photo_id = 2560`: `primary_person_id = 9292` → `NULL`
  - `photo_id = 1166`: `primary_person_id = 5887` → `NULL`

## Baseline & Post Gates
- **Baseline**: `persons = 3846`, `facts = 25906`, `citations = 35489`, `relationships = 3920`, `sources = 2720`, `person_photos = 3209`, `unified_photo_catalog = 2886`, `upc_transcription_nonempty = 891`.
- **Expected post**: `person_photos = 3165` (`-44`), all other table counts unchanged (`unified_photo_catalog = 2886`).
- **Zero-photo profiles after detach (7 of 39 affected profiles)**:
  `[132, 2350, 2638, 3722, 8609, 8913, 8914]`.

## Fingerprint & Exporter Ordering Specification
- **Shared-cursor rule**: Outer queries are materialized via `.fetchall()` before issuing any inner query.
- **Profile biographical fingerprint** (`profile_fingerprint(cur, pid)`): SHA-256 over:
  - `P|{person_id}|{name}|{first_name}|{middle_name}|{maiden_name}|{married_last_name}\n`
  - For each fact (`ORDER BY fact_id`): `F|{fact_id}|{fact_type}|{date_string}|{place_string}|{value_string}\n`
  - For each citation on that fact (`ORDER BY citation_id`): `C|{citation_id}|{source_id}|{evidence_text}\n`
- **`photos[0]` post-detach header**: `studio_portrait`/`individual_portrait` (tier 1) > `asset_type == 'photograph'` (tier 2) > `contains_face == 1` (tier 3) > other (tier 4), then `is_primary DESC`, then `photo_id ASC`. Across all 39 affected profiles this agrees 100% with `export_static_build_for_vercel.py` Step 5 photo ordering.
