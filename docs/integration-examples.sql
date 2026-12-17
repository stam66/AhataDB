-- Read-only queries for Ahata.sqlite and AhataLite.sqlite.
-- Illustration associations carry no claim of photographic product accuracy.
SELECT product_id, product_name, asset_title, is_primary, mime_type, is_embedded
FROM vw_integration_product_asset ORDER BY product_id, asset_id LIMIT 12;

-- Each patient illustration is an original non-identifying placeholder.
SELECT patient_code, caption_text, asset_title, is_embedded
FROM vw_integration_patient_asset ORDER BY patient_id LIMIT 12;

-- These are general educational documents. Health retains the actual report text.
SELECT report_id, caption_text, mime_type, is_embedded
FROM vw_integration_report_asset ORDER BY report_id LIMIT 12;

SELECT report_text FROM health_report WHERE report_id = 3;

SELECT 'payload_rows' AS measure, count(*) AS quantity FROM media_blob;
SELECT 'payload_bytes' AS measure, coalesce(sum(length(content)), 0) AS quantity FROM media_blob;
