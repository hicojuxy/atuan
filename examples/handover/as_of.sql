-- All timestamps refer to one simulated day in Beijing. HH:MM sorts lexically.
-- What was known then? Filter by receipt time BEFORE resolving duplicates.
WITH seen AS (
    SELECT * FROM events WHERE received <= :cut
),
versions AS (
    SELECT event, ticket, area, state, happened, due, source,
           MIN(received) AS first_seen, COUNT(*) AS copies
    FROM seen
    GROUP BY event, ticket, area, state, happened, due, source
),
ranked AS (
    SELECT *,
        COUNT(*) OVER (PARTITION BY event) AS variants,
        DENSE_RANK() OVER (PARTITION BY ticket ORDER BY happened DESC) AS recency
    FROM versions
),
tickets AS (
    SELECT ticket, MIN(area) AS area, MIN(due) AS due,
        SUM(copies) AS receipts, SUM(copies - 1) AS repeats,
        MAX(happened) AS changed,
        MAX(CASE WHEN recency = 1 THEN state END) AS latest,
        CASE
          WHEN MAX(variants) > 1 THEN 'conflict'
          WHEN MIN(area) <> MAX(area) OR MIN(due) <> MAX(due) THEN 'mismatch'
          WHEN SUM(CASE WHEN recency = 1 THEN 1 ELSE 0 END) > 1 THEN 'tie'
          WHEN MIN(TRIM(source)) = '' THEN 'missing'
        END AS issue
    FROM ranked GROUP BY ticket
)
SELECT ticket,
    CASE WHEN issue = 'mismatch' THEN '待核对' ELSE area END AS area,
    CASE WHEN issue = 'mismatch' THEN NULL ELSE due END AS due,
    receipts, repeats, changed, issue,
    CASE WHEN issue IS NULL THEN latest END AS state,
    CASE
      WHEN issue IS NOT NULL THEN 'check'
      WHEN latest = 'CLOSED' AND changed <= due THEN 'on_time'
      WHEN latest = 'CLOSED' THEN 'late'
      WHEN :cut >= due THEN 'overdue'
      ELSE 'active'
    END AS bucket
FROM tickets ORDER BY ticket;
