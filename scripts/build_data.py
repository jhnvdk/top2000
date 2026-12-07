"""Build clean Top 2000 data files (editions 2011-2025).

Sources (public GitHub repos, cloned locally; paths are passed as arguments):
  --konker   SQL dump from Konker123/Top2000 (songs linked across 1999-2023)
  --npo      directory of NPO Radio 2 API responses from jelmervdl/top2000 (2014-2025)

2011-2023 come from the linked SQL dump. Every overlapping year (2014-2023) is
checked position by position against the NPO API data. 2024 and 2025 come from
the NPO API data and are linked to earlier songs through the 'previous position'
field, falling back to a normalized artist+title match.
"""
import argparse, csv, json, re, sys, unicodedata
from collections import defaultdict
from pathlib import Path

FIRST, LAST = 2011, 2025


def norm(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    s = s.replace("&", " and ")
    s = re.sub(r"\(.*?\)|\[.*?\]", " ", s)
    s = re.sub(r"\b(the|de|feat|ft|featuring|and|en)\b", " ", s)
    return re.sub(r"[^a-z0-9]", "", s)


def unsql(s):
    return s.replace("''", "'")


def load_konker(path):
    text = Path(path).read_text(encoding="utf-8-sig", errors="replace")
    artists = {int(m[0]): unsql(m[1]) for m in re.findall(
        r"INSERT \[dbo\]\.\[Artiesten\] \(.*?\) VALUES \((\d+), N'((?:[^']|'')*)'", text)}
    songs = {}
    for m in re.findall(r"INSERT \[dbo\]\.\[Songs\] \(.*?\) VALUES \((\d+), (\d+), N'((?:[^']|'')*)', (\d+|NULL)", text):
        songs[int(m[0])] = dict(artist=artists[int(m[1])], title=unsql(m[2]),
                                year=int(m[3]) if m[3] != "NULL" else None)
    pos = defaultdict(dict)  # year -> position -> song id
    for sid, yr, p in re.findall(r"INSERT \[dbo\]\.\[Lijsten\] \(.*?\) VALUES \((\d+), (\d+), (\d+)\)", text):
        pos[int(yr)][int(p)] = int(sid)
    return songs, pos


def load_npo(directory, year):
    raw = json.loads((Path(directory) / f"{year}.json").read_text(encoding="utf-8"))
    rows = []
    for e in raw:
        if "track" in e:      # 2022+
            t, p = e["track"], e["position"]
            rows.append(dict(pos=p["current"], prev=p.get("previous"), artist=t["artist"], title=t["title"], year=t.get("year")))
        elif "artist" in e:   # 2021
            rows.append(dict(pos=e["position"], prev=e.get("lastPosition"), artist=e["artist"], title=e["title"], year=e.get("year")))
        else:                 # 2014-2020
            rows.append(dict(pos=int(e["pos"]), prev=e.get("prv"), artist=e["a"], title=e["s"], year=e.get("yr")))
    for r in rows:
        try:
            r["prev"] = int(r["prev"]) if r["prev"] not in (None, "", "0", 0) else None
        except (TypeError, ValueError):
            r["prev"] = None
        r["year"] = int(r["year"]) if str(r["year"] or "").isdigit() else None
    rows.sort(key=lambda r: r["pos"])
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--konker", required=True)
    ap.add_argument("--npo", required=True)
    ap.add_argument("--out", default="data")
    a = ap.parse_args()

    songs, kpos = load_konker(a.konker)
    npo = {y: load_npo(a.npo, y) for y in range(2014, LAST + 1)}
    report = []
    for y in range(2024, LAST + 1):
        assert [r["pos"] for r in npo[y]] == list(range(1, 2001)), f"{y}: positions not 1..2000"

    # Cross-check overlapping years.
    for y in range(2014, 2024):
        same = 0
        for r in npo[y]:
            s = songs[kpos[y][r["pos"]]]
            if norm(s["title"]) == norm(r["title"]) or norm(s["artist"]) == norm(r["artist"]):
                same += 1
        report.append(f"{y}: {same}/{len(npo[y])} positions agree between SQL dump and NPO API")

    chart = defaultdict(dict)  # song id -> edition -> position
    for y in range(FIRST, 2024):
        assert sorted(kpos[y]) == list(range(1, 2001)), y
        for p, sid in kpos[y].items():
            chart[sid][y] = p

    # Display names: prefer the most recent NPO spelling.
    for y in range(2014, 2024):
        for r in npo[y]:
            s = songs[kpos[y][r["pos"]]]
            if norm(s["title"]) == norm(r["title"]):
                s["artist"], s["title"] = r["artist"], r["title"]
                s["year"] = r["year"] or s["year"]

    index = defaultdict(set)
    for sid, s in songs.items():
        index[(norm(s["artist"]), norm(s["title"]))].add(sid)
    next_id = max(songs) + 1
    by_pos = {2023: {p: sid for p, sid in kpos[2023].items()}}
    for y in range(2024, LAST + 1):
        by_pos[y] = {}
        stats = defaultdict(int)
        for r in npo[y]:
            key = (norm(r["artist"]), norm(r["title"]))
            sid = None
            if r["prev"] and r["prev"] <= 2000:
                cand = by_pos[y - 1][r["prev"]]
                if norm(songs[cand]["title"]) == key[1] or norm(songs[cand]["artist"]) == key[0]:
                    sid = cand; stats["previous"] += 1
            if sid is None and index.get(key):
                sid = max(index[key], key=lambda i: max(chart[i], default=0)); stats["name"] += 1
            if sid is None:
                sid = next_id; next_id += 1; stats["new"] += 1
                songs[sid] = dict(artist=r["artist"], title=r["title"], year=r["year"])
                index[key].add(sid)
            else:
                songs[sid].update(artist=r["artist"], title=r["title"], year=r["year"] or songs[sid]["year"])
            assert y not in chart[sid], (y, r)
            chart[sid][y] = r["pos"]
            by_pos[y][r["pos"]] = sid
        report.append(f"{y}: linked {stats['previous']} by previous position, {stats['name']} by name, {stats['new']} new songs")

    keep = sorted((sid for sid in chart if chart[sid]), key=lambda i: (min(chart[i].get(y, 9999) for y in chart[i]), i))
    # Renumber compactly; best-ever rank first.
    newid = {sid: n for n, sid in enumerate(keep, 1)}
    years = list(range(FIRST, LAST + 1))
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    with open(out / "songs.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["song_id", "artist", "title", "release_year"])
        for sid in keep:
            s = songs[sid]; w.writerow([newid[sid], s["artist"], s["title"], s["year"] or ""])
    with open(out / "positions.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["edition", "position", "song_id"])
        for y in years:
            for p, sid in sorted((chart[s][y], s) for s in keep if y in chart[s]):
                w.writerow([y, p, newid[sid]])
    with open(out / "top2000_wide.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["song_id", "artist", "title", "release_year"] + [str(y) for y in years])
        for sid in keep:
            s = songs[sid]
            w.writerow([newid[sid], s["artist"], s["title"], s["year"] or ""] + [chart[sid].get(y, "") for y in years])
    compact = dict(years=years, songs=[[s["artist"], s["title"], s["year"] or 0,
                   [chart[sid].get(y, 0) for y in years]] for sid in keep for s in [songs[sid]]])
    (out / "top2000.json").write_text(json.dumps(compact, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    for y in years:
        assert sum(1 for s in keep if y in chart[s]) == 2000, y
    report.append(f"{len(keep)} distinct songs across {len(years)} editions")
    print("\n".join(report))


if __name__ == "__main__":
    main()
