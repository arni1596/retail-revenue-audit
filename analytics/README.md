# Retail revenue audit

This downstream report uses existing public PostgreSQL summary exports, not customer-level data. dbt builds typed monthly tables in DuckDB, checks month coverage and reconciles the sums to the separately published overall totals. The 13p aggregate tolerance permits rounding across 25 monthly summaries; it is not a transaction-level reconciliation guarantee.

From this directory:

```sh
python -m venv .venv
source .venv/bin/activate
pip install dbt-duckdb==1.9.6
python prepare.py
dbt build --profiles-dir .
python export_report.py
cd reports && npm install && npm run sources && npm run build
```

To falsify the coverage test, return to analytics:

```sh
python prepare.py --drop-month
dbt seed --full-refresh --profiles-dir .
dbt run --profiles-dir .
dbt test --select month_coverage --profiles-dir .
```

The final command must fail on the missing December 2011 row. Restore with `python prepare.py && dbt build --profiles-dir .`. The original CSVs are never changed. The validated model is exported as CSV because the Evidence connector uses a different DuckDB storage version; the report reads the tested export, not the database binary.
