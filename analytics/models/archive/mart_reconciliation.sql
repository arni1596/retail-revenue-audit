select count(*) as source_rows,
       count(*) filter (where line_type = 'sale') as sale_rows,
       count(*) filter (where line_type = 'return') as return_rows,
       count(*) filter (where line_type not in ('sale','return')) as excluded_rows,
       round(coalesce(sum(amount_gbp) filter (where line_type = 'sale'),0),2) as gross_sales_gbp,
       round(coalesce(-sum(amount_gbp) filter (where line_type = 'return'),0),2) as returns_gbp,
       round(coalesce(sum(amount_gbp) filter (where line_type in ('sale','return')),0),2) as net_gbp,
       round(coalesce(sum(amount_gbp) filter (
           where line_type in ('sale','return') and exact_match_ordinal = 1),0),2) as collapsed_net_gbp
from {{ ref('int_exact_matches') }}
