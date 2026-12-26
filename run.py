"""Run every query in sql/ against the Parquet data and save the results.

    python run.py                 # writes results/*.csv and prints each table
    python run.py --data PATH     # use another data folder (the tests use a tiny one)
"""
from __future__ import annotations

import argparse
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent
SQL = ROOT / "sql"

# Minimum group sizes, so that tiny groups do not produce noisy rates. The tests lower them.
THRESHOLDS = {
    "min_month_orders": 100,       # months at the edges of the export with a handful of orders are dropped
    "min_state_orders": 500,       # states in the delivery table
    "min_seller_orders": 5,        # late AND on-time orders a seller needs for the within-seller comparison
    "min_cohort_customers": 1000,  # cohorts in the retention table
    "min_matched_reviews": 20,     # reviews per group, per day of lateness, in the survey-timing comparison
    "min_stratum_reviews": 3,      # the same, per finer stratum, in the robustness checks
    "min_route_history": 50,       # recent deliveries a route needs before the backtest sets a promise
}


def set_thresholds(con: duckdb.DuckDBPyConnection, overrides: dict | None = None) -> None:
    for name, value in {**THRESHOLDS, **(overrides or {})}.items():
        con.execute(f"SET VARIABLE {name} = {int(value)}")


def connect(data: Path, thresholds: dict | None = None) -> duckdb.DuckDBPyConnection:
    """In-memory database with the views from sql/00_model.sql over the Parquet files in `data`."""
    con = duckdb.connect()
    set_thresholds(con, thresholds)
    model = (SQL / "00_model.sql").read_text(encoding="utf-8").replace("${DATA}", data.resolve().as_posix())
    con.execute(model)
    return con


def run_query(con: duckdb.DuckDBPyConnection, name: str):
    """Run sql/<name>.sql and return the result as a pandas DataFrame."""
    return con.execute((SQL / f"{name}.sql").read_text(encoding="utf-8")).df()


def query_names() -> list[str]:
    return sorted(p.stem for p in SQL.glob("*.sql") if p.stem != "00_model")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, default=ROOT / "data")
    ap.add_argument("--out", type=Path, default=ROOT / "results")
    args = ap.parse_args()
    args.out.mkdir(exist_ok=True)
    con = connect(args.data)
    for name in query_names():
        df = run_query(con, name)
        df.to_csv(args.out / f"{name}.csv", index=False, lineterminator="\n")
        print(f"\n== {name}\n{df.to_string(index=False)}")


if __name__ == "__main__":
    main()
