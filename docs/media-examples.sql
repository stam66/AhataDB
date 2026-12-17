-- Original synthetic assets and their licences. Works without embedded payloads.
SELECT asset_code, title, asset_kind, mime_type, byte_length, license_id,
       has_original_blob FROM vw_media_asset_catalogue ORDER BY asset_id;

-- Compare original, preview and thumbnail metadata and payload availability.
SELECT asset_id, representation_role, mime_type, width_px, height_px,
       duration_ms, page_count, byte_length, has_blob
FROM vw_media_representation_availability ORDER BY representation_id;

-- Collection ordering is independent of asset identifiers.
SELECT collection_title, position_index, asset_code, asset_title
FROM vw_media_collection_contents ORDER BY collection_id, position_index;

-- Tags have Unicode labels and can belong to several assets.
SELECT tag_code, tag_label, asset_count FROM vw_media_tag_usage ORDER BY tag_id;

-- Actual BLOB storage and declared content sizes are separate concerns.
SELECT count(*) AS embedded_payloads, COALESCE(sum(length(content)), 0) AS embedded_bytes
FROM media_blob;
