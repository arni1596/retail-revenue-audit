CREATE TEMP TABLE raw_retail (
  source_sheet integer NOT NULL,
  source_row integer NOT NULL,
  invoice text,
  stock_code text,
  description text,
  quantity numeric,
  invoice_at timestamp,
  unit_price numeric(20,4),
  customer_id text,
  country text,
  PRIMARY KEY (source_sheet, source_row)
);

