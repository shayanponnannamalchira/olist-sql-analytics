"""Convert the Olist CSV files into compact Parquet files in data/.

    python scripts/prepare_data.py PATH/TO/olist_csv_folder

Download the CSVs from https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce first. The free-text review
comments and the geolocation table are left out: no query uses them, and they make up most of the size.
Writes data/*.parquet and data/SOURCE.md with the SHA-256 of every input file.
"""
import hashlib
import sys
from pathlib import Path

import duckdb

TABLES = {
    "orders": ("olist_orders_dataset.csv", "*"),
    "order_items": ("olist_order_items_dataset.csv", "*"),
    "payments": ("olist_order_payments_dataset.csv", "*"),
    "reviews": ("olist_order_reviews_dataset.csv",
                "review_id, order_id, review_score, review_creation_date, review_answer_timestamp"),
    "customers": ("olist_customers_dataset.csv", "*"),
    "sellers": ("olist_sellers_dataset.csv", "*"),
    "products": ("olist_products_dataset.csv",
                 "product_id, product_category_name, product_photos_qty, product_weight_g"),
    "category_translation": ("product_category_name_translation.csv", "*"),
}


def main(src: Path, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    lines = ["# Data source", "",
             "Brazilian E-Commerce Public Dataset by Olist, https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce",
             "Licence: CC BY-NC-SA 4.0. The Parquet files in this folder are a derived subset under the same licence.",
             "", "| Table | Source file | Rows | SHA-256 of source |", "|---|---|---|---|"]
    for table, (fname, cols) in TABLES.items():
        path = src / fname
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        rel = con.sql(f"SELECT {cols} FROM read_csv(?, header=true, quote='\"', escape='\"')", params=[str(path)])
        target = out / f"{table}.parquet"
        rel.write_parquet(str(target), compression="zstd")
        n = con.execute("SELECT count(*) FROM read_parquet(?)", [str(target)]).fetchall()[0][0]
        lines.append(f"| {table} | {fname} | {n:,} | `{digest[:16]}…` |")
        print(f"{table:22s} {n:>8,} rows  {target.stat().st_size / 1e6:5.1f} MB")
    (out / "SOURCE.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(Path(sys.argv[1]), Path(__file__).resolve().parents[1] / "data")
