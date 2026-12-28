-- Frozen synthetic observations in minutes since midnight UTC.
WITH samples (incident, observed_at, source_at, report_at, row_count, distinct_ids) AS (
    SELECT 'orders', 600, 597, 545, 1200, 1200
    UNION ALL SELECT 'billing', 600, 548, 546, 830, 830
    UNION ALL SELECT 'returns', 600, 594, 591, 900, 885
    UNION ALL SELECT 'stock', 600, 594, 585, 760, 760
    UNION ALL SELECT 'unknown', 600, NULL, 535, 250, 250
    UNION ALL SELECT 'mixed', 600, 540, 520, 910, 900
)
SELECT incident, observed_at - source_at AS source_lag,
       observed_at - report_at AS report_lag,
       row_count - distinct_ids AS extra_rows
FROM samples
ORDER BY incident;
