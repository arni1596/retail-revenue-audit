from pathlib import Path
import argparse
import csv
import shutil

base = Path(__file__).resolve().parent
parser = argparse.ArgumentParser()
parser.add_argument("--drop-month", action="store_true")
args = parser.parse_args()
seeds = base / "seeds"
seeds.mkdir(exist_ok=True)
src = base.parent / "outputs"
for name in ("monthly_revenue.csv", "reconciliation.csv"):
    shutil.copyfile(src / name, seeds / name)
if args.drop_month:
    path = seeds / "monthly_revenue.csv"
    with path.open(newline="") as f:
        rows = list(csv.reader(f))
    with path.open("w", newline="") as f:
        csv.writer(f).writerows(rows[:-1])
