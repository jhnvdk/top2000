"""Convert the saved 2026 NPO API response + official Excel into the per-year JSON format.

Usage: python3 scripts/import_2026.py <gsleraar-hue/top2000genres>/data <out>/2026.json
The API response has no release years, so they are taken from the Excel file by position.
"""
import json, sys
import openpyxl

src, out = sys.argv[1], sys.argv[2]
rows = json.load(open(f"{src}/chart26.json", encoding="utf-8"))["positions"]
sheet = openpyxl.load_workbook(f"{src}/top2000-2026.xlsx", read_only=True).worksheets[0]
years = {r[0]: r[3] for r in list(sheet.iter_rows(values_only=True))[2:]}
for p in rows:
    p["track"]["year"] = years[p["position"]["current"]]
rows.sort(key=lambda p: p["position"]["current"])
assert [p["position"]["current"] for p in rows] == list(range(1, 2001))
json.dump(rows, open(out, "w", encoding="utf-8"), ensure_ascii=False)
