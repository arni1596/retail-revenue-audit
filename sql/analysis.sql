CREATE TEMP TABLE retail_lines AS
SELECT r.*,
       CASE
           WHEN invoice IS NULL OR invoice_at IS NULL THEN 'missing_invoice_or_date'
           WHEN unit_price IS NULL OR unit_price <= 0 THEN 'nonpositive_or_missing_price'
           WHEN quantity IS NULL OR quantity = 0 THEN 'zero_or_missing_quantity'
           WHEN quantity < 0 THEN 'return'
           WHEN upper(left(invoice, 1)) = 'C' THEN 'positive_cancellation'
           ELSE 'sale'
       END AS line_type,
       quantity * unit_price AS amount,
       date_trunc('month', invoice_at)::date AS month
FROM raw_retail r;

CREATE TEMP VIEW monthly_revenue AS
SELECT month,
       ROUND(COALESCE(sum(amount) FILTER (WHERE line_type = 'sale'),0),2) AS gross_sales_gbp,
       ROUND(COALESCE(-sum(amount) FILTER (WHERE line_type = 'return'),0),2) AS returns_gbp,
       ROUND(sum(amount),2) AS net_revenue_gbp,
       count(DISTINCT invoice) FILTER (WHERE line_type = 'sale') AS sale_orders,
       count(DISTINCT customer_id) FILTER (WHERE line_type = 'sale') AS known_buyers,
       ROUND(COALESCE(sum(amount) FILTER (WHERE line_type = 'sale' AND customer_id IS NULL),0),2)
           AS unknown_buyer_sales_gbp,
       month = (SELECT max(month) FROM retail_lines) AND
           (SELECT max(invoice_at)::date FROM retail_lines) <
               (month + interval '1 month' - interval '1 day')::date AS partial_month
FROM retail_lines
WHERE line_type IN ('sale', 'return')
GROUP BY month;

CREATE TEMP VIEW country_revenue AS
SELECT COALESCE(country, 'Unspecified') AS country,
       ROUND(COALESCE(sum(amount) FILTER (WHERE line_type = 'sale'),0),2) AS gross_sales_gbp,
       ROUND(COALESCE(-sum(amount) FILTER (WHERE line_type = 'return'),0),2) AS returns_gbp,
       ROUND(sum(amount),2) AS net_revenue_gbp,
       count(DISTINCT invoice) FILTER (WHERE line_type = 'sale') AS sale_orders,
       count(DISTINCT customer_id) FILTER (WHERE line_type = 'sale') AS known_buyers
FROM retail_lines
WHERE line_type IN ('sale','return')
GROUP BY 1;

CREATE TEMP TABLE customer_month AS
SELECT DISTINCT customer_id, month FROM retail_lines
WHERE line_type = 'sale' AND customer_id IS NOT NULL;

CREATE TEMP VIEW cohorts AS
WITH first_month AS (
    SELECT customer_id, min(month) AS cohort_month FROM customer_month GROUP BY customer_id
), counts AS (
    SELECT cohort_month, count(*) AS cohort_size FROM first_month GROUP BY cohort_month
), active AS (
    SELECT f.cohort_month, m.month AS activity_month, count(*) AS active_customers
    FROM first_month f JOIN customer_month m USING (customer_id)
    GROUP BY f.cohort_month,m.month
), bounds AS (
    SELECT date_trunc('month',max(invoice_at))::date AS final_month,
           max(invoice_at)::date AS last_date FROM retail_lines
)
SELECT c.cohort_month, s.month::date AS activity_month,
       (extract(year FROM age(s.month,c.cohort_month)) * 12 +
        extract(month FROM age(s.month,c.cohort_month)))::int AS age_month,
       COALESCE(a.active_customers,0) AS active_customers, c.cohort_size,
       ROUND(COALESCE(a.active_customers,0)::numeric/c.cohort_size,6) AS retention_rate,
       s.month::date = b.final_month AND b.last_date <
           (b.final_month + interval '1 month' - interval '1 day')::date AS partial_month
FROM counts c CROSS JOIN bounds b
CROSS JOIN LATERAL generate_series(c.cohort_month::timestamp,b.final_month::timestamp,interval '1 month') s(month)
LEFT JOIN active a ON a.cohort_month=c.cohort_month AND a.activity_month=s.month::date;

CREATE TEMP TABLE customers AS
WITH snapshot AS (
    SELECT max(invoice_at)::date + 1 AS anchor_date FROM retail_lines
)
SELECT customer_id, (SELECT anchor_date FROM snapshot)-max(invoice_at)::date AS recency_days,
       count(DISTINCT invoice) AS purchase_frequency, sum(amount) AS monetary_gross_gbp
FROM retail_lines
WHERE line_type='sale' AND customer_id IS NOT NULL
GROUP BY customer_id;

CREATE TEMP VIEW rfm_segments AS
WITH ranked AS (
    SELECT *,
           cume_dist() OVER (ORDER BY recency_days DESC) AS recency_rank,
           cume_dist() OVER (ORDER BY purchase_frequency) AS frequency_rank,
           cume_dist() OVER (ORDER BY monetary_gross_gbp) AS monetary_rank
    FROM customers
), scored AS (
    SELECT *, ceil(3*recency_rank)::int AS r,
           ceil(3*frequency_rank)::int AS f, ceil(3*monetary_rank)::int AS m FROM ranked
), segmented AS (
    SELECT *, CASE
        WHEN r=3 AND f=3 AND m=3 THEN 'High-value recent'
        WHEN r=1 AND (f=3 OR m=3) THEN 'At-risk valuable'
        WHEN purchase_frequency=1 THEN 'One-time buyers'
        ELSE 'Other repeat buyers'
    END AS segment FROM scored
)
SELECT segment, count(*) AS customers,
       ROUND(avg(recency_days),2) AS avg_recency_days,
       ROUND(avg(purchase_frequency),2) AS avg_purchase_frequency,
       ROUND(sum(monetary_gross_gbp),2) AS gross_sales_gbp,
       ROUND(sum(monetary_gross_gbp)/count(*),2) AS gross_per_customer_gbp
FROM segmented GROUP BY segment;

CREATE TEMP TABLE duplicate_groups AS
SELECT line_type, amount, count(*)-1 AS duplicate_rows
FROM retail_lines
GROUP BY invoice,stock_code,description,quantity,invoice_at,unit_price,customer_id,country,line_type,amount
HAVING count(*) > 1;

CREATE TEMP VIEW reconciliation AS
WITH primary_values AS (
    SELECT count(*) AS source_rows, count(*) FILTER (WHERE line_type='sale') AS sale_rows,
           count(*) FILTER (WHERE line_type='return') AS return_rows,
           count(*) FILTER (WHERE line_type NOT IN ('sale','return')) AS excluded_rows,
           count(*) FILTER (WHERE customer_id IS NULL) AS missing_customer_rows,
           count(*) FILTER (WHERE line_type='sale' AND customer_id IS NULL) AS unknown_buyer_sale_rows,
           count(*) FILTER (WHERE upper(left(invoice,1))='C') AS cancellation_prefix_rows,
           count(DISTINCT invoice) FILTER (WHERE line_type='sale') AS sale_orders,
           ROUND(sum(amount) FILTER (WHERE line_type='sale'),2) AS gross_sales_gbp,
           ROUND(-sum(amount) FILTER (WHERE line_type='return'),2) AS returns_gbp,
           ROUND(sum(amount) FILTER (WHERE line_type IN ('sale','return')),2) AS net_revenue_gbp,
           ROUND(sum(amount) FILTER (WHERE line_type='sale' AND customer_id IS NULL),2)
               AS unknown_buyer_sales_gbp
    FROM retail_lines
), duplicates AS (
    SELECT sum(duplicate_rows) AS duplicate_excess_rows,
           ROUND(sum(duplicate_rows*amount) FILTER (WHERE line_type='sale'),2) AS duplicate_gross_gbp,
           ROUND(-sum(duplicate_rows*amount) FILTER (WHERE line_type='return'),2) AS duplicate_returns_gbp,
           ROUND(sum(duplicate_rows*amount) FILTER (WHERE line_type IN ('sale','return')),2)
               AS duplicate_net_gbp
    FROM duplicate_groups
)
SELECT p.*, d.*, p.net_revenue_gbp - d.duplicate_net_gbp AS dedup_net_revenue_gbp,
       (SELECT count(*) FROM customers) AS known_buyers,
       (SELECT min(invoice_at)::date FROM retail_lines) AS first_date,
       (SELECT max(invoice_at)::date FROM retail_lines) AS last_date
FROM primary_values p CROSS JOIN duplicates d;

CREATE TEMP VIEW line_audit AS
SELECT source_sheet,line_type,count(*) AS rows,ROUND(COALESCE(sum(amount),0),2) AS signed_amount_gbp
FROM retail_lines GROUP BY source_sheet,line_type;

CREATE TEMP VIEW validation AS
SELECT 'UCI row count 1,067,371' AS test,source_rows=1067371 AS passed FROM reconciliation
UNION ALL SELECT 'Source classification partitions all rows', source_rows=sale_rows+return_rows+excluded_rows FROM reconciliation
UNION ALL SELECT 'Gross minus credits equals net to rounding tolerance', abs(gross_sales_gbp-returns_gbp-net_revenue_gbp)<=0.01 FROM reconciliation
UNION ALL SELECT 'Month net reconciles within rounding tolerance',abs(net_revenue_gbp-(SELECT sum(net_revenue_gbp) FROM monthly_revenue))<=0.15 FROM reconciliation
UNION ALL SELECT 'Country net reconciles within rounding tolerance',abs(net_revenue_gbp-(SELECT sum(net_revenue_gbp) FROM country_revenue))<=0.35 FROM reconciliation
UNION ALL SELECT 'Cohort month zero equals initial cohort membership',NOT EXISTS(SELECT 1 FROM cohorts WHERE age_month=0 AND active_customers<>cohort_size)
UNION ALL SELECT 'No cohort retention above one or below zero',NOT EXISTS(SELECT 1 FROM cohorts WHERE retention_rate<0 OR retention_rate>1)
UNION ALL SELECT 'RFM segments partition known buyers',known_buyers=(SELECT sum(customers) FROM rfm_segments) FROM reconciliation;

