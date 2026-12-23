# DuckDB and dbt audit

The warehouse independently reproduces the existing PostgreSQL reconciliation. The original Excel, customer cohort and RFM reports retain the PostgreSQL runner. The raw audit uses its own DuckDB file so it does not replace the existing report warehouse. The monthly mart is suitable for Tableau or another BI tool and has no publishing requirement.

    Verified UCI ZIP → raw_retail → stg_retail_lines → int_exact_matches
                                                        ↓           ↓
                                                   fct_revenue   mart_reconciliation
                                                        ↓
                                               mart_monthly_revenue

| Relation | Grain and purpose |
| --- | --- |
| raw_retail | One source workbook row, keyed by the sheet and row coordinates |
| stg_retail_lines | One source row with a precedence-ordered line type and signed quantity × unit price |
| int_exact_matches | One source row with its ordinal among all eight identical source attributes |
| fct_revenue | One eligible sale or return row, with the potential duplicate scenario flag retained |
| mart_reconciliation | One record comparing sale, return, exclusions, primary net and collapsed net |
| mart_monthly_revenue | One calendar month and rounded gross, returns, primary net and sensitivity net |

Source provenance and license are documented in the README. A verified archive hash and record-count reconciliation protect this immutable historical snapshot. Recency monitoring would be misleading on a fixed, historical workbook. The source has no immutable transaction-line identifiers, and sheet coordinates identify only the published rows. Identical rows remain in primary revenue and could represent legitimate repeat transactions. Rounded monthly values may sum a few cents away from a rounded ungrouped total.

## Run with Python 3.12

    python -m venv .venv
    pip install -r requirements-dbt.txt
    python scripts/dbt_run.py --fixture
    python scripts/dbt_run.py
    dbt docs generate --project-dir analytics --profiles-dir analytics --target source_audit

Activate the virtual environment before installing or running. Pass --source-zip with a local copy of the official archive for an offline run. The full run writes outputs/dbt_monthly_revenue.csv. Use target/manifest.json or dbt docs serve --project-dir analytics --profiles-dir analytics --target source_audit to inspect dbt lineage.

## Interview walkthrough

In 30 seconds, explain the decision first. Two identical rows can be separate purchases, so the workbook keeps both in the main total and shows how much a collapse policy would change it.

In two minutes, trace one source row from sheet coordinates through classification, exact-match ranking and the signed revenue fact. Show that the two repeated fixture rows survive, the negative cancellation reduces net, a positive cancellation is excluded, and a missing buyer can still contribute sales. A source-system transaction-line ID and reconciliation to the ledger would be prerequisites for correcting a reported total. DuckDB needs no server and is useful for the repeatable warehouse check. PostgreSQL remains the reliable path for the existing reports.

Prepared with AI assistance for implementation, tests and documentation.
