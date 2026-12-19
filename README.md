# E-commerce analytics in SQL: Olist marketplace

[![tests](https://github.com/shayanponnannamalchira/olist-sql-analytics/actions/workflows/tests.yml/badge.svg)](https://github.com/shayanponnannamalchira/olist-sql-analytics/actions/workflows/tests.yml)

The analysis is written in SQL (DuckDB) over the public Olist dataset: about 99,000 orders placed on a Brazilian
marketplace between September 2016 and August 2018, in eight related tables. Each question is one `.sql` file. Each
query is tested on a small hand-built dataset whose answers are worked out by hand.

## Findings

1. **Late deliveries drive bad reviews, and seller quality does not explain it.** 6.8% of delivered orders arrived
   after the promised date. Orders that arrived on time or early average 4.2-4.3 stars. Orders 8+ days late average 1.7 stars,
   and 80% of them get 1 or 2 stars. A late order could simply come from a bad seller, so the gap was also measured
   within each seller (304 sellers). The within-seller gap is -2.02 stars, against -2.04 pooled, so almost none of
   the gap comes from which sellers ship late.
2. **Promised dates are padded.** 79% of orders arrive a week or more before the estimate (median: 12 days early).
   Customers mostly judge the delivery against the promise, so a tighter estimate would turn some "early" orders
   into "late" ones. It should not be shortened without watching the late rate.
3. **Lateness is regional.** In São Paulo state 4.5% of orders are late, with a 7-day median delivery. In Maranhão
   it is 17.4% and 19 days, and the average review falls from 4.23 to 3.81.
4. **Almost nobody comes back.** Only 3.0% of customers ever placed a second order, and they bring 5.7% of revenue.
   No monthly cohort had more than 2.3% of customers buy again within six months. Growth came from new customers.
5. **Revenue is concentrated in few sellers.** The top 5% of the 3,053 sellers make 53% of item revenue; the top 20%
   make 83%.
6. **Growth flattened in 2018.** Monthly GMV rose from about 0.14 million BRL (January 2017) to about 1.1 million
   (January 2018), then stayed near that level until the data ends. November 2017 (Black Friday) is the largest month.

![Review score by lateness](results/figures/lateness_vs_review.png)

These are associations in observational data. The within-seller comparison removes one confounder (the seller),
not all of them: a late order may also be a large, heavy or remote one.

## Questions and queries

| File | Question | SQL used |
|---|---|---|
| [`00_model.sql`](sql/00_model.sql) | Typed views, one row per order, latest review per order | CTEs, `QUALIFY`, joins |
| [`01_data_quality.sql`](sql/01_data_quality.sql) | Keys, impossible timestamps, payment mismatches | `ANTI JOIN`, scalar subqueries |
| [`02_monthly_revenue.sql`](sql/02_monthly_revenue.sql) | GMV and month-on-month growth | `LAG` over a named window, gap-safe growth |
| [`03_delivery_by_state.sql`](sql/03_delivery_by_state.sql) | Late rate and delivery time by state | `median`, `HAVING` |
| [`04_lateness_vs_review.sql`](sql/04_lateness_vs_review.sql) | Review score by days late | `CASE` buckets |
| [`05_lateness_within_seller.sql`](sql/05_lateness_within_seller.sql) | Does the review gap survive within a seller? | `FILTER` aggregates, weighted average |
| [`06_cohort_retention.sql`](sql/06_cohort_retention.sql) | Monthly cohorts, repeat purchase after 1-6 months | `date_diff`, cohort table |
| [`07_repeat_customers.sql`](sql/07_repeat_customers.sql) | Share of repeat customers and their revenue | person-level grain |
| [`08_seller_concentration.sql`](sql/08_seller_concentration.sql) | Revenue share of the top x% of sellers | `row_number`, window totals |
| [`09_category_performance.sql`](sql/09_category_performance.sql) | Top categories: revenue, late rate, reviews | multi-table joins |

Results of every query are in [`results/`](results/).

## Data quality

[`01_data_quality.sql`](sql/01_data_quality.sql) checks the data before anything else. No duplicate keys, no orphan
rows and no deliveries before purchase. Several issues are accepted, and each is handled in the model:

| Issue | Rows | Handling |
|---|---|---|
| Orders with no items | 775 | Mostly cancelled; excluded from revenue |
| "Delivered" with no delivery date | 8 | Excluded from delivery analysis |
| Handed to carrier before purchase | 166 | Carrier date not used |
| Payment differs from items + freight by over 1 BRL | 249 | Revenue uses items + freight |
| Orders with several reviews | 555 | Latest review kept |

Two choices that matter: `customer_id` is new on every order, so repeat behaviour uses `customer_unique_id`. Revenue
(GMV) is item price plus freight on orders that were not cancelled or unavailable.

## Run it

```bash
pip install -r requirements.txt
python run.py            # runs every query, writes results/*.csv, prints the tables (about 2 seconds)
python scripts/plot.py   # redraws the charts
pytest -q
```

The data ships in `data/` as Parquet (21 MB). To rebuild it from the original CSVs, download them from
[Kaggle](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) and run
`python scripts/prepare_data.py PATH/TO/CSVS`. Review text and the geolocation table are left out. The minimum group
sizes for the tables (for example, states with at least 500 orders) are set in `run.py`.

## Tests

The tests build a dataset of six orders, two sellers and five people, where every answer can be checked by hand:
days late, which review is kept, the data-quality counts, growth across a missing month, the lateness buckets, the
within-seller gap, the repeat rate and seller concentration. Deliberately breaking a query (for example, keeping the
oldest review instead of the newest) makes them fail.

## Limitations

- The data is a sample released by Olist, not the full marketplace, and ends in August 2018.
- This copy has 100,000 review rows; the current Kaggle version has 99,224 after Olist removed some. Counts that
  involve reviews can differ slightly from analyses of the newer file.
- Review scores are only known for orders that were reviewed, and unhappy customers may be more likely to review.
- Values are in Brazilian reais and not adjusted for inflation.

## Licence

Code: MIT. Data in `data/`: a subset of the Olist dataset, CC BY-NC-SA 4.0 (see [`data/SOURCE.md`](data/SOURCE.md)).
