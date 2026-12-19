-- Does the money add up? Loaded + held + excluded has to equal the export.
-- Quotes with no readable amount have nothing to add, so they show up in needs_review.csv instead.
SELECT
    ROUND(SUM(r.amount_cents) / 100.0, 2)                                                  AS export_total,
    ROUND((SELECT SUM(amount_cents) FROM quotes) / 100.0, 2)                               AS crm_total,
    ROUND(SUM(CASE WHEN l.result = 'held'     THEN r.amount_cents ELSE 0 END) / 100.0, 2)  AS held_total,
    ROUND(SUM(CASE WHEN l.result = 'excluded' THEN r.amount_cents ELSE 0 END) / 100.0, 2)  AS excluded_total,
    ROUND((SUM(r.amount_cents)
        - (SELECT SUM(amount_cents) FROM quotes)
        - SUM(CASE WHEN l.result IN ('held', 'excluded') THEN r.amount_cents ELSE 0 END)) / 100.0, 2) AS difference
FROM raw_quotes AS r
JOIN migration_log AS l
  ON l.file = 'quotes' AND l.row_id = r.quote_id;
