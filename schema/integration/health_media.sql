-- Ahata integration_health_media 0.1.0. Optional bridge schema; apply both endpoint modules first.

CREATE TABLE integration_patient_asset (
    patient_id INTEGER NOT NULL CHECK (patient_id > 0),
    asset_id INTEGER NOT NULL CHECK (asset_id > 0),
    link_role TEXT NOT NULL CHECK (link_role = 'non_identifying_placeholder'),
    is_primary INTEGER NOT NULL CHECK (is_primary IN (0, 1)),
    caption_text TEXT NOT NULL CHECK (length(trim(caption_text)) BETWEEN 1 AND 1024),
    linked_on TEXT NOT NULL CHECK (linked_on GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    PRIMARY KEY (patient_id, asset_id),
    FOREIGN KEY (patient_id) REFERENCES health_patient(patient_id) ON DELETE RESTRICT,
    FOREIGN KEY (asset_id) REFERENCES media_asset(asset_id) ON DELETE RESTRICT
) STRICT;

CREATE INDEX ix_integration_patient_asset_asset ON integration_patient_asset(asset_id);

CREATE UNIQUE INDEX uq_integration_patient_asset_primary ON integration_patient_asset(patient_id) WHERE is_primary = 1;

CREATE TRIGGER trg_integration_patient_asset_safe_insert BEFORE INSERT ON integration_patient_asset
WHEN NOT EXISTS (SELECT 1 FROM media_asset a WHERE a.asset_id = NEW.asset_id
    AND a.asset_kind = 'illustration' AND a.is_synthetic = 1 AND a.contains_identifiable_people = 0)
BEGIN SELECT RAISE(ABORT, 'bridge requires safe original synthetic illustration'); END;

CREATE TRIGGER trg_integration_patient_asset_safe_update BEFORE UPDATE ON integration_patient_asset
WHEN NOT EXISTS (SELECT 1 FROM media_asset a WHERE a.asset_id = NEW.asset_id
    AND a.asset_kind = 'illustration' AND a.is_synthetic = 1 AND a.contains_identifiable_people = 0)
BEGIN SELECT RAISE(ABORT, 'bridge requires safe original synthetic illustration'); END;

CREATE TRIGGER trg_integration_patient_asset_key_update BEFORE UPDATE ON integration_patient_asset
WHEN NEW.patient_id IS NOT OLD.patient_id OR NEW.asset_id IS NOT OLD.asset_id
BEGIN SELECT RAISE(ABORT, 'primary key is immutable'); END;

CREATE TRIGGER trg_integration_patient_asset_asset_update BEFORE UPDATE ON media_asset
WHEN EXISTS (SELECT 1 FROM integration_patient_asset b WHERE b.asset_id = OLD.asset_id)
    AND (NEW.asset_kind != 'illustration' OR NEW.is_synthetic != 1 OR NEW.contains_identifiable_people != 0)
BEGIN SELECT RAISE(ABORT, 'linked asset must remain a safe synthetic illustration'); END;

CREATE VIEW vw_integration_patient_asset AS
SELECT b.*, e.patient_code, a.title AS asset_title, r.representation_id, c.mime_type,
       c.content_sha256, c.byte_length, (p.content_sha256 IS NOT NULL) AS is_embedded
FROM integration_patient_asset b JOIN health_patient e USING (patient_id)
JOIN media_asset a USING (asset_id)
JOIN media_representation r ON r.asset_id = a.asset_id AND r.representation_role = 'original'
JOIN media_content c USING (content_sha256)
LEFT JOIN media_blob p USING (content_sha256);

CREATE TABLE integration_report_asset (
    report_id INTEGER NOT NULL CHECK (report_id > 0),
    asset_id INTEGER NOT NULL CHECK (asset_id > 0),
    link_role TEXT NOT NULL CHECK (link_role = 'educational_attachment'),
    caption_text TEXT NOT NULL CHECK (length(trim(caption_text)) BETWEEN 1 AND 1024),
    linked_on TEXT NOT NULL CHECK (linked_on GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    PRIMARY KEY (report_id, asset_id),
    FOREIGN KEY (report_id) REFERENCES health_report(report_id) ON DELETE RESTRICT,
    FOREIGN KEY (asset_id) REFERENCES media_asset(asset_id) ON DELETE RESTRICT
) STRICT;

CREATE INDEX ix_integration_report_asset_asset ON integration_report_asset(asset_id);

CREATE TRIGGER trg_integration_report_asset_safe_insert BEFORE INSERT ON integration_report_asset
WHEN NOT EXISTS (SELECT 1 FROM media_asset a WHERE a.asset_id = NEW.asset_id
    AND a.asset_kind = 'document' AND a.is_synthetic = 1 AND a.contains_identifiable_people = 0)
BEGIN SELECT RAISE(ABORT, 'bridge requires safe original synthetic document'); END;

CREATE TRIGGER trg_integration_report_asset_safe_update BEFORE UPDATE ON integration_report_asset
WHEN NOT EXISTS (SELECT 1 FROM media_asset a WHERE a.asset_id = NEW.asset_id
    AND a.asset_kind = 'document' AND a.is_synthetic = 1 AND a.contains_identifiable_people = 0)
BEGIN SELECT RAISE(ABORT, 'bridge requires safe original synthetic document'); END;

CREATE TRIGGER trg_integration_report_asset_key_update BEFORE UPDATE ON integration_report_asset
WHEN NEW.report_id IS NOT OLD.report_id OR NEW.asset_id IS NOT OLD.asset_id
BEGIN SELECT RAISE(ABORT, 'primary key is immutable'); END;

CREATE TRIGGER trg_integration_report_asset_asset_update BEFORE UPDATE ON media_asset
WHEN EXISTS (SELECT 1 FROM integration_report_asset b WHERE b.asset_id = OLD.asset_id)
    AND (NEW.asset_kind != 'document' OR NEW.is_synthetic != 1 OR NEW.contains_identifiable_people != 0)
BEGIN SELECT RAISE(ABORT, 'linked asset must remain a safe synthetic document'); END;

CREATE VIEW vw_integration_report_asset AS
SELECT b.*, e.report_status, a.title AS asset_title, r.representation_id, c.mime_type,
       c.content_sha256, c.byte_length, (p.content_sha256 IS NOT NULL) AS is_embedded
FROM integration_report_asset b JOIN health_report e USING (report_id)
JOIN media_asset a USING (asset_id)
JOIN media_representation r ON r.asset_id = a.asset_id AND r.representation_role = 'original'
JOIN media_content c USING (content_sha256)
LEFT JOIN media_blob p USING (content_sha256);
