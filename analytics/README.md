# Retail revenue audit

This downstream report uses existing public PostgreSQL summary exports, not customer-level data. dbt builds typed monthly tables in DuckDB, checks month coverage and reconciles the sums to the separately published overall totals. The 13p aggregate tolerance permits rounding across 25 monthly summaries; it is not a transaction-level reconciliation guarantee.

From this directory:

```sh
python -m venv .venv
source .venv/bin/activate
pip install dbt-duckdb==1.9.6
python prepare.py
dbt build --profiles-dir . --exclude tag:archive dbt_fixture_controls dbt_reconciliation
python export_report.py
cd reports && npm install && npm run sources && npm run build
```

To falsify the coverage test, return to analytics:

```sh
python prepare.py --drop-month
dbt seed --full-refresh --profiles-dir .
dbt run --profiles-dir . --exclude tag:archive
dbt test --select month_coverage --profiles-dir .
```

The final command must fail on the missing December 2011 row. Restore with `python prepare.py && dbt build --profiles-dir . --exclude tag:archive dbt_fixture_controls dbt_reconciliation`. The original CSVs are never changed. The validated model is exported as CSV because the Evidence connector uses a different DuckDB storage version; the report reads the tested export, not the database binary.

## Deploy at a root domain

The hosting build must run the entire data pipeline, not just Evidence. From the repository root run `bash analytics/build_site.sh`. The script installs the dbt adapter, validates the public input summaries, exports the resulting table and compiles Evidence. If any data contract fails, no new report is built.

### Vercel

Import this repository, select **Other**, set Root Directory to `analytics/reports`, and allow build access to files outside that directory. The checked-in `vercel.json` defines the install/build commands and `build` output. Select Node 22.x. Use the generated `*.vercel.app` origin at its root. No credentials are stored in this repository.

### Cloudflare Pages (alternative)

Import the repository, select no framework, use root directory `analytics/reports`, build command `bash ../build_site.sh`, output directory `build`, and Node 22. The host must provide Python 3.11 or 3.12. The script installs its dependencies itself. Deployment requires an authenticated hosting account and is not automatically configured by this repository.
