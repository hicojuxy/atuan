-- Keep the import unchanged. Only confirmed, line-specific patches can override it.
CREATE TEMP VIEW effective AS
 SELECT f.line, f.via, f.alias, coalesce(a.ref,f.ref) AS ref,
        coalesce(a.pid,f.pid) AS pid, coalesce(a.unit,f.unit) AS unit,
        a.evidence
 FROM feed f LEFT JOIN approvals a USING(line);

-- A reference is global to this event. Two different payloads sharing one ref
-- are both held for review. A replay never creates another nomination.
CREATE TEMP VIEW checks AS
 WITH ranks AS (
   SELECT *, row_number() OVER (
      PARTITION BY ref,via,pid,alias,unit ORDER BY line) AS copy_n
   FROM effective
 ), sizes AS (
   SELECT ref,count(*) AS variants FROM ranks WHERE copy_n=1 GROUP BY ref
 )
 SELECT t.*, CASE
    WHEN t.ref='' THEN 'no_ref'
    WHEN t.copy_n>1 THEN 'replay'
    WHEN s.variants>1 THEN 'collision'
    WHEN t.via NOT IN ('A','B') THEN 'channel'
    WHEN t.pid='' THEN 'no_id'
    WHEN d.pid IS NULL THEN 'unknown'
    WHEN t.alias='' OR t.unit='' THEN 'incomplete'
    WHEN t.alias<>d.alias OR t.unit<>d.unit THEN 'mismatch'
    ELSE 'ok'
 END AS verdict
 FROM ranks t JOIN sizes s ON s.ref=t.ref LEFT JOIN directory d ON d.pid=t.pid;

-- Keep both source flags. Count the person once even if multiple distinct
-- references were accepted on the same channel.
CREATE TEMP VIEW people AS
 SELECT pid, max(via='A') AS in_a, max(via='B') AS in_b
 FROM checks WHERE verdict='ok' GROUP BY pid;

CREATE TEMP VIEW counts AS
 SELECT count(*) AS total, count(*) FILTER (WHERE in_a) AS a,
        count(*) FILTER (WHERE in_b) AS b,
        count(*) FILTER (WHERE in_a AND in_b) AS both
 FROM people;
