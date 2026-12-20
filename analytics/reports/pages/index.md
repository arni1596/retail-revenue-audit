---
title: Retail revenue audit
---

UCI Online Retail II — December 2009 to December 2011. December 2011 is partial. Values shown are aggregated historical transactions in GBP, not current business performance.

```sql monthly
select month, gross_gbp, returns_gbp, net_gbp, sale_orders, partial_month
from warehouse.monthly
order by month
```

<LineChart data={monthly} x=month y=net_gbp title="Monthly net transaction value (GBP)" />

<DataTable data={monthly} />
