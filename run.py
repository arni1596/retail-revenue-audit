"""Rebuild Online Retail II aggregates from UCI's verified archive using PostgreSQL."""
from argparse import ArgumentParser
from contextlib import contextmanager
import csv
from datetime import datetime, timedelta
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
from tempfile import TemporaryDirectory
from urllib.request import urlopen
from xml.etree.ElementTree import iterparse, fromstring
from zipfile import ZipFile
from report import render

ROOT = Path(__file__).resolve().parent
SOURCE = "https://archive.ics.uci.edu/static/public/502/online+retail+ii.zip"
SOURCE_SHA256 = "572e36277c2390fbfde10664750731e0a86f55e33470d91919085f0408e67bfb"
NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
EPOCH = datetime(1899, 12, 30)
COLUMNS = tuple("ABCDEFGH")
HEADER = ("Invoice", "StockCode", "Description", "Quantity", "InvoiceDate", "Price", "Customer ID", "Country")
EXPORTS = {
    "reconciliation": "source_rows",
    "monthly_revenue": "month",
    "country_revenue": "net_revenue_gbp DESC, country",
    "cohorts": "cohort_month, age_month",
    "rfm_segments": "gross_sales_gbp DESC, segment",
    "line_audit": "source_sheet, line_type",
    "validation": "test",
}


def source_rows(book, number, strings):
    with book.open(f"xl/worksheets/sheet{number}.xml") as stream:
        parser = iterparse(stream, events=("start", "end"))
        _, root = next(parser)
        for event, row in parser:
            if event != "end" or row.tag != NS + "row":
                continue
            values = {}
            for cell in row:
                value = cell.findtext(NS + "v")
                if value is not None:
                    values[cell.attrib["r"][0]] = strings[int(value)] if cell.get("t") == "s" else value
            index = int(row.get("r"))
            if index == 1:
                if tuple(values.get(c) for c in COLUMNS) != HEADER:
                    raise ValueError(f"Unexpected sheet {number} column names.")
            elif values:
                values_list = [values.get(col, "") for col in COLUMNS]
                if values_list[4]:
                    seconds = round(float(values_list[4]) * 86400)
                    values_list[4] = (EPOCH + timedelta(seconds=seconds)).isoformat(sep=" ")
                yield (number, index, *values_list)
            row.clear()
            root.clear()


def load_archive(source, csv_path):
    digest = sha256(source.read_bytes()).hexdigest()
    if digest != SOURCE_SHA256:
        raise ValueError("Input archive SHA-256 does not match the reviewed UCI source.")
    with ZipFile(source) as outer, ZipFile(BytesIO(outer.read("online_retail_II.xlsx"))) as book:
        shared = fromstring(book.read("xl/sharedStrings.xml"))
        strings = ["".join(text.text or "" for text in entry.iter(NS + "t")) for entry in shared]
        with csv_path.open("w", encoding="utf-8", newline="") as output:
            writer = csv.writer(output)
            for number in (1, 2):
                count = 0
                for line in source_rows(book, number, strings):
                    writer.writerow(line)
                    count += 1
                print(f"Loaded sheet {number}: {count:,} transaction lines.", flush=True)


# PostgreSQL launcher adapted from this portfolio's GTM Intelligence runner.
def call(args, label, quiet=False):
    completed = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if completed.returncode:
        raise RuntimeError(f"{label} failed: {completed.stderr.strip() or completed.stdout.strip()}")
    if not quiet and completed.stdout.strip():
        print(completed.stdout.strip())
    return completed.stdout


@contextmanager
def local_postgres(psql, staging):
    """Start a disposable PostgreSQL cluster bound solely to loopback."""
    suffix = psql.suffix
    initdb = psql.with_name(f"initdb{suffix}")
    ctl = psql.with_name(f"pg_ctl{suffix}")
    db = staging / "pgdata"
    log = staging / "postgresql.log"
    call(
        [str(initdb), "-D", str(db), "--auth=trust", "--username=retail_local", "--encoding=UTF8", "--no-locale"],
        "initdb", quiet=True,
    )
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    try:
        launch_log = staging / "pg_ctl.log"
        with launch_log.open("wb") as stream:
            started = subprocess.run(
                [str(ctl), "-D", str(db), "-l", str(log), "-w", "start", "-o", f"-h 127.0.0.1 -p {port}"],
                stdout=stream, stderr=subprocess.STDOUT, timeout=70,
            )
        if started.returncode:
            raise RuntimeError("PostgreSQL startup failed: " + launch_log.read_text(encoding="utf-8", errors="replace"))
        yield f"host=127.0.0.1 port={port} user=retail_local dbname=postgres connect_timeout=5"
    finally:
        if (db / "postmaster.pid").exists():
            call([str(ctl), "-D", str(db), "-w", "-m", "fast", "stop"], "PostgreSQL shutdown", quiet=True)


def quoted_path(path):
    return "'" + path.resolve().as_posix().replace("'", "''") + "'"


def analyze(psql, dsn, scratch, data, exports):
    lines = ["BEGIN;", "SET client_encoding = 'UTF8';", "SET datestyle='ISO, YMD';",
             (ROOT / "sql/schema.sql").read_text(encoding="utf-8"),
             f"\\copy raw_retail FROM {quoted_path(data)} WITH (FORMAT CSV)",
             (ROOT / "sql/analysis.sql").read_text(encoding="utf-8")]
    lines.extend(
        f"\\copy (SELECT * FROM {name} ORDER BY {order}) TO {quoted_path(exports / (name+'.csv'))} WITH (FORMAT CSV, HEADER)"
        for name, order in EXPORTS.items()
    )
    lines.append("COMMIT;")
    file = scratch / "report.sql"
    file.write_text("\n".join(lines), encoding="utf-8")
    version = call([str(psql), "-XAt", "--no-password", "-d", dsn, "-c", "SHOW server_version"], "PostgreSQL version", True).strip()
    call([str(psql), "-Xq", "--no-password", "-v", "ON_ERROR_STOP=1", "-d", dsn, "-f", str(file)], "PostgreSQL reports")
    return version


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--psql", default=shutil.which("psql"))
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--local", action="store_true", help="Use a disposable local PostgreSQL cluster")
    target.add_argument("--dsn", help="PostgreSQL connection; only temporary objects are created")
    parser.add_argument("--source-zip", type=Path, help="Use the reviewed archive already downloaded")
    parser.add_argument("--output", type=Path, default=ROOT / "outputs")
    args = parser.parse_args()
    if not args.psql or not Path(args.psql).is_file():
        parser.error("provide --psql or put PostgreSQL bin on PATH")
    psql = Path(args.psql).resolve()
    with TemporaryDirectory(prefix="uci-retail-") as directory:
        scratch = Path(directory)
        data = scratch / "raw.csv"
        exports = scratch / "public"
        exports.mkdir()
        source = args.source_zip
        if source is None:
            source = scratch / "source.zip"
            print("Downloading original UCI archive...", flush=True)
            with urlopen(SOURCE, timeout=120) as response, source.open("wb") as handle:
                shutil.copyfileobj(response, handle)
        load_archive(source, data)
        if args.local:
            with local_postgres(psql, scratch) as dsn:
                version = analyze(psql, dsn, scratch, data, exports)
        else:
            version = analyze(psql, args.dsn, scratch, data, exports)
        with (exports / "validation.csv").open(encoding="utf-8", newline="") as handle:
            errors = [r["test"] for r in csv.DictReader(handle) if r["passed"] != "t"]
        if errors:
            raise ValueError(f"Failed analytical checks: {errors}")
        render(exports)
        (exports / "provenance.json").write_text(json.dumps({
            "source": SOURCE, "source_sha256": SOURCE_SHA256,
            "data_credit": "Chen, D. (2012). Online Retail II [Dataset]. UCI Machine Learning Repository. https://doi.org/10.24432/C5CG6D",
            "license": "CC BY 4.0", "postgresql": version, "public_exports": "Aggregated transformations, no raw records or customer IDs."
        }, indent=2) + "\n", encoding="utf-8")
        args.output.mkdir(parents=True, exist_ok=True)
        for result in sorted(exports.iterdir()):
            shutil.copy2(result, args.output / result.name)
        print(f"Validated aggregate reports written to {args.output}.")


if __name__ == "__main__":
    main()


