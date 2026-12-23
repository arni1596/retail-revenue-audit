"""Load messy invoice lines into the published SQL and check the classifications."""

from contextlib import contextmanager
import csv
from decimal import Decimal
import os
from pathlib import Path
import shutil
import socket
import subprocess
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parent.parent
FIXTURE = Path(__file__).resolve().parent / "fixtures" / "ugly_lines.csv"

# source_row, line_type, amount, invoice_at
# 2 and 3 are exact duplicate sales. 4 is a return. 5 has a null timestamp.
# 6 carries a +01 offset. 7 has no customer id. 8 has a blank invoice.
# 9 has zero quantity. 10 has a negative price. 11 is a positive C invoice.
# 12 has a negative quantity and a negative price; the price rule wins.
EXPECTED_LINES = [
    ("2", "sale", Decimal("15.3000"), "2009-12-01 08:26:00"),
    ("3", "sale", Decimal("15.3000"), "2009-12-01 08:26:00"),
    ("4", "return", Decimal("-27.5000"), "2009-12-01 09:41:00"),
    ("5", "missing_invoice_or_date", Decimal("25.5000"), ""),
    ("6", "sale", Decimal("30.6000"), "2010-01-15 10:00:00"),
    ("7", "sale", Decimal("15.0000"), "2010-01-15 11:15:00"),
    ("8", "missing_invoice_or_date", Decimal("2.5500"), "2010-02-01 12:00:00"),
    ("9", "zero_or_missing_quantity", Decimal("0.0000"), "2010-02-02 13:00:00"),
    ("10", "nonpositive_or_missing_price", Decimal("-1.0000"), "2010-02-03 14:00:00"),
    ("11", "positive_cancellation", Decimal("7.6500"), "2010-02-04 15:00:00"),
    ("12", "nonpositive_or_missing_price", Decimal("10.0000"), "2010-02-05 16:00:00"),
]


def postgres_bin():
    candidates = []
    if os.environ.get("PSQL"):
        candidates.append(Path(os.environ["PSQL"]))
    found = shutil.which("psql")
    if found:
        candidates.append(Path(found))
    candidates.extend(sorted(Path("/usr/lib/postgresql").glob("*/bin/psql")))
    for path in candidates:
        if path.is_file() and path.with_name("initdb" + path.suffix).is_file() and path.with_name("pg_ctl" + path.suffix).is_file():
            return path.resolve()
    raise RuntimeError("PostgreSQL bin with psql, initdb, and pg_ctl was not found")


def quoted(path):
    return "'" + path.resolve().as_posix().replace("'", "''") + "'"


def run(args, label):
    completed = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if completed.returncode:
        raise RuntimeError(f"{label} failed: {completed.stderr.strip() or completed.stdout.strip()}")
    return completed.stdout


@contextmanager
def local_cluster(psql):
    initdb = psql.with_name("initdb" + psql.suffix)
    ctl = psql.with_name("pg_ctl" + psql.suffix)
    with TemporaryDirectory(prefix="ugly-retail-") as directory:
        scratch = Path(directory)
        db = scratch / "pgdata"
        log = scratch / "postgresql.log"
        run(
            [str(initdb), "-D", str(db), "--auth=trust", "--username=retail_local", "--encoding=UTF8", "--no-locale"],
            "initdb",
        )
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            port = listener.getsockname()[1]
        options = f"-h 127.0.0.1 -p {port}"
        if os.name != "nt":
            # Avoid the system socket directory on a restricted CI runner.
            options += f" -k {scratch}"
        launch_log = scratch / "pg_ctl.log"
        with launch_log.open("wb") as stream:
            started = subprocess.run(
                [str(ctl), "-D", str(db), "-l", str(log), "-w", "start", "-o", options],
                stdout=stream, stderr=subprocess.STDOUT, timeout=70,
            )
        if started.returncode:
            report = log if log.exists() else launch_log
            raise RuntimeError("PostgreSQL startup failed: " + report.read_text(encoding="utf-8", errors="replace"))
        try:
            yield f"host=127.0.0.1 port={port} user=retail_local dbname=postgres connect_timeout=5", scratch
        finally:
            if (db / "postmaster.pid").exists():
                run([str(ctl), "-D", str(db), "-w", "-m", "fast", "stop"], "PostgreSQL shutdown")


def read_csv(path):
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.reader(handle))


class UglyLineTests(unittest.TestCase):
    def test_messy_invoice_lines_follow_published_rules(self):
        psql = postgres_bin()
        with local_cluster(psql) as (dsn, scratch):
            data = scratch / "ugly_lines.csv"
            shutil.copyfile(FIXTURE, data)
            lines = scratch / "lines.csv"
            recon = scratch / "recon.csv"
            months = scratch / "months.csv"
            rfm = scratch / "rfm.csv"
            failed = scratch / "failed.csv"
            sql = scratch / "load.sql"
            sql.write_text("\n".join([
                "BEGIN;",
                "SET client_encoding = 'UTF8';",
                "SET datestyle='ISO, YMD';",
                "SET TimeZone='UTC';",
                (ROOT / "sql/schema.sql").read_text(encoding="utf-8"),
                f"\\copy raw_retail FROM {quoted(data)} WITH (FORMAT CSV)",
                (ROOT / "sql/analysis.sql").read_text(encoding="utf-8"),
                "COMMIT;",
                f"\\copy (SELECT source_row, line_type, amount, coalesce(invoice_at::text, '') FROM retail_lines ORDER BY source_row) TO {quoted(lines)} WITH (FORMAT CSV)",
                f"\\copy (SELECT source_rows, sale_rows, return_rows, excluded_rows, missing_customer_rows, unknown_buyer_sale_rows, sale_orders, gross_sales_gbp, returns_gbp, net_revenue_gbp, unknown_buyer_sales_gbp, duplicate_excess_rows, duplicate_gross_gbp, coalesce(duplicate_returns_gbp::text, ''), duplicate_net_gbp, dedup_net_revenue_gbp, known_buyers, first_date, last_date FROM reconciliation) TO {quoted(recon)} WITH (FORMAT CSV)",
                f"\\copy (SELECT month, gross_sales_gbp, returns_gbp, net_revenue_gbp, partial_month::text FROM monthly_revenue ORDER BY month) TO {quoted(months)} WITH (FORMAT CSV)",
                f"\\copy (SELECT segment, customers, avg_recency_days, avg_purchase_frequency, gross_sales_gbp FROM rfm_segments ORDER BY segment) TO {quoted(rfm)} WITH (FORMAT CSV)",
                f"\\copy (SELECT test FROM validation WHERE passed IS NOT TRUE ORDER BY test) TO {quoted(failed)} WITH (FORMAT CSV)",
            ]) + "\n", encoding="utf-8")
            run([str(psql), "-Xq", "--no-password", "-v", "ON_ERROR_STOP=1", "-d", dsn, "-f", str(sql)], "ugly line load")

            actual = [
                (row, line_type, Decimal(amount), invoice_at)
                for row, line_type, amount, invoice_at in read_csv(lines)
            ]
            self.assertEqual(actual, EXPECTED_LINES)

            summary, = read_csv(recon)
            self.assertEqual(summary, [
                "11", "4", "1", "6", "2", "1", "3",
                "76.20", "27.50", "48.70", "15.00",
                "1", "15.30", "", "15.30", "33.40",
                "2", "2009-12-01", "2010-02-05",
            ])
            self.assertEqual(read_csv(months), [
                ["2009-12-01", "30.60", "27.50", "3.10", "false"],
                ["2010-01-01", "45.60", "0.00", "45.60", "false"],
            ])
            self.assertEqual(read_csv(rfm), [
                ["High-value recent", "1", "22.00", "1.00", "30.60"],
                ["One-time buyers", "1", "67.00", "1.00", "30.60"],
            ])
            self.assertEqual(read_csv(failed), [["UCI row count 1,067,371"]])


if __name__ == "__main__":
    unittest.main()
