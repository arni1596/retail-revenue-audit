select cast(month as date) as month,
       cast(gross_sales_gbp as decimal(18,2)) as gross_gbp,
       cast(returns_gbp as decimal(18,2)) as returns_gbp,
       cast(net_revenue_gbp as decimal(18,2)) as net_gbp,
       cast(sale_orders as integer) as sale_orders,
       cast(known_buyers as integer) as known_buyers,
       cast(unknown_buyer_sales_gbp as decimal(18,2)) as unknown_buyer_gbp,
       cast(partial_month as boolean) as partial_month
from {{ ref('monthly_revenue') }}
