-- Ahata Core schema 0.2.0. Enable/verify foreign_keys before running this script.
-- All personal/organisational records are synthetic; lookup facts are authored.
PRAGMA user_version = 2;

CREATE TABLE core_country (
    country_code TEXT PRIMARY KEY CHECK (country_code GLOB '[A-Z][A-Z]'),
    country_name TEXT NOT NULL CHECK (length(trim(country_name)) > 0)
) STRICT;

CREATE TABLE core_currency (
    currency_code TEXT PRIMARY KEY CHECK (currency_code GLOB '[A-Z][A-Z][A-Z]'),
    currency_name TEXT NOT NULL CHECK (length(trim(currency_name)) > 0),
    minor_unit_digits INTEGER NOT NULL CHECK (minor_unit_digits BETWEEN 0 AND 4)
) STRICT;

CREATE TABLE core_country_currency (
    country_code TEXT NOT NULL REFERENCES core_country ON DELETE RESTRICT,
    currency_code TEXT NOT NULL REFERENCES core_currency ON DELETE RESTRICT,
    is_primary INTEGER NOT NULL CHECK (is_primary IN (0, 1)),
    PRIMARY KEY (country_code, currency_code)
) STRICT;
CREATE UNIQUE INDEX uq_core_country_currency_primary
    ON core_country_currency(country_code) WHERE is_primary = 1;
CREATE INDEX ix_core_country_currency_currency ON core_country_currency(currency_code);

CREATE TABLE core_subdivision (
    subdivision_id INTEGER PRIMARY KEY CHECK (subdivision_id > 0),
    country_code TEXT NOT NULL REFERENCES core_country ON DELETE RESTRICT,
    subdivision_code TEXT NOT NULL CHECK (length(trim(subdivision_code)) > 0),
    subdivision_name TEXT NOT NULL CHECK (length(trim(subdivision_name)) > 0),
    UNIQUE (country_code, subdivision_code),
    UNIQUE (subdivision_id, country_code)
) STRICT;

CREATE TABLE core_party (
    party_id INTEGER PRIMARY KEY CHECK (party_id > 0),
    party_kind TEXT NOT NULL CHECK (party_kind IN ('person', 'organisation')),
    display_name TEXT NOT NULL CHECK (length(trim(display_name)) > 0),
    is_synthetic INTEGER NOT NULL CHECK (is_synthetic = 1),
    UNIQUE (party_id, party_kind)
) STRICT;

CREATE TABLE core_person (
    party_id INTEGER PRIMARY KEY CHECK (party_id > 0),
    party_kind TEXT NOT NULL CHECK (party_kind = 'person'),
    given_name TEXT CHECK (given_name IS NULL OR length(trim(given_name)) > 0),
    family_name TEXT CHECK (family_name IS NULL OR length(trim(family_name)) > 0),
    birth_on TEXT CHECK (birth_on IS NULL OR birth_on GLOB
        '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    name_locale TEXT NOT NULL CHECK (length(trim(name_locale)) > 0),
    FOREIGN KEY (party_id, party_kind) REFERENCES core_party(party_id, party_kind)
        ON DELETE RESTRICT
) STRICT;

CREATE TABLE core_organisation (
    party_id INTEGER PRIMARY KEY CHECK (party_id > 0),
    party_kind TEXT NOT NULL CHECK (party_kind = 'organisation'),
    organisation_code TEXT NOT NULL UNIQUE CHECK (length(trim(organisation_code)) > 0),
    registered_country_code TEXT NOT NULL REFERENCES core_country ON DELETE RESTRICT,
    default_currency_code TEXT NOT NULL REFERENCES core_currency ON DELETE RESTRICT,
    parent_organisation_id INTEGER REFERENCES core_organisation(party_id) ON DELETE RESTRICT,
    FOREIGN KEY (party_id, party_kind) REFERENCES core_party(party_id, party_kind)
        ON DELETE RESTRICT,
    CONSTRAINT ck_core_organisation_self CHECK (parent_organisation_id IS NOT party_id)
) STRICT;
CREATE INDEX ix_core_organisation_parent ON core_organisation(parent_organisation_id);
CREATE INDEX ix_core_organisation_country ON core_organisation(registered_country_code);
CREATE INDEX ix_core_organisation_currency ON core_organisation(default_currency_code);

CREATE TABLE core_address (
    address_id INTEGER PRIMARY KEY CHECK (address_id > 0),
    country_code TEXT NOT NULL REFERENCES core_country ON DELETE RESTRICT,
    subdivision_id INTEGER,
    address_line_1 TEXT NOT NULL CHECK (length(trim(address_line_1)) > 0),
    address_line_2 TEXT CHECK (address_line_2 IS NULL OR length(trim(address_line_2)) > 0),
    locality_name TEXT CHECK (locality_name IS NULL OR length(trim(locality_name)) > 0),
    postal_code TEXT CHECK (postal_code IS NULL OR length(trim(postal_code)) > 0),
    latitude REAL,
    longitude REAL,
    FOREIGN KEY (subdivision_id, country_code)
        REFERENCES core_subdivision(subdivision_id, country_code) ON DELETE RESTRICT,
    CONSTRAINT ck_core_address_coordinates CHECK (
        (latitude IS NULL AND longitude IS NULL) OR
        (latitude IS NOT NULL AND longitude IS NOT NULL AND
         latitude BETWEEN -90 AND 90 AND longitude BETWEEN -180 AND 180))
) STRICT;
CREATE INDEX ix_core_address_country ON core_address(country_code);
CREATE INDEX ix_core_address_subdivision ON core_address(subdivision_id, country_code);

CREATE TABLE core_party_address (
    party_id INTEGER NOT NULL REFERENCES core_party ON DELETE CASCADE,
    address_id INTEGER NOT NULL REFERENCES core_address ON DELETE RESTRICT,
    address_purpose TEXT NOT NULL CHECK (address_purpose IN
        ('home', 'work', 'billing', 'shipping', 'registered')),
    is_primary INTEGER NOT NULL CHECK (is_primary IN (0, 1)),
    PRIMARY KEY (party_id, address_id, address_purpose)
) STRICT;
CREATE UNIQUE INDEX uq_core_party_address_primary
    ON core_party_address(party_id, address_purpose) WHERE is_primary = 1;
CREATE INDEX ix_core_party_address_address ON core_party_address(address_id);

CREATE TABLE core_contact_point (
    contact_point_id INTEGER PRIMARY KEY CHECK (contact_point_id > 0),
    party_id INTEGER NOT NULL REFERENCES core_party ON DELETE CASCADE,
    contact_type TEXT NOT NULL CHECK (contact_type IN ('email', 'phone', 'url')),
    contact_value TEXT NOT NULL CHECK (length(trim(contact_value)) > 0),
    contact_label TEXT CHECK (contact_label IS NULL OR length(trim(contact_label)) > 0),
    is_primary INTEGER NOT NULL CHECK (is_primary IN (0, 1)),
    UNIQUE (party_id, contact_type, contact_value)
) STRICT;
CREATE UNIQUE INDEX uq_core_contact_point_primary
    ON core_contact_point(party_id, contact_type) WHERE is_primary = 1;

CREATE TABLE core_location (
    location_id INTEGER PRIMARY KEY CHECK (location_id > 0),
    organisation_id INTEGER NOT NULL REFERENCES core_organisation(party_id) ON DELETE RESTRICT,
    location_code TEXT NOT NULL CHECK (length(trim(location_code)) > 0),
    location_name TEXT NOT NULL CHECK (length(trim(location_name)) > 0),
    address_id INTEGER NOT NULL REFERENCES core_address ON DELETE RESTRICT,
    time_zone_name TEXT NOT NULL CHECK (length(trim(time_zone_name)) > 0),
    is_active INTEGER NOT NULL CHECK (is_active IN (0, 1)),
    UNIQUE (organisation_id, location_code),
    UNIQUE (location_id, organisation_id)
) STRICT;
CREATE INDEX ix_core_location_address ON core_location(address_id);

CREATE TABLE core_department (
    department_id INTEGER PRIMARY KEY CHECK (department_id > 0),
    organisation_id INTEGER NOT NULL REFERENCES core_organisation(party_id) ON DELETE RESTRICT,
    department_code TEXT NOT NULL CHECK (length(trim(department_code)) > 0),
    department_name TEXT NOT NULL CHECK (length(trim(department_name)) > 0),
    parent_department_id INTEGER,
    location_id INTEGER,
    UNIQUE (organisation_id, department_code),
    UNIQUE (department_id, organisation_id),
    FOREIGN KEY (parent_department_id, organisation_id)
        REFERENCES core_department(department_id, organisation_id) ON DELETE RESTRICT,
    FOREIGN KEY (location_id, organisation_id)
        REFERENCES core_location(location_id, organisation_id) ON DELETE RESTRICT,
    CONSTRAINT ck_core_department_self CHECK (parent_department_id IS NOT department_id)
) STRICT;
CREATE INDEX ix_core_department_parent ON core_department(parent_department_id, organisation_id);
CREATE INDEX ix_core_department_location ON core_department(location_id, organisation_id);

CREATE TABLE core_employee (
    employee_id INTEGER PRIMARY KEY CHECK (employee_id > 0),
    person_party_id INTEGER NOT NULL REFERENCES core_person(party_id) ON DELETE RESTRICT,
    employer_organisation_id INTEGER NOT NULL REFERENCES core_organisation(party_id)
        ON DELETE RESTRICT,
    employee_number TEXT NOT NULL CHECK (length(trim(employee_number)) > 0),
    department_id INTEGER NOT NULL,
    manager_employee_id INTEGER,
    job_title TEXT NOT NULL CHECK (length(trim(job_title)) > 0),
    employment_start_on TEXT NOT NULL CHECK (employment_start_on GLOB
        '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    employment_end_on TEXT CHECK (employment_end_on IS NULL OR employment_end_on GLOB
        '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    UNIQUE (employer_organisation_id, employee_number),
    UNIQUE (person_party_id, employer_organisation_id),
    UNIQUE (employee_id, employer_organisation_id),
    FOREIGN KEY (department_id, employer_organisation_id)
        REFERENCES core_department(department_id, organisation_id) ON DELETE RESTRICT,
    FOREIGN KEY (manager_employee_id, employer_organisation_id)
        REFERENCES core_employee(employee_id, employer_organisation_id) ON DELETE RESTRICT,
    CONSTRAINT ck_core_employee_dates CHECK (
        employment_end_on IS NULL OR employment_end_on > employment_start_on),
    CONSTRAINT ck_core_employee_self CHECK (manager_employee_id IS NOT employee_id)
) STRICT;
CREATE INDEX ix_core_employee_person ON core_employee(person_party_id);
CREATE INDEX ix_core_employee_department ON core_employee(department_id, employer_organisation_id);
CREATE INDEX ix_core_employee_manager ON core_employee(manager_employee_id, employer_organisation_id);

CREATE TABLE meta_build (
    build_id INTEGER PRIMARY KEY CHECK (build_id = 1),
    dataset_id TEXT NOT NULL CHECK (length(dataset_id) = 64),
    distribution_name TEXT NOT NULL CHECK (length(trim(distribution_name)) > 0),
    as_of_date TEXT NOT NULL,
    config_json TEXT NOT NULL CHECK (json_valid(config_json)),
    config_sha256 TEXT NOT NULL CHECK (length(config_sha256) = 64),
    generator_identity TEXT NOT NULL,
    fixture_sha256 TEXT NOT NULL,
    schema_sha256 TEXT NOT NULL,
    lock_sha256 TEXT NOT NULL,
    source_runtime_json TEXT NOT NULL CHECK (json_valid(source_runtime_json)),
    build_runtime_json TEXT NOT NULL CHECK (json_valid(build_runtime_json)),
    synthetic_notice TEXT NOT NULL CHECK (length(trim(synthetic_notice)) > 0),
    source_manifest_json TEXT NOT NULL CHECK (json_valid(source_manifest_json))
) STRICT;

CREATE TABLE meta_module (
    module_name TEXT PRIMARY KEY CHECK (length(trim(module_name)) > 0),
    schema_version TEXT NOT NULL
) STRICT;

CREATE TABLE meta_table_digest (
    table_name TEXT PRIMARY KEY,
    row_count INTEGER NOT NULL CHECK (row_count >= 0),
    logical_sha256 TEXT NOT NULL CHECK (length(logical_sha256) = 64)
) STRICT;

CREATE VIEW vw_core_employee_directory AS
SELECT e.employee_id, e.person_party_id, p.display_name, e.employee_number,
       e.employer_organisation_id, o.display_name AS employer_name,
       e.department_id, d.department_name, e.job_title, e.manager_employee_id,
       m.display_name AS manager_name, c.contact_value AS primary_email,
       e.employment_start_on, e.employment_end_on,
       CASE WHEN e.employment_start_on <= b.as_of_date AND
           (e.employment_end_on IS NULL OR e.employment_end_on > b.as_of_date)
           THEN 1 ELSE 0 END AS is_active
FROM core_employee e
JOIN core_party p ON p.party_id = e.person_party_id
JOIN core_party o ON o.party_id = e.employer_organisation_id
JOIN core_department d ON d.department_id = e.department_id
LEFT JOIN core_employee manager ON manager.employee_id = e.manager_employee_id
LEFT JOIN core_party m ON m.party_id = manager.person_party_id
LEFT JOIN core_contact_point c ON c.party_id = p.party_id
    AND c.contact_type = 'email' AND c.is_primary = 1
CROSS JOIN meta_build b;

CREATE VIEW vw_core_organisation_tree AS
WITH RECURSIVE tree(organisation_id, parent_organisation_id, root_organisation_id, depth) AS (
    SELECT party_id, parent_organisation_id, party_id, 0
    FROM core_organisation WHERE parent_organisation_id IS NULL
    UNION ALL
    SELECT o.party_id, o.parent_organisation_id, t.root_organisation_id, t.depth + 1
    FROM core_organisation o JOIN tree t ON o.parent_organisation_id = t.organisation_id
)
SELECT * FROM tree;

CREATE VIEW vw_core_department_tree AS
WITH RECURSIVE tree(department_id, organisation_id, parent_department_id,
                    root_department_id, depth) AS (
    SELECT department_id, organisation_id, parent_department_id, department_id, 0
    FROM core_department WHERE parent_department_id IS NULL
    UNION ALL
    SELECT d.department_id, d.organisation_id, d.parent_department_id,
           t.root_department_id, t.depth + 1
    FROM core_department d JOIN tree t ON d.parent_department_id = t.department_id
)
SELECT * FROM tree;

CREATE VIEW vw_core_primary_address AS
SELECT p.party_id, p.display_name, pa.address_purpose, a.*
FROM core_party_address pa JOIN core_party p ON p.party_id = pa.party_id
JOIN core_address a ON a.address_id = pa.address_id WHERE pa.is_primary = 1;

CREATE TRIGGER trg_core_party_kind_update BEFORE UPDATE OF party_kind ON core_party
WHEN NEW.party_kind IS NOT OLD.party_kind
BEGIN SELECT RAISE(ABORT, 'party kind is immutable'); END;

CREATE TRIGGER trg_core_organisation_cycle_insert
BEFORE INSERT ON core_organisation
WHEN NEW.parent_organisation_id IS NOT NULL
BEGIN
    SELECT RAISE(ABORT, 'core_organisation hierarchy cycle') WHERE EXISTS (
        WITH RECURSIVE ancestors(ancestor_id) AS (
            SELECT NEW.parent_organisation_id
            UNION
            SELECT t.parent_organisation_id FROM core_organisation t
            JOIN ancestors a ON t.party_id = a.ancestor_id
            WHERE t.parent_organisation_id IS NOT NULL
        )
        SELECT 1 FROM ancestors WHERE ancestor_id = NEW.party_id
    );
END;

CREATE TRIGGER trg_core_organisation_cycle_update
BEFORE UPDATE ON core_organisation
WHEN NEW.parent_organisation_id IS NOT NULL
BEGIN
    SELECT RAISE(ABORT, 'core_organisation hierarchy cycle') WHERE EXISTS (
        WITH RECURSIVE ancestors(ancestor_id) AS (
            SELECT NEW.parent_organisation_id
            UNION
            SELECT t.parent_organisation_id FROM core_organisation t
            JOIN ancestors a ON t.party_id = a.ancestor_id
            WHERE t.parent_organisation_id IS NOT NULL
        )
        SELECT 1 FROM ancestors WHERE ancestor_id = NEW.party_id
    );
END;

CREATE TRIGGER trg_core_department_cycle_insert
BEFORE INSERT ON core_department
WHEN NEW.parent_department_id IS NOT NULL
BEGIN
    SELECT RAISE(ABORT, 'core_department hierarchy cycle') WHERE EXISTS (
        WITH RECURSIVE ancestors(ancestor_id) AS (
            SELECT NEW.parent_department_id
            UNION
            SELECT t.parent_department_id FROM core_department t
            JOIN ancestors a ON t.department_id = a.ancestor_id
            WHERE t.parent_department_id IS NOT NULL
        )
        SELECT 1 FROM ancestors WHERE ancestor_id = NEW.department_id
    );
END;

CREATE TRIGGER trg_core_department_cycle_update
BEFORE UPDATE ON core_department
WHEN NEW.parent_department_id IS NOT NULL
BEGIN
    SELECT RAISE(ABORT, 'core_department hierarchy cycle') WHERE EXISTS (
        WITH RECURSIVE ancestors(ancestor_id) AS (
            SELECT NEW.parent_department_id
            UNION
            SELECT t.parent_department_id FROM core_department t
            JOIN ancestors a ON t.department_id = a.ancestor_id
            WHERE t.parent_department_id IS NOT NULL
        )
        SELECT 1 FROM ancestors WHERE ancestor_id = NEW.department_id
    );
END;

CREATE TRIGGER trg_core_employee_cycle_insert
BEFORE INSERT ON core_employee
WHEN NEW.manager_employee_id IS NOT NULL
BEGIN
    SELECT RAISE(ABORT, 'core_employee hierarchy cycle') WHERE EXISTS (
        WITH RECURSIVE ancestors(ancestor_id) AS (
            SELECT NEW.manager_employee_id
            UNION
            SELECT t.manager_employee_id FROM core_employee t
            JOIN ancestors a ON t.employee_id = a.ancestor_id
            WHERE t.manager_employee_id IS NOT NULL
        )
        SELECT 1 FROM ancestors WHERE ancestor_id = NEW.employee_id
    );
END;

CREATE TRIGGER trg_core_employee_cycle_update
BEFORE UPDATE ON core_employee
WHEN NEW.manager_employee_id IS NOT NULL
BEGIN
    SELECT RAISE(ABORT, 'core_employee hierarchy cycle') WHERE EXISTS (
        WITH RECURSIVE ancestors(ancestor_id) AS (
            SELECT NEW.manager_employee_id
            UNION
            SELECT t.manager_employee_id FROM core_employee t
            JOIN ancestors a ON t.employee_id = a.ancestor_id
            WHERE t.manager_employee_id IS NOT NULL
        )
        SELECT 1 FROM ancestors WHERE ancestor_id = NEW.employee_id
    );
END;

CREATE TRIGGER trg_core_country_key_update BEFORE UPDATE ON core_country
WHEN NEW.country_code IS NOT OLD.country_code
BEGIN SELECT RAISE(ABORT, 'primary key is immutable'); END;

CREATE TRIGGER trg_core_currency_key_update BEFORE UPDATE ON core_currency
WHEN NEW.currency_code IS NOT OLD.currency_code
BEGIN SELECT RAISE(ABORT, 'primary key is immutable'); END;

CREATE TRIGGER trg_core_country_currency_key_update BEFORE UPDATE ON core_country_currency
WHEN NEW.country_code IS NOT OLD.country_code OR NEW.currency_code IS NOT OLD.currency_code
BEGIN SELECT RAISE(ABORT, 'primary key is immutable'); END;

CREATE TRIGGER trg_core_subdivision_key_update BEFORE UPDATE ON core_subdivision
WHEN NEW.subdivision_id IS NOT OLD.subdivision_id
BEGIN SELECT RAISE(ABORT, 'primary key is immutable'); END;

CREATE TRIGGER trg_core_party_key_update BEFORE UPDATE ON core_party
WHEN NEW.party_id IS NOT OLD.party_id
BEGIN SELECT RAISE(ABORT, 'primary key is immutable'); END;

CREATE TRIGGER trg_core_person_key_update BEFORE UPDATE ON core_person
WHEN NEW.party_id IS NOT OLD.party_id
BEGIN SELECT RAISE(ABORT, 'primary key is immutable'); END;

CREATE TRIGGER trg_core_organisation_key_update BEFORE UPDATE ON core_organisation
WHEN NEW.party_id IS NOT OLD.party_id
BEGIN SELECT RAISE(ABORT, 'primary key is immutable'); END;

CREATE TRIGGER trg_core_address_key_update BEFORE UPDATE ON core_address
WHEN NEW.address_id IS NOT OLD.address_id
BEGIN SELECT RAISE(ABORT, 'primary key is immutable'); END;

CREATE TRIGGER trg_core_party_address_key_update BEFORE UPDATE ON core_party_address
WHEN NEW.party_id IS NOT OLD.party_id OR NEW.address_id IS NOT OLD.address_id OR NEW.address_purpose IS NOT OLD.address_purpose
BEGIN SELECT RAISE(ABORT, 'primary key is immutable'); END;

CREATE TRIGGER trg_core_contact_point_key_update BEFORE UPDATE ON core_contact_point
WHEN NEW.contact_point_id IS NOT OLD.contact_point_id
BEGIN SELECT RAISE(ABORT, 'primary key is immutable'); END;

CREATE TRIGGER trg_core_location_key_update BEFORE UPDATE ON core_location
WHEN NEW.location_id IS NOT OLD.location_id
BEGIN SELECT RAISE(ABORT, 'primary key is immutable'); END;

CREATE TRIGGER trg_core_department_key_update BEFORE UPDATE ON core_department
WHEN NEW.department_id IS NOT OLD.department_id
BEGIN SELECT RAISE(ABORT, 'primary key is immutable'); END;

CREATE TRIGGER trg_core_employee_key_update BEFORE UPDATE ON core_employee
WHEN NEW.employee_id IS NOT OLD.employee_id
BEGIN SELECT RAISE(ABORT, 'primary key is immutable'); END;
