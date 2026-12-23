# Retail revenue audit

This project takes the UCI Online Retail II workbook, two sheets of invoice lines from December 2009 to December 2011, and outputs aggregate tables for purchases, returns, net transaction value, countries, cohorts, and RFM segments. It exists so those totals can be traced back to explicit line rules, including how net value changes when exact-duplicate lines are kept or dropped.

## Run It Locally

```bash
git clone https://github.com/arni1596/retail-revenue-audit.git
cd retail-revenue-audit && sudo apt-get update && sudo apt-get install -y postgresql
python3 -m unittest discover -s tests -v
```

## How It Works & Trade-offs

- `run.py` uses the Python standard library to read both workbook sheets, reject an archive whose SHA-256 is not the reviewed UCI zip, and load the lines into a temporary PostgreSQL cluster. Published files are aggregates. Customer ids are not exported.
- Classification is one CASE in `sql/analysis.sql`. A sale needs an invoice, a timestamp, a positive unit price, and a positive quantity, and the invoice must not start with `C`. A negative quantity with a positive price is a return. A blank invoice, a null timestamp, a zero quantity, or a nonpositive price is excluded. A negative price is excluded even when the quantity is also negative.
- `invoice_at` is `timestamp` without a time zone. The offset in `2010-01-15 10:00:00+01` is dropped, so the stored clock time stays `10:00:00`.
- Sales with no customer id stay in revenue and in the unknown-buyer total. Cohorts and RFM use only identified buyers. The published net keeps every source line. A second figure drops exact repeats of the eight source fields. On the UCI extract that difference is £431,716.87. The workbook has no line id, so a repeated line can be a real second purchase.
- The validation view requires exactly 1,067,371 source rows. The fixture in `tests/fixtures/ugly_lines.csv` fails that one check and passes the other arithmetic checks.
- Monthly revenue rows exist only for months that contain a sale or a return. Later excluded lines can move the last observed date without adding a partial-month revenue row.
- RFM splits customers into cumulative thirds. Tied recency, frequency, or spend share a rank. In the fixture, two one-invoice customers with the same spend land in different segments because their recency differs.
- `analytics/` copies the published monthly and reconciliation CSVs into DuckDB and checks month coverage plus a 13p sum tolerance. It does not reopen the workbook.
- The loader parses the shared-string table in one process, and the database holds every line in a temp table. That is enough for about one million rows. It does not partition the load, store offsets as instants, or keep a durable line id.

## Verification

```text
test_cohort_grid_covers_every_observed_month_and_flags_partial_end (test_aggregates.AggregateTests.test_cohort_grid_covers_every_observed_month_and_flags_partial_end) ... ok
test_complete_source_and_reconciliation (test_aggregates.AggregateTests.test_complete_source_and_reconciliation) ... ok
test_public_files_have_no_customer_identifier_columns (test_aggregates.AggregateTests.test_public_files_have_no_customer_identifier_columns) ... ok
test_workbook_and_visuals (test_aggregates.AggregateTests.test_workbook_and_visuals) ... ok
test_messy_invoice_lines_follow_published_rules (test_ugly_lines.UglyLineTests.test_messy_invoice_lines_follow_published_rules) ... ok

----------------------------------------------------------------------
Ran 5 tests in 0.748s

OK
```

## DuckDB warehouse

[Run the dbt audit](docs/dbt-audit.md) to compare both net treatments from the verified UCI archive. The lineage documents each model's grain, and CI runs a small fixture with repeated sales, cancellation reversals, and missing identifiers.
