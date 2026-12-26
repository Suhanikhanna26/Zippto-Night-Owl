-- Question 1: How many delivered orders are there after cleaning (all 16 weeks)?
-- Definition: Cleaned, delivered orders only (duplicates, C_TEST_QA test orders, -R refund rows, and cancelled orders excluded).
-- Assumptions: All rows in orders_delivered are unique, non-test, status='DELIVERED', spanning 2026-08-03 to 2026-11-22 IST.

SELECT
    COUNT(*) AS delivered_orders,
    MIN(created_at_ist) AS min_created_at_ist,
    MAX(created_at_ist) AS max_created_at_ist
FROM orders_delivered;
