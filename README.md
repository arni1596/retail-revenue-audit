# Retail revenue audit

How much transaction value remains after returns, and how sensitive is it to duplicate-looking lines?

![Net transaction value of £19.45 million, with source lines and exact-match deduplication kept as separate treatments](assets/study.svg)

PostgreSQL classifies both UCI workbook sheets and measures repeat purchasing among identifiable buyers. The report keeps buyer coverage explicit and treats partial months separately.

The scoped net value is £19.45 million. Exact deduplication lowers it by £431,716.87, so line identity matters before any operational cleanup.

![Gross sales divided into returns, net removed by exact-match dedup, and net kept after dedup](assets/detail.svg)

```mermaid
flowchart LR
  A[Public PostgreSQL summary CSVs] --> B[dbt and DuckDB contracts]
  B --> C[Validated monthly export]
  C --> D[Evidence report]
```

[Build the interactive report and falsify a data contract](analytics/README.md).

## Dataset and scope

The original source is **Online Retail II** by Daqing Chen, donated to the UCI Machine Learning Repository. The dataset covers historical transactions for a UK-based online retailer between December 1, 2009 and December 9, 2011. It includes retail and wholesale activity and has missing values. [Dataset and variable definitions](https://archive.ics.uci.edu/dataset/502/online+retail+ii) · [DOI](https://doi.org/10.24432/C5CG6D) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)

This analysis transforms both original workbook sheets into PostgreSQL staging records, classifies their financial activity, and publishes only summary tables. The source workbook and customer-level tables are excluded from the repository. The data is real historical retail data from UCI and has no connection to Salesforce.

## Reproduce

The pipeline uses Python’s standard library and PostgreSQL command-line binaries. Run from the repository root with a local PostgreSQL installation. Replace the example Windows path with the path to your installation.

```powershell
python run.py --psql 'C:/Program Files/PostgreSQL/18/bin/psql.exe' --local
```

Redraw the two figures from the published reconciliation export:

```text
python scripts/render_figure.py
```

Run the artifact checks after generating the reports:

```text
python -m unittest discover -s tests -v
```

Four artifact tests and eight PostgreSQL checks passed, including source row count, sales/returns reconciliation, cohort bounds, and the RFM customer partition. An independent comparison read both original sheets directly and used SQLite to recompute the analytical aggregates. It matched 10 reconciliation counts and eight monetary totals to the penny, including the duplicate sensitivity. It also matched all 25 monthly rows, 43 country rows, 325 cohort cells, and the RFM population and spend totals. The generated workbook was opened read-only and recalculated in Excel 16.0. All eight worksheets loaded, and the overview formulas matched PostgreSQL gross sales, returns, net value, unique known buyers, and exact-dedup net value.

The runner downloads the source archive from UCI when needed. Supply a previously downloaded original archive with `--source-zip <path>`. The loopback database is temporary. Published results use aggregate exports rather than exporting customer identifiers.

The [downloaded UCI archive](https://archive.ics.uci.edu/static/public/502/online+retail+ii.zip) has SHA-256 `572e36277c2390fbfde10664750731e0a86f55e33470d91919085f0408e67bfb`. Its `online_retail_II.xlsx` has SHA-256 `bcbe73b35f5b7babf197fb0cb983a11f5d9ff929078d4aa53d171b1f2df2e980`.

## Metric definitions

| Decision | Implementation |
| --- | --- |
| Purchase sales | Positive quantity and positive unit price on invoices without the cancellation prefix. Gross sales are the sum of quantity × unit price for those lines. |
| Returns | Negative quantity with a positive unit price, including cancellation-prefix records. Return value is the positive magnitude of these lines. |
| Net transaction value | Gross sales minus return value in GBP. It measures observed invoice activity under these definitions. It does not measure margin or cash collected. |
| Exclusions | Lines with a missing invoice or timestamp, missing or nonpositive price, missing or zero quantity, or a positive quantity on a cancellation-prefix invoice are excluded. The reconciliation reports the excluded total. |
| Duplicate-looking lines | The primary reports retain source lines. A separate sensitivity check removes exact matches across the eight source fields and reports the resulting change. |
| Customer coverage | Revenue includes qualifying lines without customer IDs. Cohort and RFM views limit activity to identifiable customers with eligible purchases. |
| Time coverage | The last calendar month is partial. First observed purchase can differ from a customer’s actual first purchase. Cohort ages without follow-up should stay blank. |

## Customer metrics

RFM uses days from the last eligible purchase to the day after the last observed invoice, distinct eligible purchase invoices per customer, and gross eligible purchase value in GBP. It groups cumulative ranks into thirds. Tied values share a rank and can leave uneven groups. Lower recency days score higher, and higher purchase frequency and gross value score higher. The segment rules identify high-value recent customers, at-risk customers with high frequency or value, one-time buyers, and other repeat buyers. These are descriptive groups. Validate them on newer data before using them as targeting criteria.

## Findings and next checks

- **Reconcile the financial baseline before using it.** The 1,067,371 source lines produced £20,972,594.57 of purchase sales and £1,527,041.43 of returns, for £19,445,553.14 of net transaction value. Excluding the 34,335 excess lines in exact-match groups changes net to £19,013,836.27, a reduction of £431,716.87. Review the repeated lines against an immutable line ID before applying a deduplication rule operationally. [Reconciliation](outputs/reconciliation.csv)
- **Keep market concentration separate from broad growth claims.** The UK accounted for £16,540,886.47, or 85.1% of net value. December 2011 is partial. Investigate sales and return changes using comparable observation windows. [Country revenue](outputs/country_revenue.csv) · [Monthly revenue](outputs/monthly_revenue.csv)
- **Treat retention and reactivation as scoped follow-up.** Unknown buyers accounted for 15.4% of gross sales. In the first observed December 2009 cohort, 337 of 955 known customers purchased again the following month (35.3%). The RFM rules identified 279 known customers as at-risk valuable. Test any reactivation offer with a holdout and measure incremental purchases. [Cohorts](outputs/cohorts.csv) · [RFM segments](outputs/rfm_segments.csv)

## Review the analysis

- [Excel report](outputs/revenue_customer_intelligence.xlsx)
- [Monthly revenue and returns](outputs/monthly_revenue.csv) · [Trend visualization](outputs/monthly_revenue.svg)
- [Country revenue](outputs/country_revenue.csv)
- [Customer cohorts](outputs/cohorts.csv) · [Retention heatmap](outputs/cohort_retention.svg)
- [RFM segments](outputs/rfm_segments.csv)
- [Reconciliation](outputs/reconciliation.csv), [line audit](outputs/line_audit.csv), and [SQL checks](outputs/validation.csv)
- [Source staging schema](sql/schema.sql), [analysis SQL](sql/analysis.sql), and [run provenance](outputs/provenance.json)
- [Tableau implementation specification](docs/tableau_spec.md)
- [Interview walkthrough](docs/interview.md)

![Online Retail II monthly purchases, returns and net transaction value](outputs/monthly_revenue.svg)

The previous checkout and result tables were unavailable for direct comparison. This is a reconstruction from the verified original dataset. Differences from any earlier figures need the original filters, date boundaries, and definitions before they can be attributed. Findings describe observed activity and do not establish the effect of a business intervention.

Ishani Talukder directed the portfolio scope and approved the public release. AI assistance contributed to implementation, analysis, tests, and documentation. The published charts and reports reflect the documented rules and validation results.

## Operational decision

Keep both treatments in the executive workbook. An exact match across the available fields can be a legitimate repeat purchase. Before changing a financial total, request immutable source line IDs and reconcile the affected lines to transaction records. The £431,716.87 difference is sensitivity to an analytical assumption and does not establish overstated sales.
