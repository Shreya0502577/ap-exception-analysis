-- name: 1_monthly_volume
-- Invoice count and value per month, with month-over-month change (LAG)
WITH m AS (
  SELECT substr(invoice_date,1,7) AS month, COUNT(*) AS invoices, ROUND(SUM(amount),0) AS total_value
  FROM invoices GROUP BY 1)
SELECT month, invoices, total_value,
       ROUND(100.0*(total_value - LAG(total_value) OVER (ORDER BY month)) / LAG(total_value) OVER (ORDER BY month),1) AS mom_change_pct
FROM m ORDER BY month;

-- name: 2_exception_breakdown
-- Which exception types are most common, and how much money is tied up in them?
SELECT exception_type, COUNT(*) AS cases,
       ROUND(100.0*COUNT(*)/SUM(COUNT(*)) OVER (),1) AS pct_of_exceptions,
       ROUND(SUM(amount),0) AS value_affected
FROM invoices WHERE exception_type IS NOT NULL
GROUP BY exception_type ORDER BY cases DESC;

-- name: 3_worst_suppliers
-- Suppliers ranked by exception rate (at least 50 invoices so rates are meaningful)
WITH s AS (
  SELECT i.supplier_id, COUNT(*) AS invoices,
         SUM(CASE WHEN i.exception_type IS NOT NULL THEN 1 ELSE 0 END) AS exceptions
  FROM invoices i GROUP BY i.supplier_id HAVING COUNT(*) >= 50)
SELECT RANK() OVER (ORDER BY 1.0*exceptions/invoices DESC) AS rnk,
       su.supplier_name, su.category, invoices, exceptions,
       ROUND(100.0*exceptions/invoices,1) AS exception_rate_pct
FROM s JOIN suppliers su USING (supplier_id)
ORDER BY rnk LIMIT 10;

-- name: 4_ageing_open_invoices
-- Ageing buckets for unpaid invoices as of 2026-06-30
SELECT CASE
         WHEN julianday('2026-06-30') - julianday(due_date) <= 0  THEN 'Not yet due'
         WHEN julianday('2026-06-30') - julianday(due_date) <= 30 THEN '1-30 days overdue'
         WHEN julianday('2026-06-30') - julianday(due_date) <= 60 THEN '31-60 days overdue'
         ELSE '60+ days overdue' END AS bucket,
       COUNT(*) AS invoices, ROUND(SUM(amount),0) AS value
FROM invoices WHERE status <> 'Paid'
GROUP BY bucket ORDER BY MIN(julianday('2026-06-30') - julianday(due_date));

-- name: 5_duplicate_invoices
-- Same supplier + invoice number + amount appearing more than once
SELECT supplier_id, invoice_number, amount, COUNT(*) AS times_entered
FROM invoices GROUP BY supplier_id, invoice_number, amount
HAVING COUNT(*) > 1 ORDER BY amount DESC LIMIT 15;

-- name: 6_late_payment_by_category
-- Share of paid invoices paid after the due date, by supplier category
SELECT su.category, COUNT(*) AS paid_invoices,
       ROUND(100.0*SUM(CASE WHEN i.payment_date > i.due_date THEN 1 ELSE 0 END)/COUNT(*),1) AS late_pct,
       ROUND(AVG(julianday(i.payment_date) - julianday(i.due_date)),1) AS avg_days_vs_due
FROM invoices i JOIN suppliers su USING (supplier_id)
WHERE i.status = 'Paid' GROUP BY su.category ORDER BY late_pct DESC;

-- name: 7_statement_reconciliation
-- Statement items that are missing from our ledger or have a different amount
SELECT st.supplier_id, st.invoice_number, st.statement_amount, i.amount AS ledger_amount,
       CASE WHEN i.invoice_id IS NULL THEN 'Missing in ledger'
            ELSE 'Amount mismatch' END AS issue
FROM statements st
LEFT JOIN (SELECT invoice_number, MIN(invoice_id) AS invoice_id, MIN(amount) AS amount
           FROM invoices GROUP BY invoice_number) i ON i.invoice_number = st.invoice_number
WHERE i.invoice_id IS NULL OR ABS(i.amount - st.statement_amount) > 0.01
ORDER BY issue, supplier_id LIMIT 20;
