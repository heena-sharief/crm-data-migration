-- Customers whose do not contact flag was on only one of their duplicate records.
-- Run this in crm.db after migrate.py. Every one of them should show 1.
SELECT DISTINCT c.customer_id, c.name, c.do_not_contact
FROM customers AS c
JOIN migration_log AS l
  ON l.file = 'customers' AND l.result = 'merged' AND l.detail = 'merged into ' || c.customer_id
WHERE c.do_not_contact = 1
ORDER BY c.customer_id;
