select date_trunc('month', invoice_at)::date as month,
       round(coalesce(sum(amount_gbp) filter (where line_type = 'sale'), 0), 2) as gross_sales_gbp,
       round(coalesce(-sum(amount_gbp) filter (where line_type = 'return'), 0), 2) as returns_gbp,
       round(sum(amount_gbp), 2) as net_gbp,
       round(sum(amount_gbp) filter (where in_exact_match_sensitivity), 2) as collapsed_net_gbp
from {{ ref('fct_revenue') }}
group by 1
