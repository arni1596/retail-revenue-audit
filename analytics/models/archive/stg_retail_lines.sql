select *,
       concat(source_sheet, ':', source_row) as source_line_id,
       case
           when invoice is null or invoice_at is null then 'missing_invoice_or_date'
           when unit_price is null or unit_price <= 0 then 'nonpositive_or_missing_price'
           when quantity is null or quantity = 0 then 'zero_or_missing_quantity'
           when quantity < 0 then 'return'
           when upper(left(invoice, 1)) = 'C' then 'positive_cancellation'
           else 'sale'
       end as line_type,
       quantity * unit_price as amount_gbp
from {{ source('uci', 'raw_retail') }}
