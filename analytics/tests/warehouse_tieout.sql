with actual as (
  select sum(gross_gbp) as gross, sum(returns_gbp) as returns, sum(net_gbp) as net
  from {{ ref('monthly') }}
), expected as (
  select cast(gross_sales_gbp as decimal(18,2)) as gross,
         cast(returns_gbp as decimal(18,2)) as returns,
         cast(net_revenue_gbp as decimal(18,2)) as net
  from {{ ref('reconciliation') }}
)
select actual.* from actual cross join expected
where abs(actual.gross - expected.gross) > 0.13
or abs(actual.returns - expected.returns) > 0.13
or abs(actual.net - expected.net) > 0.13
