"""Each query is run on a tiny hand-built dataset whose answers are worked out by hand in the comments."""
import sys
from pathlib import Path

import duckdb
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from run import connect, query_names, run_query, set_thresholds

SMALL = {"min_month_orders": 1, "min_state_orders": 1, "min_seller_orders": 1, "min_cohort_customers": 1,
         "min_matched_reviews": 1, "min_route_history": 1}


def _orders():
    # (order_id, customer_id, status, purchased, delivered, estimated); each is shipped one day after purchase
    return [
        ("o1", "c1", "delivered", "2017-01-10 10:00:00", "2017-01-15 10:00:00", "2017-01-20 00:00:00"),  # 5 days early
        ("o2", "c2", "delivered", "2017-01-12 10:00:00", "2017-01-25 10:00:00", "2017-01-20 00:00:00"),  # 5 days late
        ("o3", "c3", "delivered", "2017-02-05 10:00:00", "2017-02-09 10:00:00", "2017-02-10 00:00:00"),  # 1 day early
        ("o4", "c4", "delivered", "2017-02-07 10:00:00", "2017-02-20 10:00:00", "2017-02-11 00:00:00"),  # 9 days late
        ("o5", "c5", "canceled",  "2017-02-08 10:00:00", None, "2017-02-20 00:00:00"),
        ("o6", "c6", "delivered", "2017-04-01 10:00:00", "2017-04-05 10:00:00", "2017-04-10 00:00:00"),  # April: gap
    ]


@pytest.fixture(scope="module")
def con(tmp_path_factory):
    d = tmp_path_factory.mktemp("data")
    db = duckdb.connect()

    def write(name, cols, rows):
        df = pd.DataFrame(rows, columns=cols)
        db.register("t", df)
        db.execute(f"COPY t TO '{(d / f'{name}.parquet').as_posix()}' (FORMAT parquet)")
        db.unregister("t")

    write("orders", ["order_id", "customer_id", "order_status", "order_purchase_timestamp",
                     "order_delivered_customer_date", "order_estimated_delivery_date"],
          _orders())
    db.execute(f"""COPY (SELECT order_id, customer_id, order_status, order_purchase_timestamp,
                               NULL::VARCHAR AS order_approved_at,
                               CAST(order_purchase_timestamp::TIMESTAMP + INTERVAL 1 DAY AS VARCHAR)
                                   AS order_delivered_carrier_date,
                               order_delivered_customer_date, order_estimated_delivery_date
                        FROM read_parquet('{(d / 'orders.parquet').as_posix()}'))
                   TO '{(d / 'orders2.parquet').as_posix()}' (FORMAT parquet)""")
    (d / "orders2.parquet").replace(d / "orders.parquet")
    # c1 and c6 are the same person (u1): a repeat customer whose second order is 3 months later
    write("customers", ["customer_id", "customer_unique_id", "customer_zip_code_prefix", "customer_city", "customer_state"],
          [("c1", "u1", "1", "x", "SP"), ("c2", "u2", "1", "x", "SP"), ("c3", "u3", "1", "x", "RJ"),
           ("c4", "u4", "1", "x", "RJ"), ("c5", "u5", "1", "x", "RJ"), ("c6", "u1", "1", "x", "SP")])
    # every item is handed over before its deadline except o2 (deadline 13 Jan 00:00, shipped 13 Jan 10:00)
    # seller s1 sells o1 (on time) and o2 (late); seller s2 sells o3 (on time) and o4 (late), plus o6
    write("order_items", ["order_id", "order_item_id", "product_id", "seller_id", "shipping_limit_date", "price",
                          "freight_value"],
          [("o1", 1, "p1", "s1", "2017-01-12", 100.0, 10.0), ("o2", 1, "p1", "s1", "2017-01-13", 50.0, 10.0),
           ("o3", 1, "p2", "s2", "2017-02-07", 200.0, 20.0), ("o4", 1, "p2", "s2", "2017-02-09", 100.0, 20.0),
           ("o6", 1, "p2", "s2", "2017-04-03", 30.0, 5.0), ("o6", 2, "p1", "s2", "2017-04-03", 20.0, 5.0)])
    write("payments", ["order_id", "payment_sequential", "payment_type", "payment_installments", "payment_value"],
          [("o1", 1, "credit_card", 1, 110.0), ("o2", 1, "boleto", 1, 60.0), ("o3", 1, "credit_card", 2, 220.0),
           ("o4", 1, "credit_card", 1, 120.0), ("o6", 1, "voucher", 1, 40.0)])   # o6 paid 40 vs 60 due
    # o4 is surveyed on 13 Feb, a week before it arrives; every other survey follows the delivery
    # o1 has two reviews: the later answer (score 5) must win over the earlier one (score 1)
    write("reviews", ["review_id", "order_id", "review_score", "review_creation_date", "review_answer_timestamp"],
          [("r1a", "o1", 1, "2017-01-16", "2017-01-16 09:00:00"), ("r1b", "o1", 5, "2017-01-17", "2017-01-17 09:00:00"),
           ("r2", "o2", 2, "2017-01-26", "2017-01-26 09:00:00"), ("r3", "o3", 4, "2017-02-10", "2017-02-10 09:00:00"),
           ("r4", "o4", 1, "2017-02-13", "2017-02-21 09:00:00"), ("r6", "o6", 5, "2017-04-06", "2017-04-06 09:00:00")])
    write("sellers", ["seller_id", "seller_zip_code_prefix", "seller_city", "seller_state"],
          [("s1", "1", "x", "SP"), ("s2", "1", "x", "SP")])
    write("products", ["product_id", "product_category_name", "product_photos_qty", "product_weight_g"],
          [("p1", "beleza_saude", 1, 100), ("p2", "esporte_lazer", 1, 100)])
    write("category_translation", ["product_category_name", "product_category_name_english"],
          [("beleza_saude", "health_beauty"), ("esporte_lazer", "sports_leisure")])
    return connect(d, SMALL)


def test_every_query_runs(con):
    for name in query_names():
        run_query(con, name)


def test_lateness_and_latest_review(con):
    f = con.execute("SELECT order_id, days_late, is_late, review_score FROM delivered ORDER BY order_id").df()
    assert f["days_late"].tolist() == [-5, 5, -1, 9, -5]
    assert f["is_late"].tolist() == [False, True, False, True, False]
    assert f["review_score"].tolist() == [5, 2, 4, 1, 5]   # o1 keeps its later review


def test_data_quality_counts(con):
    dq = run_query(con, "01_data_quality").set_index("check_name")["failures"]
    assert dq["orders: no items"] == 1                       # o5
    assert dq["orders with more than one review"] == 1       # o1
    assert dq["payments differ from items + freight by more than 1 BRL"] == 1   # o6
    assert dq["orders: duplicate order_id"] == 0


def test_monthly_growth_is_null_across_a_gap(con):
    m = run_query(con, "02_monthly_revenue").set_index("month")
    # Jan: o1 110 + o2 60 = 170. Feb: o3 220 + o4 120 = 340 (o5 cancelled). Apr: o6 60.
    assert m.loc["2017-01", "gmv_brl"] == 170 and m.loc["2017-02", "gmv_brl"] == 340
    assert m.loc["2017-02", "gmv_growth_pct"] == 100.0
    assert pd.isna(m.loc["2017-04", "gmv_growth_pct"])       # March is missing: no growth figure


def test_lateness_buckets(con):
    b = run_query(con, "04_lateness_vs_review").set_index("lateness")
    assert b.loc["2: 0-6 days early", "orders"] == 3          # o1, o3, o6
    assert b.loc["4: 4-7 days late", "avg_review"] == 2.0     # o2
    assert b.loc["5: 8+ days late", "pct_1_or_2_stars"] == 100.0   # o4


def test_within_seller_gap(con):
    w = run_query(con, "05_lateness_within_seller").set_index("comparison")
    # single-seller orders: o1..o4 and o6 (two items, one seller). late: o2=2, o4=1 -> 1.5; on time: 5, 4, 5 -> 4.667
    assert w.loc["pooled (all single-seller orders)", "late_minus_ontime_review"] == round(1.5 - 14 / 3, 2)
    # s1: 2 - 5 = -3 (weight 1). s2: 1 - 4.5 = -3.5 (weight min(1, 2) = 1). Average -3.25.
    assert w.loc["within seller", "late_minus_ontime_review"] == -3.25
    assert w.loc["within seller", "sellers"] == 2


def test_repeat_customers(con):
    r = run_query(con, "07_repeat_customers").iloc[0]
    # people u1 (2 orders), u2, u3, u4 -> 1 of 4 repeat; u1 revenue 110 + 60 = 170 of 570
    assert r["customers"] == 4
    assert r["repeat_customer_pct"] == 25.0
    assert r["returned_another_day_pct"] == 25.0             # u1 ordered in January and in April
    assert r["repeat_revenue_pct"] == round(100 * 170 / 570, 2)


def test_seller_concentration(con):
    s = run_query(con, "08_seller_concentration").set_index("top_pct")
    # s2: 200 + 100 + 30 + 20 = 350, s1: 150. Top 1% of 2 sellers rounds up to 1 seller -> 350 / 500 = 70%
    assert s.loc[1, "revenue_share_pct"] == 70.0
    assert s.loc[50, "revenue_share_pct"] == 70.0


def test_cohorts_need_a_full_six_month_window(con):
    c = run_query(con, "06_cohort_retention")
    # data_end is April 2017, so no cohort has a full 6-month window yet
    assert c.empty


def test_survey_timing_buckets(con):
    t = run_query(con, "10_survey_timing").set_index("lateness")
    assert t.loc["2: 4-7 days late", "surveyed_after"] == 1    # o2
    assert t.loc["3: 8+ days late", "surveyed_before"] == 1    # o4
    assert t.loc["3: 8+ days late", "score_before"] == 1.0
    assert "4: matched on exact days late" not in t.index      # no day of lateness has both kinds of survey


def test_late_by_month(con):
    m = run_query(con, "11_late_by_month").set_index("month")
    assert m["late_pct"].to_dict() == {"2017-01": 50.0, "2017-02": 50.0, "2017-04": 0.0}
    assert m["share_of_all_late_pct"].tolist() == [50.0, 50.0, 0.0]
    assert m.loc["2017-01", "median_handling_days"] == 1
    assert m.loc["2017-01", "median_transit_days"] == 8        # o1: 4 days, o2: 12 days


def test_seller_handover(con):
    h = run_query(con, "12_seller_handover").set_index("seller_handover")
    assert h.loc["missed deadline", ["orders", "late_pct", "share_of_late_pct"]].tolist() == [1, 100.0, 50.0]   # o2
    assert h.loc["met deadline", ["orders", "late_pct", "share_of_late_pct"]].tolist() == [4, 25.0, 50.0]       # o4 late


# The queries below need shapes the six orders cannot give, so each runs on its own hand-made table.

def _bare(**tables):
    db = duckdb.connect()
    set_thresholds(db, {**SMALL, "min_matched_reviews": 2})
    for name, df in tables.items():
        db.register("t", df)
        db.execute(f"CREATE TABLE {name} AS SELECT * FROM t")
        db.unregister("t")
    return db


def test_survey_timing_matches_on_days_late():
    # 2 days late: before 1, 3 (mean 2), after 4, 4, 5, 3 (mean 4): gap -2, weight 2
    # 5 days late: before 1, 1, 2, 2 (mean 1.5), after 1, 4 (mean 2.5): gap -1, weight 2
    # 9 days late: only surveyed before, so it cannot be matched
    rows = [(2, s, True) for s in (1, 3)] + [(2, s, False) for s in (4, 4, 5, 3)]
    rows += [(5, s, True) for s in (1, 1, 2, 2)] + [(5, s, False) for s in (1, 4)] + [(9, 1, True)] * 3
    df = pd.DataFrame(rows, columns=["days_late", "review_score", "surveyed_before_delivery"]).assign(is_late=True)
    t = run_query(_bare(delivered=df), "10_survey_timing").set_index("lateness")
    m = t.loc["4: matched on exact days late"]
    assert (m["surveyed_before"], m["surveyed_after"], m["gap"]) == (6, 6, -1.5)
    # variances: 2/2 + (2/3)/4 for day 2, (1/3)/4 + 4.5/2 for day 5; both weights are 2 of 4
    se = (0.25 * (1 + 1 / 6 + 1 / 12 + 2.25)) ** 0.5
    assert m["gap_ci_low"] == pytest.approx(-1.5 - 1.96 * se, abs=0.006)
    assert pd.isna(t.loc["3: 8+ days late", "gap"])


def test_promise_backtest_uses_only_past_deliveries():
    def order(bought, days, promised=20):
        b = pd.Timestamp(bought)
        return {"seller_id": "s", "customer_state": "RJ", "n_sellers": 1, "purchase_month": b.replace(day=1),
                "purchased_at": b, "delivered_at": b + pd.Timedelta(days=days), "promised_days": promised}

    # January: ten deliveries of 5 days each. The 30 January order takes 40 days, so on 1 February it is still
    # unknown and must not raise the promise. The February orders take 4 and 8 days.
    orders = [order("2017-01-02", 5)] * 10 + [order("2017-01-30", 40), order("2017-02-03", 4), order("2017-02-05", 8)]
    sellers = pd.DataFrame({"seller_id": ["s"], "seller_state": ["SP"]})
    r = run_query(_bare(delivered=pd.DataFrame(orders), sellers=sellers), "13_promise_backtest").set_index("rule")
    assert (r["orders"] == 2).all()                            # January has no history, so only February is scored
    assert r.loc["4: route P97", ["avg_promised_days", "late_pct"]].tolist() == [5.0, 50.0]
    assert r.loc["0: actual Olist promise", ["avg_promised_days", "late_pct"]].tolist() == [20.0, 0.0]


def test_repeat_after_a_late_first_order():
    # (person, order, purchased, delivered, late)
    rows = [("a", "a1", "2017-01-01", "2017-01-10", True), ("b", "b1", "2017-01-01", "2017-01-10", True),
            ("c", "c1", "2017-01-01", "2017-01-05", False), ("d", "d1", "2017-01-01", "2017-01-05", False),
            ("b", "b2", "2017-01-04", "2017-01-12", False),    # bought before the late parcel arrived: not a return
            ("c", "c2", "2017-03-01", "2017-03-05", False),    # returns within 180 days
            ("d", "d2", "2017-12-01", "2017-12-05", False),    # returns, but after 180 days
            ("e", "e1", "2017-11-01", "2017-11-05", False)]    # window runs past the end of the data: left out
    df = pd.DataFrame(rows, columns=["customer_unique_id", "order_id", "purchased_at", "delivered_at", "is_late"])
    df = df.assign(purchased_at=pd.to_datetime(df["purchased_at"]), delivered_at=pd.to_datetime(df["delivered_at"]),
                   order_status="delivered")
    df["purchase_month"] = df["purchased_at"].dt.to_period("M").dt.to_timestamp()
    r = run_query(_bare(delivered=df, order_facts=df), "14_late_first_order_repeat").iloc[0]
    assert (r["late_first_orders"], r["ontime_first_orders"]) == (2, 2)
    assert (r["repeat_after_late_pct"], r["repeat_after_ontime_pct"], r["diff_pp"]) == (0.0, 50.0, -50.0)
