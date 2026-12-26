"""Build docs/index.html, a single-file dashboard, from results/*.csv (run `python run.py` first)."""
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    data = {p.stem[3:]: json.loads(pd.read_csv(p).to_json(orient="records"))
            for p in sorted((ROOT / "results").glob("*.csv"))}
    template = (ROOT / "scripts" / "dashboard_template.html").read_text(encoding="utf-8")
    page = template.replace("__DATA__", json.dumps(data, separators=(",", ":")).replace("</", "<\\/"))
    (ROOT / "docs" / "index.html").write_text(page, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
