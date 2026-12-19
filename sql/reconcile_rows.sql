-- Is every row from the old export accounted for?
-- in_crm is counted from the real tables, so it has to equal loaded.
SELECT
    l.file,
    COUNT(*)                                             AS in_export,
    SUM(l.result = 'loaded')                             AS loaded,
    SUM(l.result = 'merged')                             AS merged,
    SUM(l.result = 'held')                               AS held,
    SUM(l.result = 'excluded')                           AS excluded,
    CASE l.file
        WHEN 'customers' THEN (SELECT COUNT(*) FROM customers)
        WHEN 'contacts'  THEN (SELECT COUNT(*) FROM contacts)
        ELSE                  (SELECT COUNT(*) FROM quotes)
    END                                                  AS in_crm
FROM migration_log AS l
GROUP BY l.file
ORDER BY in_export DESC;
