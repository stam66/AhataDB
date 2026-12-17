# Database naming and representation

These conventions are proposed for all engines. Exact engine types and enforcement differ in backend DDL.

| Object | Convention | Example |
| --- | --- | --- |
| Distribution filename | Exact specification casing | `AhataCore.sqlite` |
| Domain table | Singular snake_case with module prefix | `core_person`, `retail_order_item` |
| Integration table | `integration_` plus linked entities | `integration_product_asset` |
| Build metadata table | `meta_` prefix | `meta_build` |
| Column | snake_case; explicit meaning | `employment_start_on` |
| Surrogate key | Entity name + `_id` | `employee_id` |
| Shared subtype key | Same identity as parent | `core_person.party_id` |
| Natural code | Domain name + `_code` | `country_code`, `currency_code` |
| Foreign key column | Parent key or explicit role | `manager_employee_id`, `employer_organisation_id` |
| Constraint | `pk_`, `fk_`, `uq_`, `ck_` + table + short purpose | `ck_core_employee_dates` |
| Non-unique index | `ix_` + table + columns/role | `ix_core_employee_department` |
| View | `vw_` + module + purpose | `vw_core_employee_directory` |
| Trigger | `trg_` + module + purpose + operation | `trg_core_department_cycle_update` |

Avoid quoted mixed-case identifiers, reserved words and vague names such as `type`, `value` or `date` without context. Keep generated constraint/index names at most 63 ASCII bytes to accommodate future PostgreSQL limits; collisions require explicit stable abbreviations. Natural codes are not surrogate IDs.

- **Identifiers:** positive signed 64-bit integers, explicitly allocated by generators. SQLite uses `INTEGER PRIMARY KEY`, without `AUTOINCREMENT`. Composite junction keys are allowed. Human-readable employee and organisation codes remain separate.
- **Shared identity:** person and organisation subtype primary keys are `party_id`; this intentional exception avoids two identities for one entity. Foreign keys may use role-specific names but reference the explicit subtype table when only one kind is legal.
- **Text:** UTF-8 and Unicode-aware application handling. Do not use ASCII-only checks for human names. Preserve presentation text; derive explicit NFC/casefold search keys when needed. SQLite `NOCASE` is not the proposed international equality policy. Identifiers with defined ASCII formats, such as codes, may have narrow checks.
- **Names:** `display_name` is mandatory; `given_name` and `family_name` are optional. Do not make names, birth dates, postal addresses or email addresses global identity keys.
- **Booleans:** SQLite `INTEGER NOT NULL` with `CHECK (... IN (0, 1))`, conventionally `is_...` or `has_...`. Other engines may use native booleans.
- **Dates:** calendar-valid `YYYY-MM-DD` text in SQLite; `_on` suffix. Application parsers validate real dates; string format checks alone are insufficient. Use documented half-open intervals `[start_on, end_on)` with NULL meaning no known end.
- **Instants:** UTC `YYYY-MM-DDTHH:MM:SSZ` text in SQLite; `_at` suffix. Use an explicit IANA time-zone name for local scheduling where applicable. Reproducible simulated instants come from configuration, not the host clock.
- **Money:** signed 64-bit integer minor units, named `amount_minor` or a more specific `total_minor`, plus a currency foreign key. Currency-specific minor-unit counts define scale; never assume two decimals. Use Python `Decimal` for calculation and explicit rounding rules. Avoid binary floats for money.
- **Measurements:** later Health schemas specify numeric precision, units and reference ranges per measurement. Use scaled integer quantities or canonical decimal strings where exactness is required; `REAL` is suitable for deliberately approximate quantities such as coordinates. Never encode a unit only in prose.
- **NULL:** unknown or inapplicable, with meaning documented per column. Do not substitute empty strings, magic dates, zero IDs or the text `NULL`. Required strings must remain nonblank.
- **Deletion:** restrict referenced master-data deletion by default. Cascade only genuinely dependent junction/payload rows where documented. Keys are immutable; no blanket update cascades or silent orphan removal.

Use SQLite STRICT tables, whose permitted types are limited to SQLite's supported strict type names; logical DATE, BOOLEAN and DECIMAL need the representations above. [SQLite STRICT-table documentation](https://www.sqlite.org/stricttables.html) defines the underlying type behaviour. Foreign keys must be explicitly enabled and verified for every connection before transactions, as described by [SQLite's foreign-key documentation](https://www.sqlite.org/foreignkeys.html).
