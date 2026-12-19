"""Draw the two charts used in the README from results/*.csv (run `python run.py` first)."""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "results"


def main() -> None:
    (RES / "figures").mkdir(exist_ok=True)

    b = pd.read_csv(RES / "04_lateness_vs_review.csv")
    b["label"] = b["lateness"].str.split(": ").str[1]
    fig, ax = plt.subplots(figsize=(7, 3.6))
    bars = ax.bar(b["label"], b["avg_review"], color=["#4c72b0", "#4c72b0", "#dd8452", "#dd8452", "#c44e52"])
    for bar, n in zip(bars, b["orders"]):
        ax.annotate(f"{n:,} orders", (bar.get_x() + bar.get_width() / 2, bar.get_height()),
                    ha="center", va="bottom", fontsize=8, xytext=(0, 2), textcoords="offset points")
    ax.set_ylim(0, 5)
    ax.set_ylabel("average review (1-5)")
    ax.set_title("Review score by delivery against the promised date")
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(RES / "figures" / "lateness_vs_review.png", dpi=120)

    m = pd.read_csv(RES / "02_monthly_revenue.csv")
    fig, ax = plt.subplots(figsize=(7, 3.2))
    ax.plot(m["month"], m["gmv_brl"] / 1e6, marker="o", ms=3, color="#4c72b0")
    ax.set_ylabel("GMV, million BRL")
    ax.set_title("Monthly gross merchandise value")
    ax.tick_params(axis="x", rotation=90, labelsize=7)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(RES / "figures" / "monthly_gmv.png", dpi=120)


if __name__ == "__main__":
    main()
