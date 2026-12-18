# Primary references checked

Checked 17 December 2026. These references support design choices; they are not imported datasets or acquired media. API details and dependency versions must be checked again when implementation begins.

| Source | Design relevance |
| --- | --- |
| [SQLite STRICT tables](https://www.sqlite.org/stricttables.html) | STRICT support begins at SQLite 3.37.0; supported type names and compatibility limits |
| [SQLite foreign-key support](https://www.sqlite.org/foreignkeys.html) | Enablement per connection, parent-key requirements and limitations |
| [SQLite PRAGMA reference](https://www.sqlite.org/pragma.html) | Foreign-key read-back, integrity and foreign-key checks; enable enforcement before transactions |
| [Faker documentation: seeding](https://faker.readthedocs.io/en/master/#seeding-the-generator) | Independent instance seeds; generated results can change even across patch versions |
| [Openverse API](https://api.openverse.org/v1/) | CC0 filtering, image/audio metadata, optional authentication and rate-limited access |
| [Openverse verification guidance](https://docs.openverse.org/api/reference/made_with_ov.html) | Licence metadata must be verified before using a particular work |
| [Openverse terms of service](https://docs.openverse.org/terms_of_service) | Respect hosting/source terms; Openverse does not verify ownership/licensing |
| [Creative Commons CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | Meaning of CC0 and retained privacy, publicity and other rights |
| [Open Source Initiative MIT licence](https://opensource.org/license/mit) | Standard MIT licence text and SPDX identifier |
| [IANA example domains](https://www.iana.org/help/example-domains) | Reserved domains suitable for documentation and generated contacts |

Phase 3 format references: [Microsoft AVI RIFF](https://learn.microsoft.com/en-us/windows/win32/directshow/avi-riff-file-reference), [W3C SVG shapes](https://www.w3.org/TR/SVG11/shapes.html) and [Pillow image APIs](https://pillow.readthedocs.io/en/stable/reference/Image.html). These were consulted for format implementation, without acquiring any media.

Phase 4 clinical references and the precise authored-scenario interpretation are documented in [Health reference review](health-schema.md#clinical-reference-review). These factual sources bound original fixtures; no clinical records, restricted terminology catalogues or complete medicine labels are redistributed.

Phase 6 sources: [PostgreSQL 17 triggers](https://www.postgresql.org/docs/17/sql-createtrigger.html), [MySQL 8.4 CHECK constraints](https://dev.mysql.com/doc/refman/8.4/en/create-table-check-constraints.html), [MySQL invisible columns](https://dev.mysql.com/doc/refman/8.4/en/invisible-columns.html), [MariaDB generated columns](https://mariadb.com/docs/server/reference/sql-statements/data-definition/create/generated-columns), [MariaDB collations](https://mariadb.com/docs/server/reference/data-types/string-data-types/character-sets/supported-character-sets-and-collations), [MySQL regex CHECK bug 112179](https://bugs.mysql.com/bug.php?id=112179), [Psycopg releases](https://pypi.org/project/psycopg/) and [PyMySQL releases](https://pypi.org/project/PyMySQL/). These technical references informed native dialect choices; no example-database contents or media were imported.

## v1.0 dependency review

- [Pillow 13.0.0 upstream release](https://github.com/python-pillow/Pillow/releases/tag/13.0.0) and [PyPI version metadata](https://pypi.org/project/pillow/13.0.0/): reviewed while updating the optional Media dependency after the release audit.
- [Pillow upstream EPS parser advisory](https://github.com/python-pillow/Pillow/security/advisories/GHSA-pg7v-jwj7-p798): an example of the advisories affecting the former 12.2.0 pin; the full executed dependency audit is recorded in the release verification.
