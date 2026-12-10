# NPO Radio 2 Top 2000, 2011–2025

Clean chart data for fifteen editions of the NPO Radio 2 Top 2000 and an interactive visualization of it.

Open `docs/index.html` in a browser (it has the data inlined; it loads d3 from jsDelivr).

## Data (`data/`)

| File | What it holds |
|---|---|
| `songs.csv` | One row per distinct song: `song_id, artist, title, release_year` (3,495 songs) |
| `positions.csv` | Long format: `edition, position, song_id` (15 × 2,000 rows) |
| `top2000_wide.csv` | One row per song with a column per edition (empty = not in that list) |
| `top2000.json` | Compact form of the wide table used for quick loading |

Songs are numbered by their best-ever position. Artist and title use the most recent NPO spelling.

### Sources and checks

- **2011–2023**: the linked song database in the public repo [Konker123/Top2000](https://github.com/Konker123/Top2000) (`Top2000_API/Scripts/PopulateDB*.sql`), where each song keeps one id across years.
- **2014–2025**: saved NPO Radio 2 API responses in the public repo [jelmervdl/top2000](https://github.com/jelmervdl/top2000).

For every overlapping year (2014–2023) the two sources were compared position by position: at least 1,992 of 2,000 positions agree each year (the differences are spelling variants). 2024 and 2025 are taken from the NPO responses and linked to earlier songs through the official "previous position" field, with a normalized artist + title match as fallback (2024: 1,894 by previous position, 43 by name, 63 new; 2025: 1,873 / 51 / 76).

For 2026 only the top 10 is known so far (`top2000_2026_top10.csv`, announced 7 December 2026). NPO publishes the full list on 14 December 2026.

### Rebuild

```sh
git clone --depth 1 https://github.com/Konker123/Top2000 /tmp/konker
git clone --depth 1 https://github.com/jelmervdl/top2000 /tmp/jelmervdl
python3 scripts/build_data.py --konker "/tmp/konker/Top2000_API/Scripts/PopulateDB (1) (2) 1.sql" --npo /tmp/jelmervdl --out data
python3 site/build_standalone.py
```

## Visualization (`site/`, `docs/`)

`site/page.html` is the page (d3 v7). It runs as a Claude Data dashboard and, through `site/dash-shim.js`, as the standalone `docs/index.html`. It shows the number one per edition, rank trajectories for any song (searchable), release decades per edition, the artists with the most songs, and 2025's biggest climbers and new entries.

The underlying chart lists are © NPO; this repo holds derived position data for analysis.
