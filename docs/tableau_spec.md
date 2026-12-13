# Tableau implementation specification

This specification builds a dashboard from the aggregate PostgreSQL exports. It does not require the original workbook or a live connection to customer-level data. Keep the CSVs as separate data sources to preserve their native grains.

## Data sources and grains

| Data source | Grain | Main view |
| --- | --- | --- |
| [Monthly revenue](../outputs/monthly_revenue.csv) | One row per calendar month | Sales, return value and net by month |
| [Country revenue](../outputs/country_revenue.csv) | One row per reported country | Country composition and return exposure |
| [Cohorts](../outputs/cohorts.csv) | One row per first observed purchase month and cohort age | Observed retention heatmap |
| [RFM segments](../outputs/rfm_segments.csv) | One row per published segment | Customer mix and purchase-value profile |
| [Reconciliation](../outputs/reconciliation.csv) | One row for the full dataset scope | Decision log and data coverage |

Connect using **Text file**, set date fields as dates and financial fields as decimal measures, and set counts to whole numbers. Store rate fields as numeric fractions and apply percentage formatting in Tableau. Use a fixed GBP label without mixing the amount fields with counts.

## Worksheets

### Monthly trend

- Columns: Month from `month`, continuous and chronological. Rows: `gross_sales_gbp`, `returns_gbp`, and `net_revenue_gbp` using Measure Values and Measure Names.
- Plot the returns magnitude as a separate series and label net as gross minus that magnitude.
- Add sale-order count from `sale_orders` and known-buyer count from `known_buyers` to the tooltip. Use `partial_month` to annotate December 2011. Keep `unknown_buyer_sales_gbp` visible as a coverage metric.

### Country composition

- Show countries in descending gross sales with a horizontal bar. Provide gross, returns, net, and order counts in the tooltip.
- Calculate the aggregate return-value share as `SUM([returns_gbp]) / SUM([gross_sales_gbp])` for rows with positive gross sales. Use an explicit null for no denominator. Describe the ratio as a monetary exposure, not the percentage of customers or orders returned.
- Keep the top-N country filter local to this sheet. The monthly export has no country dimension, so a country drill-down cannot update the monthly trend from these files.

### Cohort heatmap

- Rows: `cohort_month` as discrete month. Columns: `age_month` as a discrete integer. Color: `retention_rate`. Tooltip: `active_customers` and `cohort_size`.
- For a cell use `SUM([active_customers]) / SUM([cohort_size])`. Avoid averaging retention percentages across cohort sizes. If adding a cross-cohort view, fix it at a single cohort age so a repeated cohort denominator is not summed across ages. Use `activity_month` in the tooltip and distinguish activity in the partial final month using `partial_month`.
- Compare recent cohorts only where enough follow-up exists. Leave future ages unfilled and distinguish any measured zero within an observed age from missing future rows. State that customers enter at first observed purchase.

### Customer segments

- Display `customers`, share of known purchasers, and segment `gross_sales_gbp`. In tooltips show `avg_recency_days`, `avg_purchase_frequency`, and `gross_per_customer_gbp`. Use the segment label as the dimension and specify the RFM snapshot date in the subtitle.
- Keep this panel independent of country and monthly filters. Use aggregate segment values for prioritization hypotheses without exporting individual records or extrapolating to anonymous shoppers.

## Dashboard layout

Place monthly activity and summary totals first. Put country composition, cohorts and segment profiles below. Keep measure definitions, partial-period notes and the source credit near the views they qualify. Use numeric tooltips and a clear visual label for excluded, missing and unobservable values.

## Validation before sharing

1. Compare the monthly gross, returns and net sums with [the reconciliation](../outputs/reconciliation.csv). Verify that gross minus returns equals net within the SQL tolerance. Review `excluded_rows`, `missing_customer_rows`, `duplicate_excess_rows` and `dedup_net_revenue_gbp` separately.
2. Verify customer segment totals against the known-purchaser scope and check that observed cohort month-zero cells reconcile to cohort size.
3. Verify the last-month note, local filter actions, tooltip units and missing-vs-zero display.
4. Publish aggregate extracts only. Add the UCI dataset link, attribution to Daqing Chen, and the [CC BY 4.0 license](https://creativecommons.org/licenses/by/4.0/) to the dashboard caption.

This file specifies a Tableau build. A Tableau workbook or online dashboard is not included.
