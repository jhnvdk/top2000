"""Assemble docs/index.html: a standalone page with the data inlined.

Usage: python3 site/build_standalone.py
"""
import json
from pathlib import Path

root = Path(__file__).resolve().parent.parent
page = (root / "site/page.html").read_text(encoding="utf-8")
shim = (root / "site/dash-shim.js").read_text(encoding="utf-8")
csv = (root / "data/top2000_wide.csv").read_text(encoding="utf-8")
top10 = (root / "data/top2000_2026_top10.csv").read_text(encoding="utf-8")

head = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Fifteen years of the NPO Radio 2 Top 2000</title>
<script src="https://cdn.jsdelivr.net/npm/d3@7/dist/d3.min.js"></script>
<style>
  :root {
    --color-fg: #191919; --color-fg-muted: #666; --color-bg: #fff; --color-panel: #fafaf8; --color-border-line: #e4e4e0;
    --color-ok: #0a7d24; --color-warn: #b26b00; --color-bad: #c62828;
    --font-anthropic-sans: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; --font-anthropic-serif: Georgia, "Times New Roman", serif;
    --cds-font-size-caption: 12px; --cds-font-size-body: 15px; --cds-font-size-heading: 18px; --cds-font-size-title: 30px; --cds-font-weight-medium: 600;
    --cds-gap-xs: 4px; --cds-gap-sm: 8px; --cds-gap-md: 12px; --cds-gap-lg: 20px; --cds-pad-xs: 4px; --cds-pad-sm: 8px; --cds-pad-md: 12px; --cds-pad-lg: 18px; --cds-radius: 8px;
    --cds-chart-grid: #ececea; --cds-chart-axis: #c8c8c4; --cds-chart-reference: #999; --cds-text-secondary: #666;
    --cds-surface-popover: #fff; --cds-border: #ddd; --cds-shadow-popover: 0 4px 16px rgba(0,0,0,.12);
  }
  @media (prefers-color-scheme: dark) { :root {
    --color-fg: #efefef; --color-fg-muted: #9c9c9c; --color-bg: #191919; --color-panel: #222; --color-border-line: #383838;
    --color-ok: #4cc26a; --cds-chart-grid: #2e2e2e; --cds-chart-axis: #4a4a4a; --cds-chart-reference: #777; --cds-text-secondary: #9c9c9c;
    --cds-surface-popover: #2a2a2a; --cds-border: #444;
  } }
  body { margin: 0; padding: 24px 16px 48px; background: var(--color-bg); color: var(--color-fg); }
  .dash-skeleton { opacity: .4; }
</style>
<script>window.T2K_CSV = %s; window.T2K_TOP10 = %s;</script>
<script>%s</script>
</head>
<body>
""" % (json.dumps(csv, ensure_ascii=False).replace("</", "<\\/"), json.dumps(top10, ensure_ascii=False), shim)

out = root / "docs/index.html"
out.parent.mkdir(exist_ok=True)
out.write_text(head + page + "\n</body>\n</html>\n", encoding="utf-8")
print(f"wrote {out} ({out.stat().st_size:,} bytes)")
