#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
python_bin="${PYTHON_BIN:-python3}"
"$python_bin" -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python prepare.py
.venv/bin/dbt build --profiles-dir . --exclude tag:archive dbt_fixture_controls dbt_reconciliation
.venv/bin/python export_report.py
cd reports
npm install
npm run sources
npm run build
test -s build/index.html
