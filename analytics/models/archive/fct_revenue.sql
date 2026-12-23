select source_line_id, source_sheet, source_row, invoice, stock_code,
       invoice_at, customer_id, country, line_type, amount_gbp,
       exact_match_ordinal = 1 as in_exact_match_sensitivity
from {{ ref('int_exact_matches') }}
where line_type in ('sale', 'return')
