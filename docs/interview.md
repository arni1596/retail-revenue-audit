# Interview preparation

## Opening walkthrough

“I wanted to separate transaction activity from customer behavior. I reconstructed the analysis from the two original Online Retail II sheets and kept the definitions visible in PostgreSQL. The revenue view separates purchases from returns and adjustments. The customer views use identifiable purchasers and state their observation window. I used the resulting aggregate tables to produce an Excel report and a Tableau build specification. The project uses historical public data, and AI assisted with implementation, testing, and documentation.”

## Questions to be ready for

**Why is this a reconstruction?** The initial checkout and its output tables were unavailable. I used the original UCI source, recorded the replacement definitions, and validated their arithmetic. A difference from an earlier headline could be due to scope, treatment of returns, duplicate policy, or recency cutoff. Without original query results or metric definitions, I would leave that comparison unresolved.

**Can you call this company revenue?** The currency values are invoice-line activity calculated from quantity and unit price in GBP. They do not establish accounting revenue, cost of goods, payment settlement, tax treatment, or margin. Present purchases and return activity separately and use the project’s exact definition when discussing net value.

**Why are customer and revenue denominators different?** A transaction can be valid monetary activity without a known customer ID. It can inform the monetary trend and still be unsuitable for customer repeat behavior, acquisition cohorts or RFM. Report the scope of each view and the missing-ID coverage before generalizing about customers.

**Why count invoices for frequency?** Counting invoice lines would reward larger baskets with artificially high frequency. Count distinct qualifying purchase invoices for the customer, and define the recency date once for the entire comparison.

**What does a cohort mean?** The grouping starts at each customer’s first observed qualifying purchase month. Earlier purchases before the dataset may exist, so it cannot establish the actual first purchase. Use age in whole calendar months and treat unobservable future months as unavailable.

**What did you do about duplicate-looking lines?** The workbook has no immutable invoice-line identifier. Exact repetitions may be data duplication or real separate lines. Show the impact of an explicit deduplication alternative and explain which rule the published report uses.

**How would you use the findings?** Match each recommendation to a decision and a follow-up metric. Investigate periods with elevated return value before changing product or customer policy. Test whether a customer grouping improves the targeting decision on subsequent data. Keep the evaluation period separate and measure incremental lift in a controlled follow-up.

## Numbers to explain

- **£19,445,553.14 net value:** subtract £1,527,041.43 of returns from £20,972,594.57 of purchase sales. The totals reflect the stated line classifications and all dates available.
- **£431,716.87 deduplication sensitivity:** removing the excess exact-match lines under an alternative definition lowers net by that amount. The sensitivity demonstrates why the duplicate policy needs to be explicit.
- **15.4% of gross value with no customer ID:** this activity stays in the aggregate financial scope and outside customer segmentation.
- **337 of 955 first-cohort purchasers returned at month one:** a measured historical cohort result under the project’s observed-purchase definition.

## Evidence to show in a screen share

1. Open the reconciliation output and explain the line classification and coverage.
2. Walk through one monthly revenue or returns result from the PostgreSQL aggregate to the Excel report.
3. Explain why the last month is an incomplete observation and why cohort counts depend on available follow-up.
4. Show a customer segmentation rule and state the dates and population it applies to.
5. Describe the independent checks that actually passed. Distinguish a deterministic arithmetic check from validation of a business intervention.

The portfolio owner chose the project direction, approved the public scope and requested validation. AI assistance contributed to code, analysis and documentation. When presenting the project, describe any interpretation or engineering decision in first person only to the extent that you personally made or reviewed it.
