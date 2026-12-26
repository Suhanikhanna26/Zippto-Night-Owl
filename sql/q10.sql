-- Question 10: How many duplicate order rows did you remove?
-- Definition: Extra raw rows sharing an order_id in orders_raw (COUNT(*) - COUNT(DISTINCT order_id)).
-- Assumptions: Audited across all raw rows before filtering test/refund/cancelled rows (all 3,702 duplicate order_ids appear in pairs of 2).

SELECT
    COUNT(*) AS raw_rows,
    COUNT(DISTINCT order_id) AS distinct_order_ids,
    COUNT(*) - COUNT(DISTINCT order_id) AS duplicate_rows_removed
FROM orders_raw;
