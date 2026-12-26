"""The dashboard must agree with the tested queries, and every control must work without an error."""
import sys
from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import app
from run import connect, run_query


@pytest.fixture(scope="module")
def con():
    return connect(ROOT / "data")


@pytest.fixture
def page():
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()
    assert not at.exception
    return at


def metrics(at):
    return {m.label: m.value for m in at.metric}


def test_filter_keeps_only_the_selection_and_leaves_the_full_view_alone(con):
    everything = con.execute("SELECT count(*) FROM delivered").fetchall()
    part, = app.run_filtered(con, ["18_low_review_sources"], ["SP", "RJ"], "2018-01", "2018-03")
    expected = con.execute("""SELECT count(*) FROM delivered WHERE customer_state IN ('SP', 'RJ') AND review_score IS NOT NULL
                              AND purchased_at >= '2018-01-01' AND purchased_at < '2018-04-01'""").fetchall()[0][0]
    assert part["orders"].sum() == expected
    assert con.execute("SELECT count(*) FROM delivered").fetchall() == everything


def test_no_filter_equals_the_published_result(con):
    full, = app.run_filtered(con, ["10_survey_timing"], [], "2016-01", "2018-12")
    pd.testing.assert_frame_equal(full, run_query(con, "10_survey_timing"))


def test_risk_score_by_hand():
    history = pd.DataFrame({"transit_days": [2, 4, 6, 8], "parcels": [1, 1, 1, 1]})
    assert [app.risk_score(history, d) for d in (3, 7, 8)] == [0.75, 0.25, 0.0]   # exactly 8 days is in time


def test_route_history_ignores_later_deliveries(con):
    h = app.route_history(con, "SP", "RJ", "2018-03")
    seen = con.execute("""SELECT count(*) FROM delivered JOIN sellers USING (seller_id)
                          WHERE n_sellers = 1 AND seller_state = 'SP' AND customer_state = 'RJ'
                            AND shipped_at >= purchased_at AND shipped_at <= delivered_at
                            AND delivered_at >= '2017-12-01' AND delivered_at < '2018-03-01'""").fetchall()[0][0]
    assert h["parcels"].sum() == seen


def test_planner_matches_the_sql_plan():
    plan = app.saved("20_ab_test_plan")
    for row in plan.itertuples():
        assert app.orders_per_group(row.smallest_effect_stars, app.late_score_sd(), 0.8) == row.orders_per_group


def test_page_shows_the_headline_numbers(page):
    m = metrics(page)
    assert m["Surveyed too early"] == "75%"
    assert m["Score gap"] == "-1.17 stars"
    assert m["Risk score"] == "0.29"
    assert m["Orders per group"] == "427"


def test_controls(page):
    page.multiselect(key="states").set_value(["RR"]).run()          # tiny state: no matched comparison
    assert not page.exception
    assert metrics(page)["Score gap"] == "Too few orders"
    page.select_slider(key="months").set_value(("2017-01", "2017-01")).run()
    assert not page.exception and page.info                         # nothing late there: explains why
    page.selectbox(key="origin").set_value("AC").run()              # no route history
    assert not page.exception and "Risk score" not in metrics(page)
    page.selectbox(key="measure").set_value("Average stars").run()
    page.slider(key="effect").set_value(1.0).run()
    assert not page.exception


@pytest.mark.parametrize("name", app.query_names())
def test_every_query_can_be_opened(page, name):
    page.selectbox(key="query").set_value(name).run()
    assert not page.exception
