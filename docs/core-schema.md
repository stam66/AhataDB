# Initial Core relational schema

**Approved and implemented in Phase 1, with format-2 metadata added in Phase 2.** The executable DDL is [`schema/core.sql`](../schema/core.sql). This specification covers thirteen domain tables and the three build metadata tables described in [the architecture](architecture.md). Types follow [the naming conventions](naming.md).

The initial Core is an organisational **snapshot** with employment date ranges. Ownership, department membership, reporting lines, addresses and contacts describe the configured simulated date. Rehire episodes, multiple simultaneous positions within one employer and historical reporting lines are deferred. Do not imply that these snapshot tables preserve history.

## Relationships

```mermaid
erDiagram
  core_country ||--o{ core_subdivision : contains
  core_country ||--o{ core_country_currency : uses
  core_currency ||--o{ core_country_currency : available_in
  core_country ||--o{ core_address : locates
  core_subdivision o|--o{ core_address : optionally_locates
  core_party ||--o| core_person : person_subtype
  core_party ||--o| core_organisation : organisation_subtype
  core_organisation o|--o{ core_organisation : parent_of
  core_party ||--o{ core_party_address : has
  core_address ||--o{ core_party_address : linked_to
  core_party ||--o{ core_contact_point : has
  core_organisation ||--o{ core_location : operates
  core_address ||--o{ core_location : locates
  core_organisation ||--o{ core_department : contains
  core_department o|--o{ core_department : parent_of
  core_location o|--o{ core_department : optionally_hosts
  core_person ||--o{ core_employee : works_as
  core_organisation ||--o{ core_employee : employs
  core_department ||--o{ core_employee : contains
  core_employee o|--o{ core_employee : manages
```

Every party must have exactly one matching subtype in a completed dataset. The two optional subtype edges in the diagram represent that exclusive choice, not permission for zero or two subtypes. Currency and registration references from organisations are omitted from the diagram for readability and specified below.

## Table dictionary

`PK` means primary key, `FK` foreign key and `UQ` unique. All columns are NOT NULL unless marked `?`. All surrogate IDs are positive integers. All required text is nonblank. Flags are constrained integers in `{0,1}`. Defaults are explicit during implementation rather than silently inferred here.

| Table | Proposed columns | Keys and principal rules |
| --- | --- | --- |
| `core_country` | `country_code TEXT`, `country_name TEXT` | PK `country_code`; two uppercase ASCII letters. Small, authored country fixture, not a copied comprehensive code database. |
| `core_currency` | `currency_code TEXT`, `currency_name TEXT`, `minor_unit_digits INTEGER` | PK `currency_code`; three uppercase ASCII letters; supported fractional scale 0–4. No exchange rates in Core. |
| `core_country_currency` | `country_code TEXT`, `currency_code TEXT`, `is_primary INTEGER` | Composite PK `(country_code, currency_code)`; FKs to country and currency; at most one primary per country. Multiple currencies per country and shared currencies are supported. |
| `core_subdivision` | `subdivision_id INTEGER`, `country_code TEXT`, `subdivision_code TEXT`, `subdivision_name TEXT` | PK `subdivision_id`; FK country; UQ `(country_code, subdivision_code)` and `(subdivision_id, country_code)` for composite references. Codes are fixture-defined and documented; no universal format assumed. |
| `core_party` | `party_id INTEGER`, `party_kind TEXT`, `display_name TEXT`, `is_synthetic INTEGER` | PK `party_id`; kind in `person`, `organisation`; UQ `(party_id, party_kind)`. Generated distribution records require `is_synthetic = 1`. Reference countries/currencies are factual lookup data, not parties. |
| `core_person` | `party_id INTEGER`, `party_kind TEXT`, `given_name TEXT?`, `family_name TEXT?`, `birth_on TEXT?`, `name_locale TEXT` | PK `party_id`; constant kind `person`; composite FK `(party_id, party_kind)` to party. Optional components permit mononyms; mandatory display name is held in party. `name_locale` is a supported Faker locale identifier, not nationality. |
| `core_organisation` | `party_id INTEGER`, `party_kind TEXT`, `organisation_code TEXT`, `registered_country_code TEXT`, `default_currency_code TEXT`, `parent_organisation_id INTEGER?` | PK `party_id`; constant kind `organisation`; composite FK to party; globally UQ organisation code; FKs to country, currency and parent organisation. Parent is an ownership/group tree, not an arbitrary network. No self-parenting or cycles. |
| `core_address` | `address_id INTEGER`, `country_code TEXT`, `subdivision_id INTEGER?`, `address_line_1 TEXT`, `address_line_2 TEXT?`, `locality_name TEXT?`, `postal_code TEXT?`, `latitude REAL?`, `longitude REAL?` | PK address; FK country; composite FK `(subdivision_id, country_code)` to subdivision. Postal codes remain text. Both coordinates are present or both absent; latitude −90…90 and longitude −180…180. No global uniqueness on address text. |
| `core_party_address` | `party_id INTEGER`, `address_id INTEGER`, `address_purpose TEXT`, `is_primary INTEGER` | Composite PK `(party_id, address_id, address_purpose)`; FKs to party/address. Purpose in `home`, `work`, `billing`, `shipping`, `registered`. At most one primary per `(party_id, address_purpose)`; several parties can share an address. |
| `core_contact_point` | `contact_point_id INTEGER`, `party_id INTEGER`, `contact_type TEXT`, `contact_value TEXT`, `contact_label TEXT?`, `is_primary INTEGER` | PK contact; FK party; kind in `email`, `phone`, `url`; UQ `(party_id, contact_type, contact_value)`; at most one primary per `(party_id, contact_type)`. Contacts are not globally unique identity keys. |
| `core_location` | `location_id INTEGER`, `organisation_id INTEGER`, `location_code TEXT`, `location_name TEXT`, `address_id INTEGER`, `time_zone_name TEXT`, `is_active INTEGER` | PK location; FKs to organisation and address; UQ `(organisation_id, location_code)` and `(location_id, organisation_id)`. Represents an operated site; Retail warehouse and Health facility roles belong in their modules. |
| `core_department` | `department_id INTEGER`, `organisation_id INTEGER`, `department_code TEXT`, `department_name TEXT`, `parent_department_id INTEGER?`, `location_id INTEGER?` | PK department; FK organisation; UQ `(organisation_id, department_code)` and `(department_id, organisation_id)`. Composite FKs keep parent department and optional location within the same organisation. No self-parenting or cycles. |
| `core_employee` | `employee_id INTEGER`, `person_party_id INTEGER`, `employer_organisation_id INTEGER`, `employee_number TEXT`, `department_id INTEGER`, `manager_employee_id INTEGER?`, `job_title TEXT`, `employment_start_on TEXT`, `employment_end_on TEXT?` | PK employee; FKs to person and employer; UQ `(employer_organisation_id, employee_number)`, `(person_party_id, employer_organisation_id)` and `(employee_id, employer_organisation_id)`. Composite FKs keep department and manager within employer. End must be after start; no self-management or reporting cycles. |

`parent_organisation_id` and `organisation_id` deliberately reference `core_organisation.party_id`. `person_party_id` references `core_person.party_id`, not just the generic party table. One person may have employment records at different employers; the initial model has one employment summary per person/employer pair. Managers may belong to another department within the same employer. Several independent organisation trees are allowed, including suppliers; a configured Ahata Group root anchors the fictional group.

## Enforcement design

| Rule | Enforcement planned |
| --- | --- |
| Required fields, ranges, flags, kind values and direct self-reference prohibition | NOT NULL and CHECK constraints |
| Referenced identity, country, currency, address and same-organisation department/location/manager | Foreign keys, including composite keys |
| Stable business codes and one person/employer summary | UNIQUE constraints |
| At most one primary address/contact/currency | SQLite partial unique indexes; equivalent backend enforcement later |
| Wrong party subtype or two different subtypes | Fixed subtype-kind CHECK plus composite FK to `(party_id, party_kind)`; party kind immutable |
| Every party has a matching subtype | Builder checks inside the final write transaction plus standalone validator/test; no ordinary FK enforces the parent-to-child existence requirement |
| Organisation, department and employee hierarchy cycles | BEFORE INSERT/UPDATE triggers with recursive ancestry checks; validate the complete graph separately |
| Real dates, supported locales/time zones, address coherence and birth/employment chronology | Generator validation and post-build consistency checks |
| At least one primary currency for each configured country | Fixture and post-build validation; partial uniqueness enforces only the upper bound |
| Active employee has an active manager at simulated date | Generator and post-build validation; cross-row temporal rule is not an ordinary CHECK |

For every application connection, enable and read back `PRAGMA foreign_keys = ON` before a transaction. All foreign-key parent column sets above must be primary or declared UNIQUE keys. Insert hierarchy parents before children; insert employees without managers, then apply reporting links inside the same transaction. Validate before committing. [SQLite documents both its FK behaviour and connection-level enablement](https://www.sqlite.org/foreignkeys.html).

Subtype insertion creates party and matching subtype in one transaction. The subtype design prevents incompatible kinds but permits an incomplete party through arbitrary SQL until validation; this is an explicit tradeoff. If review requires the database alone to prohibit every incomplete parent at commit, reconsider this model before DDL rather than claiming that SQLite offers a general deferred assertion.

Restrict master-data deletion by default. A party cannot be removed while its subtype, employment or role records exist. Only `core_party_address` and `core_contact_point` may cascade when their party is deliberately deleted; referenced addresses remain restricted until unlinked. Subtype removal must be followed by matching party removal in a validated transaction. Treat the published datasets as examples for exploration, with the validator available for subsequent modifications.

## Indexes and views

Create declared uniqueness indexes plus indexes on child foreign-key columns unless an existing composite index has those columns as its leading prefix. Include reverse address links `(address_id)`, contacts `(party_id, contact_type)`, organisation parent, employee person, department/employer, manager/employer, department parent/organisation, location address, currency-to-country reverse lookup and subdivision/country address lookup. Validate query plans on representative queries; avoid indexing every descriptive column.

Proposed views:

- `vw_core_employee_directory`: employee, display name, employer, department, manager name and employment dates; one row per employee. Any primary-contact join must be unique and optional.
- `vw_core_organisation_tree`: recursive ancestry, root identity and depth for every organisation; assumes validated acyclic data.
- `vw_core_department_tree`: organisation-scoped recursive department hierarchy.
- `vw_core_primary_address`: each primary link with party display name and structured address fields; one row per party/purpose.

Do not derive “current” state from SQLite `date('now')`. A view needing active status uses the simulated date in `meta_build`, so results remain stable. Clinical information does not belong in Core views.

## Proposed triggers and validation examples

Implement insert/update cycle guards for each hierarchy, a party-kind immutability guard and immutable primary-key guards where practical. Recursive checks must terminate when encountering malformed ancestry and reject cycles; do not rely solely on the recursion limit. Avoid automatic timestamp triggers and side effects that change generated rows nondeterministically.

Tests must reject a department parent in another organisation, an employee whose manager works for another employer, a wrong-kind subtype and an address referencing a subdivision in another country. Tests must also detect a missing subtype through the validator, reject a three-node cycle introduced by an UPDATE, and accept shared postal addresses, non-Latin display names and optional family names. Full [testing strategy](testing.md) follows separately.
