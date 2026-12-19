# AhataDB 1.0.0 release preparation

The owner authorised the **[v1.0.0 GitHub release and downloadable assets](https://github.com/stam66/AhataDB/releases/tag/v1.0.0)** after local release preparation. This includes the release tag, uploads and necessary CI/documentation pushes. Repository visibility is unchanged. Package-index publication and external asset acquisition remain on hold. The standard MIT licence names Stamatis Kapetanakis. Preparation reports record their pre-publication state; GitHub release metadata records publication.

## Packages

| Artifact | Contents |
| --- | --- |
| `AhataDB-1.0.0-sqlite.zip` | All six small SQLite files under `databases/`, build-set manifest, source identity, licence, provenance, docs, examples and verification |
| `AhataDB-1.0.0-source-data.zip` | Immutable canonical source under `source/`, including original synthetic BLOBs, licence and provenance; same dataset as the SQLite/native projections |
| `AhataDB-1.0.0-native.zip` | Same canonical source, all dialect schemas, installable wheel, dependency locks, empty environment-variable template, optional disposable Compose lab and verification |
| `ahatadb-1.0.0-py3-none-any.whl` | Python package, CLI, profiles, authored lookups, SQL/lock resources, MIT licence and dependency notices |
| `ahatadb-1.0.0.tar.gz` | Complete source distribution, including generators, schemas, scripts, tests, documentation and notices |
| `release-manifest.json` | Exact source manifest/ID, SQLite identities, artifact lengths/hashes and verification record |
| `SHA256SUMS` | SHA-256 inventory of the completed release directory; every ZIP also contains its own full checksum inventory |

Dependencies and native database executables are installed separately. Credentials, user service data, temporary environments, external assets and development work files are excluded. SQLite file bytes are fixed by this package's checksums; cross-runtime byte-identical rebuilding is not promised.

## Use the SQLite databases

Extract the SQLite ZIP and open `databases/Ahata.sqlite` with SQLite 3.37+ supporting JSON and foreign keys. The other files are `AhataCore.sqlite`, `AhataRetail.sqlite`, `AhataMedia.sqlite`, `AhataHealth.sqlite` and `AhataLite.sqlite`. All are self-contained. Core contains every shared Core row. Lite retains all integrated relational data with zero BLOB rows, including no thumbnails.

```sh
sqlite3 databases/Ahata.sqlite
```

```sql
PRAGMA foreign_keys = ON;
SELECT * FROM vw_core_employee_directory LIMIT 5;
SELECT * FROM vw_retail_order_summary LIMIT 5;
SELECT * FROM vw_health_encounter_summary LIMIT 5;
SELECT * FROM vw_media_asset_catalogue LIMIT 5;
```

Read-only examples are in `docs/*examples.sql`. Enable foreign keys on each application connection before beginning a transaction. Validators open SQLite files read-only and check more domain invariants than ordinary foreign keys enforce.

## Install and reproduce

Use Python 3.12/3.13 in a virtual environment. From the extracted native ZIP:

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install --require-hashes -r requirements/media.txt
python -m pip install --require-hashes -r requirements/servers.txt
python -m pip install --no-deps packages/ahatadb-1.0.0-py3-none-any.whl
ahatadb build-set --from-snapshot source --output sqlite-rebuilt
ahatadb validate-set sqlite-rebuilt
```

Installation needs an index or a separately prepared wheelhouse; generation and validation use the bundled source with no network or asset downloads. Native connections are explicit process environment variables described in `phase6.md`. After configuring the relevant variable:

```sh
ahatadb build-server-set --engine postgresql --from-snapshot source --prefix ahata_v1
ahatadb build-server-set --engine mysql --from-snapshot source --prefix ahata_v1
ahatadb build-server-set --engine mariadb --from-snapshot source --prefix ahata_v1
ahatadb validate-server --engine postgresql --namespace ahata_v1_all
```

These create six fresh schemas/databases per engine; existing names are refused. Accounts need the documented creation/DDL privileges. No server backup/restore or in-place migration is provided. Consult `compatibility.md` and `phase6.md` for format versions, transaction differences, text/index bounds, single-writer scope and tested server patch versions.

## Maintainer build recipe

From an installed development checkout, after freezing runtime code and dependency locks:

```sh
python scripts/render_server_schemas.py --check
ruff check .
ruff format --check .
pytest -q
python -m build --no-isolation
ahatadb snapshot --module all --profile small --output exports/v1.0.0-source
ahatadb build-set --from-snapshot exports/v1.0.0-source --output databases/v1.0.0
ahatadb validate-set databases/v1.0.0
```

Run both supported Python suites, the installed-wheel checks and the minimum SQLite CLI replay. Explicitly opt in to local native conformance with `AHATADB_TEST_SERVERS=1`. Run `scripts/check_server_conformance.py` for each engine against this exact source and SQLite set, saving three reports. Review the resulting data and dependency audit, record actual results in a verification JSON with this dataset ID and `valid: true`, then assemble into a new release directory:

```sh
python scripts/prepare_release.py \
  --snapshot exports/v1.0.0-source --sqlite-set databases/v1.0.0 \
  --wheel dist/ahatadb-1.0.0-py3-none-any.whl --sdist dist/ahatadb-1.0.0.tar.gz \
  --native-report exports/v1.0.0-postgresql-conformance.json \
  --native-report exports/v1.0.0-mysql-conformance.json \
  --native-report exports/v1.0.0-mariadb-conformance.json \
  --verification exports/v1.0.0-verification.json --output releases/1.0.0
```

The packager verifies source/current-code identity, all six SQLite files, the three native report identities, wheel resources/version and source-package freshness. It stages files, verifies ZIP inventories/CRCs/hashes and exposes a completed new directory. It rejects existing destinations and stale/mixed data. Use one packaging writer per destination. Checksums detect accidental changes and are not a signing or authenticity service.

## Review and verification

The release review covers Core hierarchy/subtype/Unicode rules, Retail financial/stock reconciliation, original Media decoding and provenance, Health scenario/timeline/medication/lab/report consistency, integration safety and cross-distribution equality. Malformed public source/configuration manifests now fail with a useful CLI error. Raster probes restrict decoding to the declared PNG/JPEG format. The optional Pillow pin was updated from 12.2.0 to 13.0.0 following dependency advisories; media/development locks and dependency notices were updated deliberately. Required Faker and optional native-driver pins remain unchanged.

The exact executed results, dependency-audit outcome, source identity, counts, tested runtimes and limitations are bundled in `reports/verification.json` (and the release directory's `verification.json`). Historical Phase 1–6 reports describe their earlier development artifacts and dependencies; they are not the verification record for v1.0. No remote CI outcome is claimed.

## Data and remaining scope

All personal and clinical records are synthetic. No real-person photographs, imported clinical records, restricted terminology or proprietary example databases are included. Original assets use MIT with recipe/hash provenance. Health is an educational software fixture with bounded adult scenarios; software consistency checks do not establish clinical validation.

Medium-profile performance qualification, streaming, more engine versions, report-specific PDFs, external discovery/acquisition and publication remain future work. The compatibility/support policy is best effort and does not promise arbitrary concurrent business workflows, migration support or clinical suitability.
