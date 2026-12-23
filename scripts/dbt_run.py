"""Load reviewed UCI records and run DuckDB/dbt under the active environment."""
import argparse
import csv
from decimal import Decimal
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from urllib.request import urlretrieve

import duckdb

ROOT = Path(__file__).resolve().parents[1]
ANALYTICS = ROOT / "analytics"
sys.path.insert(0, str(ROOT))
from run import SOURCE, load_archive

FIXTURE = [
    (1, 1, 'A', 'SKU', 'Item', 2, '2010-01-02', 5, 'buyer', 'UK'),
    (1, 2, 'A', 'SKU', 'Item', 2, '2010-01-02', 5, 'buyer', 'UK'),
    (1, 3, 'C1', 'SKU', 'Item', -1, '2010-01-03', 5, 'buyer', 'UK'),
    (1, 4, 'C2', 'SKU', 'Item', 1, '2010-01-03', 5, 'buyer', 'UK'),
    (1, 5, 'B', 'SKU', 'Item', 1, '2010-01-04', 3, '', 'UK'),
    (1, 6, '', 'SKU', 'Item', 1, '2010-01-04', 3, 'buyer', 'UK'),
]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group()
    source.add_argument('--fixture', action='store_true')
    source.add_argument('--source-zip', type=Path)
    args = parser.parse_args()
    schema = (ROOT / 'sql/schema.sql').read_text().replace(
        'CREATE TEMP TABLE', 'CREATE OR REPLACE TABLE'
    )
    with tempfile.TemporaryDirectory() as staging:
        path = Path(staging) / 'retail.csv'
        if args.fixture:
            with path.open('w', newline='', encoding='utf-8') as csv_file:
                csv.writer(csv_file).writerows(FIXTURE)
        else:
            archive = args.source_zip
            if archive is None:
                archive = Path(staging) / 'retail.zip'
                urlretrieve(SOURCE, archive)
            load_archive(archive, path)
        with duckdb.connect(str(ANALYTICS / 'source-audit.duckdb')) as conn:
            conn.execute(schema)
            conn.execute('COPY raw_retail FROM ? (HEADER false)', [str(path)])
    # dbt parses the existing report's seed references before selecting models.
    subprocess.run([sys.executable, 'prepare.py'], cwd=ANALYTICS, check=True)
    dbt = Path(sys.executable).with_name('dbt.exe' if sys.platform == 'win32' else 'dbt')
    subprocess.run([str(dbt), 'build', '--profiles-dir', '.', '--target', 'source_audit', '--select', 'tag:archive', '--vars',
                    json.dumps({'fixture': args.fixture})], cwd=ANALYTICS, check=True)
    with duckdb.connect(str(ANALYTICS / 'source-audit.duckdb')) as conn:
        cursor = conn.execute('select * from mart_reconciliation')
        result = dict(zip((column[0] for column in cursor.description), cursor.fetchone()))
        print(result)
        if not args.fixture:
            compare = {
                "source_rows": "source_rows", "sale_rows": "sale_rows",
                "return_rows": "return_rows", "excluded_rows": "excluded_rows",
                "gross_sales_gbp": "gross_sales_gbp", "returns_gbp": "returns_gbp",
                "net_gbp": "net_revenue_gbp", "collapsed_net_gbp": "dedup_net_revenue_gbp",
            }
            with (ROOT / 'outputs/reconciliation.csv').open(newline='', encoding='utf-8') as report:
                baseline = next(csv.DictReader(report))
            differences = {
                name: (result[name], baseline[reference])
                for name, reference in compare.items()
                if result[name] != Decimal(baseline[reference])
            }
            if differences:
                raise ValueError(f'Published PostgreSQL totals differ: {differences}')
            print('Eight DuckDB reconciliation measures agree with the published PostgreSQL output.')
            conn.execute("copy (select * from mart_monthly_revenue order by month) to ? (header true)", [str(ROOT / "outputs/dbt_monthly_revenue.csv")])


if __name__ == '__main__':
    main()
