"""Export the tested monthly model, not the version-specific database file."""
from pathlib import Path
import duckdb

base = Path(__file__).resolve().parent
with duckdb.connect(str(base / "warehouse.duckdb"), read_only=True) as con:
    destination = base / "reports/sources/warehouse/monthly.csv"
    con.execute("COPY (SELECT * FROM monthly ORDER BY month) TO ? (HEADER, DELIMITER ',')", [str(destination)])
