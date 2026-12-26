"""Build docs/index.html, the project report, from results/*.csv (run `python run.py` first).

Numbers in the report text are {{placeholders}} filled from the query results here, so the text cannot drift from the
data. An unknown or unused placeholder stops the build.
"""
import json
import re
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
BAD_MONTHS = ["2017-11", "2018-02", "2018-03"]


def facts(r: dict[str, pd.DataFrame]) -> dict[str, str]:
    """The numbers quoted in the text."""
    days = r["survey_by_day"]
    before, late = days["surveyed_before"].sum(), days["late_orders"].sum()
    gap = r["survey_timing"].set_index("lateness").loc["4: matched on exact days late"]
    checks = r["survey_robustness"]["gap"].abs()
    answer = r["answer_timing"].set_index(["survey", "answer"])["avg_review"]
    month = r["late_by_month"].set_index("month")
    bad = month.loc[BAD_MONTHS]
    hand = r["seller_handover"].set_index("seller_handover")
    rule = r["promise_backtest"].set_index("rule")
    olist, p90, p95 = (rule.loc[k] for k in ("0: actual Olist promise", "1: route P90", "3: route P95"))
    within = r["lateness_within_seller"].set_index("comparison").loc["within seller"]
    pooled = r["lateness_within_seller"].set_index("comparison").loc["pooled (all single-seller orders)"]
    state = r["delivery_by_state"].set_index("state")
    repeat = r["repeat_customers"].iloc[0]
    back = r["late_first_order_repeat"].set_index("comparison").loc["2: same state and purchase month"]
    top = r["seller_concentration"].set_index("top_pct")
    low = r["low_review_sources"].set_index("order_group").loc["3: late, surveyed before arrival"]
    risk = r["late_early_warning"].set_index("risk_group")
    plan = r["ab_test_plan"].set_index("smallest_effect_stars").loc[0.3]
    dq = r["data_quality"].set_index("check_name")["failures"]
    return {
        "before": f"{before:,}", "late": f"{late:,}", "before_pct": f"{100 * before / late:.0f}%",
        "gap": f"{abs(gap['gap']):.1f}", "gap_lo": f"{abs(gap['gap_ci_high']):.1f}",
        "gap_hi": f"{abs(gap['gap_ci_low']):.1f}",
        "check_lo": f"{checks.min():.2f}", "check_hi": f"{checks.max():.2f}",
        "sent_before_answered_after": f"{answer['sent before arrival', 'answered after arrival']:.1f}",
        "sent_after_answered_after": f"{answer['sent after arrival', 'answered after arrival']:.1f}",
        "sent_before_answered_before": f"{answer['sent before arrival', 'answered before arrival']:.1f}",
        "bad_share": f"{bad['share_of_all_late_pct'].sum():.0f}%",
        "bad_orders": f"{100 * bad['delivered_orders'].sum() / month['delivered_orders'].sum():.0f}%",
        "bad_p90_lo": f"{bad['p90_transit_days'].min():.0f}", "bad_p90_hi": f"{bad['p90_transit_days'].max():.0f}",
        "ok_p90": f"{month.loc['2017-10', 'p90_transit_days']:.0f}",
        "miss_orders": f"{hand.loc['missed deadline', 'share_of_orders_pct']:.0f}%",
        "miss_late": f"{hand.loc['missed deadline', 'late_pct']:.0f}%",
        "met_late": f"{hand.loc['met deadline', 'late_pct']:.0f}%",
        "met_share": f"{hand.loc['met deadline', 'share_of_late_pct']:.0f}%",
        "olist_late": f"{olist['late_pct']}%", "p90_late": f"{p90['late_pct']}%", "p95_late": f"{p95['late_pct']}%",
        "p90_saved": f"{olist['avg_promised_days'] - p90['avg_promised_days']:.1f}",
        "p95_added": f"{p95['avg_promised_days'] - olist['avg_promised_days']:.1f}",
        "sellers": f"{within['sellers']:.0f}", "within": f"{abs(within['late_minus_ontime_review']):.2f}",
        "pooled": f"{abs(pooled['late_minus_ontime_review']):.2f}",
        "ma_late": f"{state.loc['MA', 'late_pct']}%", "sp_late": f"{state.loc['SP', 'late_pct']}%",
        "ma_days": f"{state.loc['MA', 'median_days_to_deliver']:.0f}",
        "sp_days": f"{state.loc['SP', 'median_days_to_deliver']:.0f}",
        "returned": f"{repeat['returned_another_day_pct']:.1f}%",
        "back_diff": f"{abs(back['diff_pp']):.2f}", "back_lo": f"{back['diff_ci_low']:.2f}",
        "back_hi": f"{back['diff_ci_high']:+.2f}",
        "top5": f"{top.loc[5, 'revenue_share_pct']:.0f}%", "n_sellers": f"{top.loc[5, 'sellers']:,.0f}",
        "dq_multi": f"{dq['orders with more than one review']}",
        "dq_shared": f"{dq['review_id used on more than one order']}",
        "dq_carrier": f"{dq['handed to carrier before purchase']}",
        "low_share": f"{low['share_of_low_reviews_pct']:.0f}%", "low_orders": f"{low['share_of_orders_pct']:.0f}%",
        "risk_caught": f"{risk.loc[1, 'share_of_late_pct']:.0f}%", "risk_late": f"{risk.loc[1, 'late_pct']:.0f}%",
        "risk_low": f"{risk.loc[10, 'late_pct']:.0f}%",
        "ab_n": f"{plan['orders_per_group']:.0f}", "ab_months": f"{plan['months_needed']:.1f}",
        "queries": str(len(r)),
    }


def main() -> None:
    results = {p.stem[3:]: pd.read_csv(p) for p in sorted((ROOT / "results").glob("*.csv"))}
    page = (ROOT / "scripts" / "report_template.html").read_text(encoding="utf-8")
    values = facts(results)
    used = set(re.findall(r"\{\{(\w+)\}\}", page))
    if used != set(values):
        raise SystemExit(f"placeholders do not match facts(): {sorted(used ^ set(values))}")
    page = re.sub(r"\{\{(\w+)\}\}", lambda m: values[m[1]], page)
    data = {name: json.loads(df.to_json(orient="records")) for name, df in results.items()}
    page = page.replace("__DATA__", json.dumps(data, separators=(",", ":")).replace("</", "<\\/"))
    (ROOT / "docs").mkdir(exist_ok=True)
    (ROOT / "docs" / "index.html").write_text(page, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
