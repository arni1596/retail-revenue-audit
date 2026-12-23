with fact as (
    select count(*) as lines, round(coalesce(sum(amount_gbp),0),2) as net_gbp
    from {{ ref('fct_revenue') }}
)
select r.*
from {{ ref('mart_reconciliation') }} r cross join fact
where r.source_rows <> r.sale_rows + r.return_rows + r.excluded_rows
   or fact.lines <> r.sale_rows + r.return_rows
   or fact.net_gbp <> r.net_gbp
   or r.gross_sales_gbp - r.returns_gbp <> r.net_gbp
