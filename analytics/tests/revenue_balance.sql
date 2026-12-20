select * from {{ ref('monthly') }}
where abs(gross_gbp - returns_gbp - net_gbp) > 0.01
or gross_gbp < 0 or returns_gbp < 0
or partial_month <> (month = date '2011-12-01')
