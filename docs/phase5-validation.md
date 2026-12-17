# Phase 5 verification — six distributions and integration

Completed locally on 17 December 2026 in `~/Developer/AhataDB`. Phase 2–4 work is preserved. The standard MIT licence retains Stamatis Kapetanakis as the confirmed copyright holder. No asset acquisition, commit, push or publication was performed.

## Delivered

All six SQLite distributions are generated from one canonical source: `Ahata.sqlite`, `AhataCore.sqlite`, `AhataRetail.sqlite`, `AhataHealth.sqlite`, `AhataMedia.sqlite` and `AhataLite.sqlite`. The complete immutable staged set is `databases/phase5-small`; matching root copies and completion manifest are also available under `databases/`. Both locations passed set validation.

The integrated and Lite files each contain **69 tables** (66 domain + 3 metadata), **19 views**, **81 named indexes** and **89 triggers**, excluding SQLite-created indexes. Three optional integration tables link 500 products to 572 illustration associations, 500 patients to non-identifying placeholders and 1,000 reports to general educational document attachments. These reuse the existing original synthetic Media. Report-specific PDF rendering is not implemented; the actual clinical reports remain in Health text and structured records.

All 13 Core, 23 Retail, nine Media and 18 Health domain tables exactly match their Phase 4 small counterparts, including all Media payload bytes. IDs and clinical records were preserved. Full and Lite have identical domain rows except `media_blob`. Full and Media contain 28 BLOB rows totalling 247,733 bytes; Lite contains **zero payload rows and bytes**, including no thumbnails. Lite is 278,528 bytes smaller; original fixtures are deliberately compact.

## Executed checks

| Check | Result |
| --- | --- |
| Python 3.13.7 / SQLite 3.50.4 | **352 tests passed**, 29.15 seconds on the final code |
| Python 3.12.4 / SQLite 3.45.3 | **352 tests passed**, 31.60 seconds; after final validation hardening, 53 integration/build/CLI tests also passed in 11.49 seconds |
| Regression coverage | All 306 earlier tests retained; 46 integration/set tests added |
| Six-file equality | Shared source ID, expected table inventory, exact common rows/keys, complete source payloads in Full/Media and zero payloads in Lite verified |
| Referential integrity | Every file passed `integrity_check`, `foreign_key_check`, schema inventory, module metadata and domain consistency checks through fresh connections |
| Bridges | Correct endpoints, original/non-identifying synthetic assets, explicit roles/captions, primary uniqueness, association dates, source coverage and metadata verified |
| Negative SQL/semantic cases | Invalid endpoints, unsafe/wrong-kind assets, duplicate primaries, misleading captions, unsupported roles, dates, valid-but-forbidden Lite BLOBs and missing Full payloads rejected |
| Set failure/mixing cases | Missing/tampered files, duplicate/traversal filenames, wrong source identity, a valid foreign-source file with an updated hash, altered provenance/licence and late staging failure detected; incomplete staging removed |
| Zero/limited assets | Integrated relational builds remain valid with no assets or only an illustration, with appropriate empty optional bridges |
| Installed wheel outside checkout | Core/Health work without Pillow; with pinned Media dependencies all six projections, build-set/validate-set, metadata-only Media and export pass offline with socket guards |
| SQLite 3.37.0 CLI + JSON1 | Actual small Full and Lite schema/data replays passed, including FK enablement, integrity/FK checks and all module/bridge view counts |
| SQLite 3.45.1 CLI | Actual small Full schema/data replay passed |
| Cross-runtime set validation | Python 3.12 validated all six actual files produced by Python 3.13, including physical hashes and exact projected rows/payloads |
| Provenance and resources | Tracked manifest, canonical-set manifest and original-asset export agree with the source; installed wheel includes both nested integration SQL files |
| Packaging / Ruff / formatting / dependency consistency / Git whitespace | Passed locally; no dependency locks changed for Phase 5 |

Test and wheel/reproducibility processes block network calls. Tiny and small profiles were exercised. Medium remains configured but unbenchmarked. Generation/source validation remain in memory; no performance guarantee or public v1.0 release is claimed. Updated GitHub Actions configuration has not been executed remotely for these local changes.

## Source and identities

- Package **0.5.0.dev0**; Core schema **0.2.0**; Retail/Media/Health and both integration schemas **0.1.0**; integration policy **1**.
- SQLite format **2**; the combined source uses format **3**. Earlier supported module snapshots and four standalone distributions remain readable.
- Canonical source: `exports/integrated-small-final`.
- Source dataset ID: `a6fcf8eb51b9cc83687b71e03b3274267acd427c81f2de18624cf95cf55a9e74`.
- Seed `20260101`; simulated date `2026-01-01`; pinned source runtime Python 3.13.7, SQLite 3.50.4, Faker 40.69.0, with the existing Pillow 12.2.0 encoder environment.
- Each bridge module records its schema hash, policy and generator-code hash. Earlier source identities and rows are retained when extending an existing snapshot.

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| `Ahata.sqlite` | 11,759,616 | `2490f09f216f1dc0619b432935b1c256f54549c046b6bc4f9bfee103a2c0b3e6` |
| `AhataCore.sqlite` | 1,064,960 | `e203e2c13f4b7843e783479898c07ecc1ddab831e44f44bba0d38db0142eeda8` |
| `AhataRetail.sqlite` | 8,085,504 | `6ac216c031d37cfce3aa3f6a8b077ce785907bc3997eabfdc48d2ee93a7ff7eb` |
| `AhataHealth.sqlite` | 3,997,696 | `df11eacabf5ec5b952fbd0bc4e285b6afbd0b9a3886a814df93ffe44ce65204a` |
| `AhataMedia.sqlite` | 1,478,656 | `2314720bd4eed740a926c330a328351b6f58aa92a51465038b1ff8404e91ab2c` |
| `AhataLite.sqlite` | 11,481,088 | `491ad19303a40bc78146c0bde63a039f13b29813a8d8c0a7df6aae4d5f4645d0` |

Physical SQLite hashes are distinct from logical source identity and may differ after rebuilding on another runtime. `databases/phase5-small/build-set.json` binds this exact set; `exports/phase5-build-report.json` records counts/checks. The preceding four root files are backed up as `work/*-before-phase5.sqlite`. Existing immutable snapshot/export directories remain intact.

The tracked `assets/provenance.json` now refers to this shared source and still describes the same 20 original assets and 28 representations. Its matching asset export is `exports/phase5-original-media`. The completed set includes the full MIT licence and source-derived provenance; it contains no external cache paths or credential requirements.

## Remaining scope

Additional engines, streaming and larger-scale performance work, report-specific PDF assets, broader clinical scenarios, independent clinical review and an authorised public release remain future work. Existing Health scenario limits still apply; software consistency checks are not clinical validation. External acquisition and publication remain on hold.
