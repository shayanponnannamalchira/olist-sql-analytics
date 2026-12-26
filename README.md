# E-commerce analytics in SQL: Olist marketplace

[![tests](https://github.com/shayanponnannamalchira/olist-sql-analytics/actions/workflows/tests.yml/badge.svg)](https://github.com/shayanponnannamalchira/olist-sql-analytics/actions/workflows/tests.yml)

Why do customers of a Brazilian marketplace leave bad reviews, and what should it fix first? This project answers that
in SQL (DuckDB) over the public Olist dataset: about 99,000 orders in eight related tables, September 2016 to August
2018. There are 20 analysis queries, each tested on small hand-built data whose answers are worked out by hand.

**Main result: Olist often asks for a review before a late parcel has arrived.** 75% of reviewed late orders were
surveyed before delivery. They score 1.2 stars lower than orders that were just as late but surveyed after arrival
(95% CI 1.0 to 1.4). The gap holds in five stricter checks, including fixed customer state, fixed purchase
month and errors clustered by seller. These orders are 5% of deliveries but 29% of all 1 and 2 star reviews.

**[Live dashboard](https://olist-sql-analyticss.streamlit.app/)**, **[project report (PDF)](docs/Olist_Project_Report.pdf)** or the [interactive version](docs/index.html) (download and
open in a browser).

![Late orders by survey timing](results/figures/survey_timing.png)

## Dashboard

The [live dashboard](https://olist-sql-analyticss.streamlit.app/) runs these same SQL files. To open it on your own
computer, use `streamlit run app.py`.

- **Survey timing:** filter by state and month, and see whether the review gap holds there
- **Parcel risk:** pick a route and the days left, and get the early-warning score with the past deliveries behind it
- **A/B test:** set the smallest effect worth finding, and see how many orders and months the test needs
- **Late deliveries** and **SQL:** lateness by month and state, and every query next to its result

![Parcel risk tab of the dashboard](docs/dashboard.png)

## Recommendations

| # | Action | Evidence |
|---|---|---|
| 1 | Hold the review survey until the carrier confirms delivery, and A/B test it | 4,884 of 6,534 reviewed late orders were surveyed too early ([query](sql/10_survey_timing.sql)). Detecting a 0.3 star change needs about 427 orders per group, or 2.4 months ([plan](sql/20_ab_test_plan.sql)) |
| 2 | Warn customers when a risky parcel is handed to the carrier | A score built only from past deliveries puts 36% of late orders in its riskiest tenth, where 24.9% arrive late against 1.8% in the safest tenth ([query](sql/19_late_early_warning.sql)) |
| 3 | Plan carrier capacity ahead of peaks | November 2017, February 2018 and March 2018 hold 48% of all late orders. The slowest 10% of parcels took 22-28 days in transit, against 14-17 in most of 2017, while median seller handling stayed at 2-3 days ([query](sql/11_late_by_month.sql)) |
| 4 | Enforce the seller handover deadline | 9% of orders miss it; they are late 20.8% of the time, against 5.4% ([query](sql/12_seller_handover.sql)) |
| 5 | Do not simply shorten promised dates | In a backtest, promising 2.7 fewer days raised late orders from 6.9% to 11.0% ([query](sql/13_promise_backtest.sql)) |

## Findings

1. **Late orders get bad reviews, and seller quality does not explain it.** Orders on time or early average 4.2-4.3
   stars; orders 8+ days late average 1.7. A late order could simply come from a bad seller, so late and on-time orders
   were also compared within each of 304 sellers. The gap barely moves: -2.02 stars (95% CI -2.06 to -1.97) against
   -2.04 pooled.
2. **Part of that gap is about when the customer is asked.** Among orders late by the same number of days, those
   surveyed before arrival average 2.2 stars and those surveyed after average 3.4. Almost every order 8+ days late was
   surveyed before it arrived. The score follows when the review is written: customers surveyed early who answered only
   after the parcel came gave 3.6 stars, close to the 3.8 of those surveyed after arrival.
3. **Most lateness is not the seller's missed deadline.** 72% of late orders were handed to the carrier on time.
4. **Promised dates are padded, but the padding does work.** 79% of reviewed orders arrive a week or more early. A rule
   using only past deliveries on the same route (seller state to customer state) did not beat Olist's own estimates:
   at its 95th percentile it cut late orders from 6.9% to 6.4% but needed 1.6 more promised days on average.
5. **Lateness is regional.** In São Paulo state 4.5% of orders are late, with a 7-day median delivery. In Maranhão it
   is 17.4% and 19 days.
6. **Almost nobody comes back.** 3.0% of customers placed a second order, and only 2.2% did so on a different day.
   A late first order looks harmful at first (1.35% return within 180 days, against 1.85%), but within the same state
   and month the difference is -0.33 points with a 95% CI of -0.81 to 0.14, so there is no clear effect.
7. **Revenue is concentrated, and growth stopped.** The top 5% of 3,053 sellers make 53% of item revenue. Monthly GMV
   rose from 0.14 million BRL (January 2017) to 1.1 million (January 2018), then stayed near that level.

![Late deliveries by month](results/figures/late_by_month.png)

These are associations in observational data. The survey comparison matches on days late, but not on everything else
that may differ between the two groups, which is why recommendation 1 is an A/B test and not a promised gain.

## How it fits together

```mermaid
flowchart LR
    A[8 Parquet files] --> B[00_model.sql<br/>typed views, one row per order]
    B --> C[20 analysis queries]
    C --> D[results/*.csv]
    D --> E[charts and report]
    B --> F[Streamlit dashboard]
    C --> F
    T[hand-built test data] --> B
```

## Questions and queries

| File | Question | SQL used |
|---|---|---|
| [`00_model.sql`](sql/00_model.sql) | Typed views, one row per order, latest review per order | CTEs, `QUALIFY`, joins |
| [`01_data_quality.sql`](sql/01_data_quality.sql) | Keys, impossible timestamps, payment mismatches | `ANTI JOIN`, scalar subqueries |
| [`02_monthly_revenue.sql`](sql/02_monthly_revenue.sql) | GMV and month-on-month growth | `LAG` over a named window, gap-safe growth |
| [`03_delivery_by_state.sql`](sql/03_delivery_by_state.sql) | Late rate and delivery time by state | `median`, `HAVING` |
| [`04_lateness_vs_review.sql`](sql/04_lateness_vs_review.sql) | Review score by days late | `CASE` buckets |
| [`05_lateness_within_seller.sql`](sql/05_lateness_within_seller.sql) | Does the review gap survive within a seller? | `FILTER` aggregates, stratified mean with confidence interval |
| [`06_cohort_retention.sql`](sql/06_cohort_retention.sql) | Monthly cohorts, repeat purchase after 1-6 months | `date_diff`, cohort table |
| [`07_repeat_customers.sql`](sql/07_repeat_customers.sql) | Share of repeat customers and their revenue | person-level grain |
| [`08_seller_concentration.sql`](sql/08_seller_concentration.sql) | Revenue share of the top x% of sellers | `row_number`, window totals |
| [`09_category_performance.sql`](sql/09_category_performance.sql) | Top categories: revenue, late rate, reviews | multi-table joins |
| [`10_survey_timing.sql`](sql/10_survey_timing.sql) | Was the review requested before the parcel arrived? | matching on days late, confidence interval |
| [`11_late_by_month.sql`](sql/11_late_by_month.sql) | When were orders late, and which stage slowed? | window over aggregates, `quantile_cont` |
| [`12_seller_handover.sql`](sql/12_seller_handover.sql) | How much lateness starts with a missed seller deadline? | share-of-total windows |
| [`13_promise_backtest.sql`](sql/13_promise_backtest.sql) | Could promised dates be shorter? | 90-day range join without look-ahead, list quantiles |
| [`14_late_first_order_repeat.sql`](sql/14_late_first_order_repeat.sql) | Do customers return after a late first order? | `EXISTS`, equal follow-up time, matching on state and month |
| [`15_survey_by_day.sql`](sql/15_survey_by_day.sql) | From which day late does the survey come first? | conditional counts |
| [`16_survey_robustness.sql`](sql/16_survey_robustness.sql) | Does the survey gap survive stricter matching? | five matching designs, `SEMI JOIN`, cluster-robust errors |
| [`17_answer_timing.sql`](sql/17_answer_timing.sql) | Does the score follow when the review was sent or answered? | two-way breakdown |
| [`18_low_review_sources.sql`](sql/18_low_review_sources.sql) | Where do 1 and 2 star reviews come from? | shares over grouped windows |
| [`19_late_early_warning.sql`](sql/19_late_early_warning.sql) | Can a late order be spotted at handover? | time-safe scoring, `ntile`, running totals |
| [`20_ab_test_plan.sql`](sql/20_ab_test_plan.sql) | How long would the survey A/B test take? | power calculation |

Results of every query are in [`results/`](results/).

## Data quality

[`01_data_quality.sql`](sql/01_data_quality.sql) checks the data before anything else. No duplicate keys, no orphan
rows and no deliveries before purchase. Several issues are accepted, and each is handled in the model:

| Issue | Rows | Handling |
|---|---|---|
| Orders with no items | 775 | Mostly cancelled; excluded from revenue |
| "Delivered" with no delivery date | 8 | Excluded from delivery analysis |
| Handed to carrier before purchase | 166 | Excluded where the carrier date is used |
| Payment differs from items + freight by over 1 BRL | 249 | Revenue uses items + freight |
| Orders with several reviews | 555 | Latest review kept |
| Reviews that cover several orders | 802 | Joined on order, never on review |

Two choices that matter: `customer_id` is new on every order, so repeat behaviour uses `customer_unique_id`. Revenue
(GMV) is item price plus freight on orders that were not cancelled or unavailable.

## Run it

```bash
pip install -r requirements.txt
streamlit run app.py                # opens the dashboard
python run.py                       # runs every query, writes results/*.csv, prints the tables
python scripts/plot.py              # redraws the charts
python scripts/build_report.py      # rebuilds docs/index.html
pytest -q
```

The data ships in `data/` as Parquet (21 MB). To rebuild it from the original CSVs, download them from
[Kaggle](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) and run
`python scripts/prepare_data.py PATH/TO/CSVS`. Review text and the geolocation table are left out. The minimum group
sizes for the tables (for example, states with at least 500 orders) are set in `run.py`.

## Tests

The main test dataset has six orders, two sellers and five people, so every answer can be checked by hand: days late,
which review is kept, growth across a missing month, the within-seller gap, seller concentration. Queries that need
other shapes get their own small tables. One test puts a very slow delivery in the future and checks that the promise
backtest cannot see it.

The dashboard has its own tests: every control and every query page runs without an error, filters keep exactly the
chosen orders, and its unfiltered numbers equal the published results.

CI runs the linter and tests, then reruns every query on the full data and fails if the committed results or report
differ. The numbers in the report text are filled in from the query results, so they cannot go stale.

## Limitations

- The early-warning score ranks parcels well enough to pick whom to warn, but it is not a calibrated probability: it
  misses 64% of late orders outside the top tenth. Orders never delivered are not in the evaluation.
- The data is a sample released by Olist, not the full marketplace, and ends in August 2018.
- This copy has 100,000 review rows; the current Kaggle version has 99,224 after Olist removed some. Counts that
  involve reviews can differ slightly from analyses of the newer file.
- Review scores are only known for orders that were reviewed, and unhappy customers may be more likely to review.
- Values are in Brazilian reais and not adjusted for inflation.

## Licence

Code: MIT. Data in `data/`: a subset of the Olist dataset, CC BY-NC-SA 4.0 (see [`data/SOURCE.md`](data/SOURCE.md)).
