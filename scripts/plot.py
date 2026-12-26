"""Draw the README charts from results/*.csv (run `python run.py` first)."""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "results"
FIG = RES / "figures"
BLUE, ORANGE, INK, MUTED, GRID = "#257de0", "#f47230", "#191919", "#666666", "#e7e7e7"

plt.rcParams.update({
    "font.size": 9, "text.color": INK, "axes.labelcolor": MUTED, "xtick.color": MUTED, "ytick.color": MUTED,
    "axes.edgecolor": "#c2c2c2", "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
    "axes.grid.axis": "y", "grid.color": GRID, "grid.linewidth": 0.8, "axes.axisbelow": True, "xtick.bottom": False,
    "ytick.left": False, "axes.titlelocation": "left", "axes.titlesize": 11, "axes.titleweight": "bold",
    "axes.titlepad": 12,
})


def save(fig, name: str) -> None:
    fig.tight_layout()
    fig.savefig(FIG / f"{name}.png", dpi=150)
    plt.close(fig)


def label_bars(ax, bars, texts) -> None:
    for bar, text in zip(bars, texts):
        ax.annotate(text, (bar.get_x() + bar.get_width() / 2, bar.get_height()), ha="center", va="bottom",
                    xytext=(0, 2), textcoords="offset points")


def survey_timing() -> None:
    t = pd.read_csv(RES / "10_survey_timing.csv")
    t = t[~t["lateness"].str.startswith("4")]
    fig, ax = plt.subplots(figsize=(7, 3.6))
    for col, shift, color, name in (("score_before", -0.17, BLUE, "Surveyed before the parcel arrived"),
                                    ("score_after", 0.17, ORANGE, "Surveyed after it arrived")):
        d = t[t[col].notna()]
        bars = ax.bar(d.index + shift, d[col], width=0.31, color=color, label=name)
        label_bars(ax, bars, d[col].map("{:.2f}".format))
    ax.annotate("1 order", (2.17, 0), ha="center", va="bottom", xytext=(0, 3), textcoords="offset points",
                color=MUTED)
    ax.set_xlim(-0.6, 2.6)
    ax.set_xticks(t.index, t["lateness"].str.split(": ").str[1])
    ax.set_ylim(0, 5)
    ax.set_ylabel("average review (1-5)")
    ax.set_title("Late orders score far lower when the survey beats the parcel")
    ax.legend(frameon=False, loc="upper right")
    save(fig, "survey_timing")


def lateness_vs_review() -> None:
    b = pd.read_csv(RES / "04_lateness_vs_review.csv")
    fig, ax = plt.subplots(figsize=(7, 3.4))
    bars = ax.bar(b["lateness"].str.split(": ").str[1], b["avg_review"], width=0.45, color=BLUE)
    label_bars(ax, bars, b["avg_review"].map("{:.2f}".format))
    ax.set_ylim(0, 5)
    ax.set_ylabel("average review (1-5)")
    ax.set_title("Review score by delivery against the promised date")
    save(fig, "lateness_vs_review")


def monthly_line(csv: str, column: str, scale: float, ylabel: str, title: str, name: str, notes: dict) -> None:
    m = pd.read_csv(RES / csv)
    m = m[m["month"] >= "2017-01"].reset_index(drop=True)
    y = m[column] / scale
    fig, ax = plt.subplots(figsize=(7, 3.2))
    ax.plot(m.index, y, color=BLUE, lw=2)
    for month, text in notes.items():
        i = m.index[m["month"] == month][0]
        ax.plot(i, y[i], "o", ms=7, color=BLUE, mec="white", mew=1.5)
        crowded = i + 1 < len(m) and m["month"][i + 1] in notes    # next label is above: sit to the left instead
        ax.annotate(text, (i, y[i]), ha="right" if crowded else "center", va="center" if crowded else "bottom",
                    xytext=(-8, 0) if crowded else (0, 6), textcoords="offset points")
    ax.set_xticks(m.index[::3], m["month"][::3])
    ax.set_ylim(0, y.max() * 1.2)
    ax.set_ylabel(ylabel)
    ax.set_title(title)
    save(fig, name)


def main() -> None:
    FIG.mkdir(exist_ok=True)
    survey_timing()
    lateness_vs_review()
    monthly_line("11_late_by_month.csv", "late_pct", 1, "% of delivered orders", "Late deliveries peaked in Nov 2017, Feb 2018 and Mar 2018",
                 "late_by_month", {"2017-11": "12%", "2018-02": "14%", "2018-03": "19%"})
    monthly_line("02_monthly_revenue.csv", "gmv_brl", 1e6, "GMV, million BRL", "Monthly GMV stopped growing in 2018",
                 "monthly_gmv", {"2017-11": "Black Friday month"})


if __name__ == "__main__":
    main()
