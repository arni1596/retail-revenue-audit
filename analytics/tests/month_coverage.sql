with expected as (
  select cast(month as date) as month
  from generate_series(date '2009-12-01', date '2011-12-01', interval '1 month') as t(month)
)
select coalesce(e.month, a.month) as month
from expected e full outer join {{ ref('monthly') }} a using (month)
where e.month is null or a.month is null
