-- Question 11: How many raw rows have timestamps stamped in UTC?
-- Definition: Raw rows in orders_raw whose created_at ends with 'Z' (verified 100% identical to source_system='legacy_pos').
-- Assumptions: Counted on raw orders_raw prior to deduplication or filtering.

SELECT
    COUNT(*) AS raw_rows,
    SUM(CASE WHEN created_at LIKE '%Z' THEN 1 ELSE 0 END) AS utc_raw_rows_ends_z,
    SUM(CASE WHEN source_system = 'legacy_pos' THEN 1 ELSE 0 END) AS legacy_pos_raw_rows,
    SUM(CASE WHEN (created_at LIKE '%Z') != (source_system = 'legacy_pos') THEN 1 ELSE 0 END) AS mismatch_count
FROM orders_raw;
