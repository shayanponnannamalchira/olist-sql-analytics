"""Streamlit dashboard over the same SQL files that produce results/*.csv.

    streamlit run app.py
"""
import math
from statistics import NormalDist

import altair as alt
import pandas as pd
import streamlit as st

from run import ROOT, SQL, THRESHOLDS, connect, query_names, run_query, set_thresholds

BLUE, AMBER, MUTED, LINE = "#0b57a4", "#e08a00", "#53627a", "#dbe2ec"
REPO = "https://github.com/shayanponnannamalchira/olist-sql-analytics"
BEFORE, AFTER = "Surveyed before arrival", "Surveyed after arrival"


@st.cache_resource
def database():
    return connect(ROOT / "data")


@st.cache_data
def saved(name: str) -> pd.DataFrame:
    """A committed result. CI fails if these differ from a fresh run."""
    return pd.read_csv(ROOT / "results" / f"{name}.csv")


def run_filtered(con, names, states, first, last) -> list[pd.DataFrame]:
    """Run queries on part of the data: a temporary `delivered` table hides the full view for this cursor only."""
    cur = con.cursor()
    set_thresholds(cur)
    cur.execute("""CREATE TEMP TABLE delivered AS SELECT * FROM main.delivered
                   WHERE (len($states) = 0 OR customer_state IN (SELECT unnest($states)))
                     AND purchase_month BETWEEN CAST($first AS DATE) AND CAST($last AS DATE)""",
                {"states": list(states), "first": f"{first}-01", "last": f"{last}-01"})
    return [run_query(cur, name) for name in names]


@st.cache_data(max_entries=200)
def filtered(names: tuple, states: tuple, first: str, last: str) -> list[pd.DataFrame]:
    return run_filtered(database(), names, states, first, last)


def route_history(con, seller_state: str, customer_state: str, month: str) -> pd.DataFrame:
    sql = (SQL / "app" / "route_history.sql").read_text(encoding="utf-8")
    params = {"seller_state": seller_state, "customer_state": customer_state, "month": f"{month}-01"}
    return con.cursor().execute(sql, params).df()


@st.cache_data(max_entries=500)
def cached_history(seller_state: str, customer_state: str, month: str) -> pd.DataFrame:
    return route_history(database(), seller_state, customer_state, month)


@st.cache_data
def seller_states() -> list[str]:
    rows = database().cursor().execute("SELECT DISTINCT seller_state FROM sellers ORDER BY 1").fetchall()
    return [r[0] for r in rows]


@st.cache_data
def customer_states() -> list[str]:
    rows = database().cursor().execute("SELECT DISTINCT customer_state FROM customers ORDER BY 1").fetchall()
    return [r[0] for r in rows]


@st.cache_data
def late_score_sd() -> float:
    """Unrounded, so the planner gives the same answer as sql/20_ab_test_plan.sql."""
    return database().cursor().execute("SELECT stddev_samp(review_score) FROM delivered WHERE is_late").fetchall()[0][0]


def risk_score(history: pd.DataFrame, days_left: int) -> float:
    """Share of recent parcels on the route that took longer than the days this one has left."""
    return history.loc[history["transit_days"] > days_left, "parcels"].sum() / history["parcels"].sum()


def orders_per_group(effect: float, sd: float, power: float, alpha: float = 0.05) -> int:
    def z(p):
        return round(NormalDist().inv_cdf(p), 2)   # 1.96 and 0.84, as in sql/20_ab_test_plan.sql

    return math.ceil(2 * (z(1 - alpha / 2) + z(power)) ** 2 * sd**2 / effect**2)


def show(chart, height: int = 300) -> None:
    st.altair_chart(chart.properties(height=height).configure_view(strokeWidth=0)
                    .configure_axis(gridColor=LINE, domainColor=LINE, tickColor=LINE, labelColor=MUTED,
                                    titleColor=MUTED, titleFontWeight="normal")
                    .configure_legend(labelColor=MUTED, orient="top", title=None), width="stretch")


def survey_tab() -> None:
    st.subheader("Is the customer asked before the parcel arrives?")
    st.write("Late orders surveyed before arrival score lower than orders that were just as late but surveyed after. "
             "Pick states or months to see whether that holds there. The queries rerun on your selection.")
    months = [m for m in saved("11_late_by_month")["month"] if m >= "2017-01"]
    left, right = st.columns(2)
    states = left.multiselect("Customer states", customer_states(), placeholder="All states", key="states")
    first, last = right.select_slider("Purchase months", months, value=(months[0], months[-1]), key="months")
    timing, sources = filtered(("10_survey_timing", "18_low_review_sources"), tuple(sorted(states)), first, last)

    is_match = timing["lateness"].str.startswith("4")
    buckets, match = timing[~is_match], timing[is_match]
    before, after = int(buckets["surveyed_before"].sum()), int(buckets["surveyed_after"].sum())
    if before + after == 0:
        st.info("No reviewed late orders in this selection. Add states or widen the months.")
        return
    early = sources[sources["order_group"].str.startswith("3")]
    a, b, c = st.columns(3)
    a.metric("Surveyed too early", f"{100 * before / (before + after):.0f}%",
             help=f"{before:,} of {before + after:,} reviewed late orders")
    a.caption("Of late orders, before the parcel arrived")
    if len(match):
        m = match.iloc[0]
        b.metric("Score gap", f"{m['gap']:.2f} stars",
                 help="Surveyed before minus surveyed after, matched on exact days late")
        b.caption(f"At equal lateness, 95% CI {m['gap_ci_low']:.2f} to {m['gap_ci_high']:.2f}")
    else:
        b.metric("Score gap", "No result")
        b.caption(f"Too few orders: needs {THRESHOLDS['min_matched_reviews']} orders on each side for the same day late")
    if len(early):
        e = early.iloc[0]
        c.metric("Share of low reviews", f"{e['share_of_low_reviews_pct']:.0f}%")
        c.caption(f"1 and 2 stars, from the {e['share_of_orders_pct']:.1f}% of orders surveyed too early")

    long = pd.concat([
        pd.DataFrame({"Days late": buckets["lateness"].str.split(": ").str[1].str.replace(" days late", ""),
                      "Survey": label, "Average stars": buckets[score], "Orders": buckets[n]})
        for label, score, n in ((BEFORE, "score_before", "surveyed_before"), (AFTER, "score_after", "surveyed_after"))
    ]).dropna()
    if long.empty:
        st.info("Too few orders here to show average scores. Add states or widen the months.")
        return
    base = alt.Chart(long).encode(
        x=alt.X("Days late:N", sort=None, axis=alt.Axis(labelAngle=0)),
        xOffset=alt.XOffset("Survey:N", sort=[BEFORE, AFTER]),
        y=alt.Y("Average stars:Q", scale=alt.Scale(domain=[0, 5])),
        tooltip=["Days late", "Survey", alt.Tooltip("Average stars", format=".2f"), alt.Tooltip("Orders", format=",")])
    bars = base.mark_bar(cornerRadiusEnd=4, size=44).encode(
        color=alt.Color("Survey:N", scale=alt.Scale(domain=[BEFORE, AFTER], range=[BLUE, AMBER])))
    show(bars + base.mark_text(dy=-8, color="#13233a").encode(text=alt.Text("Average stars:Q", format=".2f")))
    st.caption("A missing bar means the group has no published average, for example because it holds one order. "
               "This is observational data: the gap is an association, and the A/B test tab plans how to prove it.")


def late_tab() -> None:
    st.subheader("When and where are orders late?")
    m = saved("11_late_by_month").query("month >= '2017-01'").rename(columns={"late_pct": "Late orders, %"})
    m["Month"] = pd.to_datetime(m["month"])
    peak = m["month"].isin(["2017-11", "2018-02", "2018-03"])
    m["Peak"] = peak
    st.write(f"Three months hold {m.loc[peak, 'share_of_all_late_pct'].sum():.0f}% of all late orders: "
             "November 2017, February 2018 and March 2018.")
    show(alt.Chart(m).mark_bar(cornerRadiusEnd=4, size=20).encode(
        x=alt.X("yearmonth(Month):O", title=None, axis=alt.Axis(format="%b %Y", labelAngle=-45, labelOverlap=False)),
        y="Late orders, %:Q",
        color=alt.Color("Peak:N", scale=alt.Scale(domain=[True, False], range=[AMBER, BLUE]), legend=None),
        tooltip=[alt.Tooltip("Month", format="%B %Y"), "Late orders, %",
                 alt.Tooltip("delivered_orders", title="Delivered orders", format=","),
                 alt.Tooltip("median_handling_days", title="Median seller handling, days"),
                 alt.Tooltip("p90_transit_days", title="Slowest 10% in transit, days or more")]))

    names = {"late_pct": "Late orders, %", "median_days_to_deliver": "Median days to deliver",
             "avg_review": "Average stars"}
    s = saved("03_delivery_by_state").rename(columns=names)
    measure = st.selectbox("Compare states by", list(names.values()), key="measure")
    show(alt.Chart(s).mark_bar(cornerRadiusEnd=4, size=14, color=BLUE).encode(
        y=alt.Y("state:N", sort="-x", title=None, axis=alt.Axis(labelOverlap=False)), x=f"{measure}:Q",
        tooltip=[alt.Tooltip("state", title="State"), *names.values(),
                 alt.Tooltip("delivered_orders", title="Delivered orders", format=",")]), height=24 * len(s))
    st.caption(f"States with at least {THRESHOLDS['min_state_orders']} delivered orders.")


def risk_tab() -> None:
    st.subheader("How risky is this parcel?")
    st.write("On the day a seller hands over a parcel, the score is the share of recent parcels on the same route that "
             "took longer than the days this one has left. It uses only deliveries finished before that month began.")
    sellers, customers = seller_states(), customer_states()
    months = [m for m in saved("11_late_by_month")["month"] if m >= "2017-04"]
    a, b, c = st.columns(3)
    origin = a.selectbox("Seller state", sellers, index=sellers.index("SP"), key="origin")
    destination = b.selectbox("Customer state", customers, index=customers.index("RJ"), key="destination")
    month = c.selectbox("Handover month", months, index=months.index("2018-03"), key="handover")
    days_left = st.slider("Days left until the promised date", 1, 60, 20, key="days_left")
    history = cached_history(origin, destination, month)
    n = int(history["parcels"].sum())
    if n < THRESHOLDS["min_route_history"]:
        st.info(f"Only {n} recent parcels on this route. A score needs at least {THRESHOLDS['min_route_history']}. "
                "Try a busier route, such as SP to RJ.")
        return
    score = risk_score(history, days_left)
    groups = saved("19_late_early_warning")
    group = groups[groups["lowest_score"] <= round(score, 3)].iloc[0]
    a, b, c = st.columns(3)
    a.metric("Risk score", f"{score:.2f}")
    a.caption(f"{round(score * n):,} of {n:,} recent parcels took longer than {days_left} days")
    b.metric("Risk group", f"{int(group['risk_group'])} of 10")
    b.caption("1 is the riskiest")
    c.metric("Late in that group", f"{group['late_pct']:.1f}%")
    c.caption("Measured on past orders")

    history["Outcome"] = (history["transit_days"] > days_left).map({True: "Too slow", False: "In time"})
    shown = history[history["transit_days"] <= 60]
    show(alt.Chart(shown).mark_bar(size=9).encode(
        x=alt.X("transit_days:Q", title="Days in transit", scale=alt.Scale(domain=[0, 60])),
        y=alt.Y("parcels:Q", title="Recent parcels"),
        color=alt.Color("Outcome:N", scale=alt.Scale(domain=["In time", "Too slow"], range=[BLUE, AMBER])),
        tooltip=[alt.Tooltip("transit_days", title="Days in transit"), alt.Tooltip("parcels", title="Parcels")]))
    hidden = n - int(shown["parcels"].sum())
    st.caption((f"{hidden} parcels over 60 days are counted but not drawn. " if hidden else "") +
               "The score ranks parcels; it is not an exact probability. The riskiest tenth holds "
               f"{groups.iloc[0]['share_of_late_pct']:.0f}% of late orders, and most parcels in it still arrive on time.")


def test_tab() -> None:
    st.subheader("How long would the A/B test take?")
    st.write("Half the late orders get the survey as today, half only after delivery. A smaller effect needs more orders.")
    plan = saved("20_ab_test_plan").iloc[0]
    left, right = st.columns(2)
    effect = left.slider("Smallest change worth finding, stars", 0.1, 1.0, 0.3, 0.05, key="effect")
    power = right.select_slider("Chance of finding it if it is real", [0.7, 0.8, 0.9, 0.95], 0.8,
                                format_func="{:.0%}".format, key="power")
    monthly, sd = plan["eligible_orders_per_month"], late_score_sd()
    n = orders_per_group(effect, sd, power)
    a, b, c = st.columns(3)
    a.metric("Orders per group", f"{n:,}")
    b.metric("Months needed", f"{2 * n / monthly:.1f}")
    c.metric("Eligible orders a month", f"{monthly:.0f}")
    curve = pd.DataFrame({"Effect": [e / 100 for e in range(10, 101, 5)]})
    curve["Months"] = [2 * orders_per_group(e, sd, power) / monthly for e in curve["Effect"]]
    base = alt.Chart(curve).encode(x=alt.X("Effect:Q", title="Smallest change worth finding, stars"),
                                   y=alt.Y("Months:Q", title="Months needed"),
                                   tooltip=["Effect", alt.Tooltip("Months", format=".1f")])
    here = base.transform_filter(alt.FieldRangePredicate("Effect", [effect - 0.01, effect + 0.01]))
    show(base.mark_line(color=BLUE, strokeWidth=2) + base.mark_circle(size=60, color=BLUE, opacity=1)
         + here.mark_circle(size=200, color=AMBER, opacity=1))
    st.caption(f"Two-sided test at 5%. Late-order scores have a standard deviation of {sd:.2f}.")


def sql_tab() -> None:
    st.subheader("Read the SQL behind every number")
    name = st.selectbox("Query", query_names(), index=query_names().index("10_survey_timing"),
                        format_func=lambda q: f"{q[:2]}  {q[3:].replace('_', ' ')}", key="query")
    result = saved(name)
    st.dataframe(result, hide_index=True, width="stretch")
    st.download_button("Download CSV", result.to_csv(index=False), f"{name}.csv", "text/csv")
    st.code((SQL / f"{name}.sql").read_text(encoding="utf-8"), language="sql")


def main() -> None:
    st.set_page_config(page_title="Olist reviews and deliveries", page_icon=":material/local_shipping:", layout="centered")
    st.title("Why do Olist customers leave bad reviews?")
    low = saved("18_low_review_sources").set_index("order_group").loc["3: late, surveyed before arrival"]
    st.markdown(f"Many are asked too soon. Late orders surveyed before the parcel arrived are "
                f"**{low['share_of_orders_pct']:.0f}% of reviewed deliveries but {low['share_of_low_reviews_pct']:.0f}% of all "
                f"1 and 2 star reviews**. Based on 99,000 orders from a Brazilian marketplace, 2016 to 2018. "
                f"[Code and report on GitHub]({REPO})")
    tabs = st.tabs(["Survey timing", "Late deliveries", "Parcel risk", "A/B test", "SQL"])
    for tab, draw in zip(tabs, (survey_tab, late_tab, risk_tab, test_tab, sql_tab)):
        with tab:
            draw()


if __name__ == "__main__":
    main()
