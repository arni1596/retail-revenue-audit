import csv
from decimal import Decimal
from pathlib import Path
import unittest
from xml.etree.ElementTree import parse, fromstring
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent.parent / "outputs"
NS = {"s": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}


def rows(report):
    with (ROOT / (report + ".csv")).open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


class AggregateTests(unittest.TestCase):
    def test_complete_source_and_reconciliation(self):
        summary, = rows("reconciliation")
        self.assertEqual(int(summary["source_rows"]), 1_067_371)
        self.assertEqual(sum(int(summary[k]) for k in ("sale_rows", "return_rows", "excluded_rows")), 1_067_371)
        self.assertLess(abs(Decimal(summary["gross_sales_gbp"]) - Decimal(summary["returns_gbp"]) -
                            Decimal(summary["net_revenue_gbp"])), Decimal("0.02"))
        self.assertEqual(Decimal(summary["net_revenue_gbp"]) - Decimal(summary["duplicate_net_gbp"]),
                         Decimal(summary["dedup_net_revenue_gbp"]))
        self.assertTrue(all(row["passed"] == "t" for row in rows("validation")))

    def test_cohort_grid_covers_every_observed_month_and_flags_partial_end(self):
        cohorts = rows("cohorts")
        months = sorted({row["cohort_month"] for row in cohorts})
        expected_scopes = {(cohort, month) for cohort in months for month in months if month >= cohort}
        actual_scopes = {(row["cohort_month"], row["activity_month"]) for row in cohorts}
        self.assertEqual(actual_scopes, expected_scopes)
        self.assertEqual(len(cohorts), len(expected_scopes))
        self.assertTrue(any(row["partial_month"] == "t" for row in cohorts))
        for row in cohorts:
            if row["age_month"] == "0":
                self.assertEqual(row["active_customers"], row["cohort_size"])
            self.assertLessEqual(int(row["active_customers"]), int(row["cohort_size"]))
            if row["partial_month"] == "t":
                self.assertEqual(row["activity_month"], "2011-12-01")

    def test_workbook_and_visuals(self):
        with ZipFile(ROOT / "revenue_customer_intelligence.xlsx") as book:
            self.assertIsNone(book.testzip())
            workbook = fromstring(book.read("xl/workbook.xml"))
            self.assertEqual(len(workbook.findall("s:sheets/s:sheet", NS)), 8)
            sheet = fromstring(book.read("xl/worksheets/sheet1.xml"))
            metrics = sheet.findall(".//s:c[s:f]", NS)
            expected, = rows("reconciliation")
            self.assertEqual(len(metrics), 10)
            self.assertEqual(metrics[3].findtext("s:v", namespaces=NS), expected["net_revenue_gbp"])
        for chart in ("monthly_revenue.svg", "cohort_retention.svg"):
            self.assertTrue(parse(ROOT / chart).getroot().tag.endswith("svg"))

    def test_public_files_have_no_customer_identifier_columns(self):
        for report in ("monthly_revenue", "cohorts", "rfm_segments", "country_revenue"):
            self.assertNotIn("customer_id", rows(report)[0])


if __name__ == "__main__":
    unittest.main()

