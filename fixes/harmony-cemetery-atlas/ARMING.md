# ARMING: harmony-cemetery-atlas (read-only capture)

Armed from `/home/jequan/Desktop/Antigravity Projects/tidewater-archiver/preservation_output/genealogy_preservation.db` (`mode=ro`).
Reference audit: `chore/combined-audit-detach-harmony-treehide` (`3010b2e89a3984e372e0c8c00496278fcaaa146b`).

## 1. Baseline Gate (all passed)

| Metric | Measured | Gate |
| --- | ---: | ---: |
| `persons` | 3846 | 3846 |
| `facts` | 25906 | 25906 |
| `citations` | 35489 | 35489 |
| `relationships` | 3920 | 3920 |
| `sources` | 2720 | 2720 |
| `person_photos` | 3165 | 3165 |
| `unified_photo_catalog` | 2886 | 2886 |
| `fact_quality_flags` | 79 | 79 |
| `upc_transcription_nonempty` | 891 | 891 |
| `cemeteries` | 13 | 13 |
| `tombstone_cemetery_links` | 111 | (recorded) |

Burial facts referencing `place_id = 89`: **13** (tombstone links created by this package: **0**).

## 2. Places Row for `place_id = 89`

```json
{
  "place_id": 89,
  "name": "Harmony United Methodist Cemetery",
  "standardized_name": "Harmony United Methodist Cemetery, Millsboro, Sussex County, Delaware",
  "place_type": "cemetery",
  "parent_place_id": 30,
  "county": "Sussex",
  "state": "DE",
  "country": "USA",
  "latitude": 38.612,
  "longitude": -75.215,
  "historical_notes": "Historic cemetery of Harmony United Methodist Church in Indian River Hundred."
}
```

## 3. All 13 Existing `cemeteries` Rows (Full)

| cemetery_id | name | locality | county | state | latitude | longitude | affiliation | historical_notes | place_id |
| ---: | --- | --- | --- | --- | ---: | ---: | --- | --- | ---: |
| 1 | Fork Branch Cemetery | Dover | Kent | DE | 39.1912 | -75.5681 | Nanticoke & Moor Community | Primary historical burial ground for the Cheswold Moor community dating back to the 18th century. | 75 |
| 2 | Immanuel Union United Methodist Cemetery | Cheswold | Kent | DE | 39.2173 | -75.5864 | Moor Community Church | Central church and burial ground for the Cheswold community, founded in 1880. | 76 |
| 3 | Forest Grove Seventh-day Adventist Cemetery | Dinahs Corner / Dover | Kent | DE | 39.1834 | -75.6125 | Moor Community SDA | Burial site for Moor families who established the Forest Grove SDA Church in the late 19th century. | 77 |
| 4 | Millsboro Seventh-day Adventist Cemetery | Millsboro | Sussex | DE | 38.5898 | -75.2924 | Nanticoke Community SDA | Major burial site for Nanticoke Indian families in Sussex County (Harmon, Street, Clark, Davis). | 78 |
| 5 | Israel United Methodist Cemetery | Millsboro / Indian River Hundred | Sussex | DE | 38.6189 | -75.2285 | Nanticoke Indian Community | Established by Nanticoke families in the Indian River area; historic church and cemetery. | 79 |
| 6 | John Wesley United Methodist Cemetery | Milford / River Road | Sussex | DE | 38.8954 | -75.3852 | African American & Moor | Historic African American and Moor congregation cemetery. | 80 |
| 7 | Bethel AME Cemetery | Smyrna / Centreville | Kent | DE | 39.2998 | -75.6044 | African Methodist Episcopal | Historic AME burial ground serving Kent County families. | 81 |
| 8 | Lawnside Cemetery | Woodstown | Salem | NJ | 39.6515 | -75.3282 | Historic Black Community | Primary burial ground for South Jersey Native/Black tri-racial families in Salem County. | 82 |
| 9 | Gouldtown Memorial Park & Cemetery | Gouldtown / Fairfield | Cumberland | NJ | 39.4218 | -75.1874 | Gouldtown Tri-Racial Settlement | Dating from the early 1700s, legendary settlement founded by Benjamin Gould and Elizabeth Adams. | 83 |
| 10 | Union Memorial Cemetery | Federalsburg | Caroline | MD | 38.6948 | -75.7724 | Eastern Shore Community | Burial site for Delmarva peninsula families straddling Delaware and Maryland borders. | 84 |
| 11 | Christ's Church Cemetery | Dover | Kent | DE | 39.1582 | -75.5244 | Episcopal / Historic | Historic cemetery in Dover containing early community burials. | 85 |
| 12 | Evergreen Cemetery | Camden | Kent | DE | 39.1176 | -75.5413 | Public / Historic | Historic cemetery serving Kent County families. | 86 |
| 13 | Cuff Family Cemetery | Salem County | Salem | NJ | 39.5667 | -75.4667 | Cuff Family Private Cemetery | Private burial plot for the Cuff family of Salem County, NJ. | 87 |

### United Methodist Rows Convention Analysis (`place_id` 76, 79, 80)
- **`cemetery_id = 2` (`place_id = 76`, Immanuel Union United Methodist Cemetery)**: `locality = 'Cheswold'`, `county = 'Kent'`, `state = 'DE'`, `affiliation = 'Moor Community Church'`.
- **`cemetery_id = 5` (`place_id = 79`, Israel United Methodist Cemetery, also `parent_place_id = 30` Indian River Hundred)**: `locality = 'Millsboro / Indian River Hundred'`, `county = 'Sussex'`, `state = 'DE'`, `affiliation = 'Nanticoke Indian Community'`.
- **`cemetery_id = 6` (`place_id = 80`, John Wesley United Methodist Cemetery)**: `locality = 'Milford / River Road'`, `county = 'Sussex'`, `state = 'DE'`, `affiliation = 'African American & Moor'`.
- **Locality convention**: Town plus hundred/road sub-descriptor when applicable (`Millsboro / Indian River Hundred` mirrors sibling `Israel United Methodist Cemetery`, sharing `parent_place_id = 30` `Indian River Hundred` and preserving `Millsboro` from `place_id 89`'s `standardized_name`).
- **Affiliation convention**: Existing UM rows use distinct community-heritage strings (`Moor Community Church`, `Nanticoke Indian Community`, `African American & Moor`) rather than one shared UM phrase, while AME/Episcopal rows use denominational labels (`African Methodist Episcopal`, `Episcopal / Historic`). Because Step 2 and Step 5 explicitly require `'United Methodist'` and place 89's notes cite only the church denomination, `affiliation = 'United Methodist'` is armed verbatim.

## 4. Collision Confirmation
- `SELECT * FROM cemeteries WHERE place_id = 89` -> `0` rows.
- `SELECT * FROM cemeteries WHERE name = 'Harmony United Methodist Cemetery' AND state = 'DE'` (`UNIQUE(name, state)`) -> `0` rows.
- Spec checksum (`arming_digest_sha256`): `24143dfdbd93a5a9f90f5e9a90880fcf167320d210becc9b4bca681a3e9aa68b`.
