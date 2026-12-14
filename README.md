# NPO Radio 2 Top 2000, 2011–2026

Clean chart data for sixteen editions of the NPO Radio 2 Top 2000 and an interactive visualization of it.

Open `docs/index.html` in a browser (it has the data inlined; it loads d3 from jsDelivr).

## Data (`data/`)

| File | What it holds |
|---|---|
| `songs.csv` | One row per distinct song: `song_id, artist, title, release_year` (3,577 songs) |
| `positions.csv` | Long format: `edition, position, song_id` (16 × 2,000 rows) |
| `top2000_wide.csv` | One row per song with a column per edition (empty = not in that list) |
| `top2000.json` | Compact form of the wide table used for quick loading |

Songs are numbered by their best-ever position. Artist and title use the most recent NPO spelling.

### Sources and checks

- **2011–2023**: the linked song database in the public repo [Konker123/Top2000](https://github.com/Konker123/Top2000) (`Top2000_API/Scripts/PopulateDB*.sql`), where each song keeps one id across years.
- **2014–2025**: saved NPO Radio 2 API responses in the public repo [jelmervdl/top2000](https://github.com/jelmervdl/top2000).

For every overlapping year (2014–2023) the two sources were compared position by position: at least 1,992 of 2,000 positions agree each year (the differences are spelling variants). 2024 and 2025 are taken from the NPO responses and linked to earlier songs through the official "previous position" field, with a normalized artist + title match as fallback (2024: 1,894 by previous position, 43 by name, 63 new; 2025: 1,873 / 51 / 76).

The 2026 list (published 14 December 2026) comes from the NPO API response and the official NPO Excel file saved in the public repo [gsleraar-hue/top2000genres](https://github.com/gsleraar-hue/top2000genres) (`data/chart26.json`, `data/top2000-2026.xlsx`); its top 10 matches what NPO announced on 7 December. 2026: 1,870 linked by previous position, 50 by name, 80 new.

### Rebuild

```sh
git clone --depth 1 https://github.com/Konker123/Top2000 /tmp/konker
git clone --depth 1 https://github.com/jelmervdl/top2000 /tmp/jelmervdl
git clone --depth 1 https://github.com/gsleraar-hue/top2000genres /tmp/gsleraar
python3 scripts/import_2026.py /tmp/gsleraar/data /tmp/jelmervdl/2026.json
python3 scripts/build_data.py --konker "/tmp/konker/Top2000_API/Scripts/PopulateDB (1) (2) 1.sql" --npo /tmp/jelmervdl --out data
python3 site/build_standalone.py
```

## Visualization (`site/`, `docs/`)

`site/page.html` is the page (d3 v7). It runs as a Claude Data dashboard and, through `site/dash-shim.js`, as the standalone `docs/index.html`. It shows the number one per edition, rank trajectories for any song (searchable), release decades per edition, the artists with the most songs, and 2025's biggest climbers and new entries.

The underlying chart lists are © NPO; this repo holds derived position data for analysis.

## Prediction for 2027 (`scripts/predict.py`)

A gradient boosting model (scikit-learn) predicts each known song's movement from one edition to the next, using its positions in the four previous editions, number of lists, best rank, song age and how the artist's other songs moved. The 2000 songs with the best predicted position form the predicted list, with an 80% range per song from quantile models.

```sh
pip install scikit-learn pandas scipy
python3 scripts/predict.py        # data/prediction_2027.csv, data/backtest_2026.csv, data/model_report.json
python3 site/build_prediction.py  # docs/voorspelling-2027.html (Dutch page)
```

Backtest: trained on editions up to 2025, it predicts 2026 with a median error of 75 places (taking 2025 unchanged: 79) and gets 1,873 of the 2,000 songs right (2025 unchanged: 1,870; at most 1,918 possible, because 82 songs had never been in a list). Across 2020–2026 it explains on average about 11% of the year-on-year movement of songs that stay in the list; the rest is not predictable from chart history alone.
