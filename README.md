# Retail revenue audit

## What it does

Classifies purchase and return activity across both UCI Online Retail II worksheets. Produces reconciled revenue summaries, customer cohorts and a DuckDB/Evidence report.

## Quickstart

```sh
python -m pip install dbt-duckdb==1.9.6
cd analytics && python prepare.py && dbt build --profiles-dir . && python export_report.py && (cd reports && npm install && npm run sources && npm run build)
cd .. && python -m unittest discover -s tests -v
```

## Architecture & trade-offs

The source [UCI Online Retail II dataset](https://archive.ics.uci.edu/dataset/502/online+retail+ii) (Daqing Chen, CC BY 4.0) is transformed with PostgreSQL; the dbt report uses published summaries, not customer-level records. Exact duplicates may be legitimate purchases; retain the baseline and show dedup sensitivity separately. Missing customer IDs limit retention analysis; December 2011 is partial. [Data contract and failure demo](analytics/README.md) · [Source provenance](outputs/provenance.json).

## Live demo / proof

[Reconciliation](outputs/reconciliation.csv) · [SQL checks](outputs/validation.csv) · [Workbook](outputs/revenue_customer_intelligence.xlsx). The reported net is £19,445,553.14; exact-match deduplication changes it by £431,716.87, not proven financial loss.
