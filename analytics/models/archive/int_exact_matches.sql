select *,
       row_number() over (
           partition by invoice, stock_code, description, quantity, invoice_at,
                        unit_price, customer_id, country
           order by source_sheet, source_row
       ) as exact_match_ordinal
from {{ ref('stg_retail_lines') }}
