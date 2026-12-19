-- Ahata Media 0.2.0: original synthetic assets. Requires Core 0.2.0.


CREATE TABLE media_asset (
    asset_id INTEGER NOT NULL CHECK (asset_id > 0),
    asset_code TEXT NOT NULL CHECK (length(asset_code) BETWEEN 1 AND 64 AND substr(asset_code, 1, 1) GLOB '[A-Za-z0-9]' AND asset_code NOT GLOB '*[^A-Za-z0-9_-]*'),
    title TEXT NOT NULL CHECK (length(trim(title)) > 0),
    description_text TEXT NOT NULL CHECK (length(trim(description_text)) > 0),
    asset_kind TEXT NOT NULL CHECK (length(trim(asset_kind)) > 0 AND asset_kind IN ('photograph', 'illustration', 'avatar', 'portrait', 'audio', 'video', 'document')),
    owner_organisation_id INTEGER NOT NULL CHECK (owner_organisation_id > 0),
    created_on TEXT NOT NULL CHECK (length(trim(created_on)) > 0 AND created_on GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    is_synthetic INTEGER NOT NULL CHECK (is_synthetic = 1),
    contains_identifiable_people INTEGER NOT NULL CHECK (contains_identifiable_people = 0),
    PRIMARY KEY (asset_id),
    UNIQUE (asset_code),
    FOREIGN KEY (owner_organisation_id) REFERENCES core_organisation(party_id) ON DELETE RESTRICT
) STRICT;

CREATE INDEX ix_media_asset_owner_organisation_id ON media_asset(owner_organisation_id);

CREATE TRIGGER trg_media_asset_key_update BEFORE UPDATE ON media_asset
WHEN NEW.asset_id IS NOT OLD.asset_id
BEGIN SELECT RAISE(ABORT, 'primary key is immutable'); END;

CREATE TABLE media_content (
    content_sha256 TEXT NOT NULL CHECK (length(trim(content_sha256)) > 0 AND length(content_sha256) = 64 AND content_sha256 NOT GLOB '*[^0-9a-f]*'),
    byte_length INTEGER NOT NULL CHECK (byte_length BETWEEN 1 AND 10485760),
    mime_type TEXT NOT NULL CHECK (length(trim(mime_type)) > 0 AND mime_type IN ('image/png', 'image/jpeg', 'image/svg+xml', 'audio/wav', 'video/x-msvideo', 'application/pdf')),
    PRIMARY KEY (content_sha256)
) STRICT;

CREATE TRIGGER trg_media_content_key_update BEFORE UPDATE ON media_content
WHEN NEW.content_sha256 IS NOT OLD.content_sha256
BEGIN SELECT RAISE(ABORT, 'primary key is immutable'); END;

CREATE TABLE media_provenance (
    asset_id INTEGER NOT NULL CHECK (asset_id > 0),
    source_kind TEXT NOT NULL CHECK (length(trim(source_kind)) > 0 AND source_kind IN ('original', 'ai_generated')),
    creator_name TEXT NOT NULL CHECK (length(trim(creator_name)) > 0),
    rights_holder TEXT NOT NULL CHECK (length(trim(rights_holder)) > 0),
    license_id TEXT NOT NULL CHECK (length(trim(license_id)) > 0 AND license_id = 'MIT'),
    original_content_sha256 TEXT NOT NULL CHECK (length(trim(original_content_sha256)) > 0 AND length(original_content_sha256) = 64 AND original_content_sha256 NOT GLOB '*[^0-9a-f]*'),
    generation_seed TEXT NOT NULL CHECK (length(trim(generation_seed)) > 0 AND length(generation_seed) = 64 AND generation_seed NOT GLOB '*[^0-9a-f]*'),
    generated_on TEXT NOT NULL CHECK (length(trim(generated_on)) > 0 AND generated_on GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    recipe_json TEXT NOT NULL CHECK (length(trim(recipe_json)) > 0 AND json_valid(recipe_json)),
    PRIMARY KEY (asset_id),
    FOREIGN KEY (asset_id) REFERENCES media_asset(asset_id) ON DELETE RESTRICT,
    FOREIGN KEY (original_content_sha256) REFERENCES media_content(content_sha256) ON DELETE RESTRICT
) STRICT;

CREATE INDEX ix_media_provenance_original_content_sha256 ON media_provenance(original_content_sha256);

CREATE TRIGGER trg_media_provenance_key_update BEFORE UPDATE ON media_provenance
WHEN NEW.asset_id IS NOT OLD.asset_id
BEGIN SELECT RAISE(ABORT, 'primary key is immutable'); END;

CREATE TABLE media_representation (
    representation_id INTEGER NOT NULL CHECK (representation_id > 0),
    asset_id INTEGER NOT NULL CHECK (asset_id > 0),
    representation_role TEXT NOT NULL CHECK (length(trim(representation_role)) > 0 AND representation_role IN ('original', 'preview', 'thumbnail')),
    parent_representation_id INTEGER CHECK (parent_representation_id > 0),
    content_sha256 TEXT NOT NULL CHECK (length(trim(content_sha256)) > 0 AND length(content_sha256) = 64 AND content_sha256 NOT GLOB '*[^0-9a-f]*'),
    file_extension TEXT NOT NULL CHECK (length(trim(file_extension)) > 0 AND file_extension IN ('png', 'jpg', 'svg', 'wav', 'avi', 'pdf')),
    width_px INTEGER CHECK (width_px BETWEEN 1 AND 4096),
    height_px INTEGER CHECK (height_px BETWEEN 1 AND 4096),
    duration_ms INTEGER CHECK (duration_ms BETWEEN 1 AND 60000),
    page_count INTEGER CHECK (page_count BETWEEN 1 AND 100),
    recipe_json TEXT NOT NULL CHECK (length(trim(recipe_json)) > 0 AND json_valid(recipe_json)),
    PRIMARY KEY (representation_id),
    UNIQUE (asset_id, representation_role),
    UNIQUE (representation_id, asset_id),
    FOREIGN KEY (asset_id) REFERENCES media_asset(asset_id) ON DELETE RESTRICT,
    FOREIGN KEY (content_sha256) REFERENCES media_content(content_sha256) ON DELETE RESTRICT,
    FOREIGN KEY (parent_representation_id, asset_id) REFERENCES media_representation(representation_id, asset_id) ON DELETE RESTRICT,
    CHECK ((width_px IS NULL) = (height_px IS NULL)),
    CHECK ((representation_role = 'original' AND parent_representation_id IS NULL) OR (representation_role != 'original' AND parent_representation_id IS NOT NULL)),
    CHECK (parent_representation_id IS NOT representation_id)
) STRICT;

CREATE INDEX ix_media_representation_content_sha256 ON media_representation(content_sha256);

CREATE INDEX ix_media_representation_parent_representation_id_asset_id ON media_representation(parent_representation_id, asset_id);

CREATE TRIGGER trg_media_representation_key_update BEFORE UPDATE ON media_representation
WHEN NEW.representation_id IS NOT OLD.representation_id
BEGIN SELECT RAISE(ABORT, 'primary key is immutable'); END;

CREATE TABLE media_blob (
    content_sha256 TEXT NOT NULL CHECK (length(trim(content_sha256)) > 0 AND length(content_sha256) = 64 AND content_sha256 NOT GLOB '*[^0-9a-f]*'),
    content BLOB NOT NULL CHECK (length(content) BETWEEN 1 AND 10485760),
    PRIMARY KEY (content_sha256),
    FOREIGN KEY (content_sha256) REFERENCES media_content(content_sha256) ON DELETE RESTRICT
) STRICT;

CREATE TRIGGER trg_media_blob_key_update BEFORE UPDATE ON media_blob
WHEN NEW.content_sha256 IS NOT OLD.content_sha256
BEGIN SELECT RAISE(ABORT, 'primary key is immutable'); END;

CREATE TABLE media_collection (
    collection_id INTEGER NOT NULL CHECK (collection_id > 0),
    collection_code TEXT NOT NULL CHECK (length(trim(collection_code)) > 0),
    title TEXT NOT NULL CHECK (length(trim(title)) > 0),
    description_text TEXT NOT NULL CHECK (length(trim(description_text)) > 0),
    owner_organisation_id INTEGER NOT NULL CHECK (owner_organisation_id > 0),
    PRIMARY KEY (collection_id),
    UNIQUE (collection_code),
    FOREIGN KEY (owner_organisation_id) REFERENCES core_organisation(party_id) ON DELETE RESTRICT
) STRICT;

CREATE INDEX ix_media_collection_owner_organisation_id ON media_collection(owner_organisation_id);

CREATE TRIGGER trg_media_collection_key_update BEFORE UPDATE ON media_collection
WHEN NEW.collection_id IS NOT OLD.collection_id
BEGIN SELECT RAISE(ABORT, 'primary key is immutable'); END;

CREATE TABLE media_collection_item (
    collection_id INTEGER NOT NULL CHECK (collection_id > 0),
    asset_id INTEGER NOT NULL CHECK (asset_id > 0),
    position_index INTEGER NOT NULL CHECK (position_index > 0),
    PRIMARY KEY (collection_id, asset_id),
    UNIQUE (collection_id, position_index),
    FOREIGN KEY (collection_id) REFERENCES media_collection(collection_id) ON DELETE RESTRICT,
    FOREIGN KEY (asset_id) REFERENCES media_asset(asset_id) ON DELETE RESTRICT
) STRICT;

CREATE INDEX ix_media_collection_item_asset_id ON media_collection_item(asset_id);

CREATE TRIGGER trg_media_collection_item_key_update BEFORE UPDATE ON media_collection_item
WHEN NEW.collection_id IS NOT OLD.collection_id OR NEW.asset_id IS NOT OLD.asset_id
BEGIN SELECT RAISE(ABORT, 'primary key is immutable'); END;

CREATE TABLE media_tag (
    tag_id INTEGER NOT NULL CHECK (tag_id > 0),
    tag_code TEXT NOT NULL CHECK (length(trim(tag_code)) > 0),
    tag_label TEXT NOT NULL CHECK (length(trim(tag_label)) > 0),
    PRIMARY KEY (tag_id),
    UNIQUE (tag_code)
) STRICT;

CREATE TRIGGER trg_media_tag_key_update BEFORE UPDATE ON media_tag
WHEN NEW.tag_id IS NOT OLD.tag_id
BEGIN SELECT RAISE(ABORT, 'primary key is immutable'); END;

CREATE TABLE media_asset_tag (
    asset_id INTEGER NOT NULL CHECK (asset_id > 0),
    tag_id INTEGER NOT NULL CHECK (tag_id > 0),
    PRIMARY KEY (asset_id, tag_id),
    FOREIGN KEY (asset_id) REFERENCES media_asset(asset_id) ON DELETE RESTRICT,
    FOREIGN KEY (tag_id) REFERENCES media_tag(tag_id) ON DELETE RESTRICT
) STRICT;

CREATE INDEX ix_media_asset_tag_tag_id ON media_asset_tag(tag_id);

CREATE TRIGGER trg_media_asset_tag_key_update BEFORE UPDATE ON media_asset_tag
WHEN NEW.asset_id IS NOT OLD.asset_id OR NEW.tag_id IS NOT OLD.tag_id
BEGIN SELECT RAISE(ABORT, 'primary key is immutable'); END;

CREATE TABLE media_party_avatar (
    party_id INTEGER NOT NULL CHECK (party_id > 0),
    asset_id INTEGER NOT NULL CHECK (asset_id > 0),
    linked_on TEXT NOT NULL CHECK (length(trim(linked_on)) > 0 AND linked_on GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    PRIMARY KEY (party_id),
    FOREIGN KEY (party_id) REFERENCES core_party(party_id) ON DELETE RESTRICT,
    FOREIGN KEY (asset_id) REFERENCES media_asset(asset_id) ON DELETE RESTRICT
) STRICT;

CREATE INDEX ix_media_party_avatar_asset_id ON media_party_avatar(asset_id);

CREATE TRIGGER trg_media_party_avatar_key_update BEFORE UPDATE ON media_party_avatar
WHEN NEW.party_id IS NOT OLD.party_id
BEGIN SELECT RAISE(ABORT, 'primary key is immutable'); END;

CREATE TRIGGER trg_media_representation_cycle_insert BEFORE INSERT ON media_representation
WHEN NEW.parent_representation_id IS NOT NULL
BEGIN
    SELECT RAISE(ABORT, 'media representation hierarchy cycle') WHERE EXISTS (
        WITH RECURSIVE ancestors(representation_id) AS (
            SELECT NEW.parent_representation_id
            UNION
            SELECT r.parent_representation_id FROM media_representation r JOIN ancestors a
            ON r.representation_id = a.representation_id WHERE r.parent_representation_id IS NOT NULL
        ) SELECT 1 FROM ancestors WHERE representation_id = NEW.representation_id
    );
END;

CREATE TRIGGER trg_media_representation_cycle_update BEFORE UPDATE ON media_representation
WHEN NEW.parent_representation_id IS NOT NULL
BEGIN
    SELECT RAISE(ABORT, 'media representation hierarchy cycle') WHERE EXISTS (
        WITH RECURSIVE ancestors(representation_id) AS (
            SELECT NEW.parent_representation_id
            UNION
            SELECT r.parent_representation_id FROM media_representation r JOIN ancestors a
            ON r.representation_id = a.representation_id WHERE r.parent_representation_id IS NOT NULL
        ) SELECT 1 FROM ancestors WHERE representation_id = NEW.representation_id
    );
END;

CREATE VIEW vw_media_asset_catalogue AS
SELECT a.*, r.representation_id AS original_representation_id, c.mime_type,
       c.byte_length, c.content_sha256, p.license_id, p.rights_holder,
       CASE WHEN b.content_sha256 IS NULL THEN 0 ELSE 1 END AS has_original_blob
FROM media_asset a JOIN media_representation r ON r.asset_id = a.asset_id
    AND r.representation_role = 'original'
JOIN media_content c ON c.content_sha256 = r.content_sha256
JOIN media_provenance p ON p.asset_id = a.asset_id
LEFT JOIN media_blob b ON b.content_sha256 = c.content_sha256;

CREATE VIEW vw_media_representation_availability AS
SELECT r.*, c.mime_type, c.byte_length,
       CASE WHEN b.content_sha256 IS NULL THEN 0 ELSE 1 END AS has_blob
FROM media_representation r JOIN media_content c USING (content_sha256)
LEFT JOIN media_blob b USING (content_sha256);

CREATE VIEW vw_media_collection_contents AS
SELECT c.collection_id, c.title AS collection_title, i.position_index,
       a.asset_id, a.asset_code, a.title AS asset_title, a.asset_kind
FROM media_collection c JOIN media_collection_item i USING (collection_id)
JOIN media_asset a USING (asset_id);

CREATE VIEW vw_media_tag_usage AS
SELECT t.tag_id, t.tag_code, t.tag_label, count(at.asset_id) AS asset_count
FROM media_tag t LEFT JOIN media_asset_tag at USING (tag_id)
GROUP BY t.tag_id, t.tag_code, t.tag_label;

CREATE VIEW vw_media_party_avatar AS
SELECT p.party_id, p.party_kind, p.display_name, a.asset_id, a.asset_code,
       r.content_sha256, c.mime_type, c.byte_length, r.width_px, r.height_px,
       CASE WHEN b.content_sha256 IS NULL THEN 0 ELSE 1 END AS has_blob
FROM media_party_avatar pa JOIN core_party p ON p.party_id = pa.party_id
JOIN media_asset a ON a.asset_id = pa.asset_id
JOIN media_representation r ON r.asset_id = a.asset_id
    AND r.representation_role = 'original'
JOIN media_content c ON c.content_sha256 = r.content_sha256
LEFT JOIN media_blob b ON b.content_sha256 = c.content_sha256;

