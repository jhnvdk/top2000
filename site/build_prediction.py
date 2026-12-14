"""Assemble docs/voorspelling-2027.html: the prediction page with its data inlined.

Usage: python3 scripts/predict.py && python3 site/build_prediction.py
"""
import csv
import json
from pathlib import Path

root = Path(__file__).resolve().parent.parent
report = json.loads((root / "data/model_report.json").read_text(encoding="utf-8"))
nxt, last = report["forecast"]["target"], report["backtest_target"]


def num(v):
    return int(float(v)) if v not in ("", None) else None


with open(root / f"data/prediction_{nxt}.csv", encoding="utf-8") as fh:
    forecast = [{"rank": num(r["pred_rank"]), "lo": num(r["range_lo"]), "hi": num(r["range_hi"]),
                 "prev": num(r[f"rank_{last}"]), "artist": r["artist"], "title": r["title"],
                 "year": num(r["release_year"])} for r in csv.DictReader(fh)]
with open(root / f"data/backtest_{last}.csv", encoding="utf-8") as fh:
    backtest = [{"pred": num(r["pred"]), "actual": num(r["actual"]), "prev": num(r["prev"]),
                 "artist": r["artist"], "title": r["title"]} for r in csv.DictReader(fh)]

data = json.dumps({"report": report, "forecast": forecast, "backtest": backtest},
                  ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
page = (root / "site/prediction.html").read_text(encoding="utf-8").replace("__DATA__", data)
out = root / f"docs/voorspelling-{nxt}.html"
out.write_text(page, encoding="utf-8")
print(f"wrote {out} ({len(page):,} bytes)")
