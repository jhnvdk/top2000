"""Predict next year's Top 2000 from earlier editions, with a backtest.

Usage: python3 scripts/predict.py            (writes data/prediction_2027.csv and data/model_report.json)

Model
-----
For a target edition T, every song that appeared in any edition before T is a
candidate. Its features come only from editions <= T-1:

  * log rank in T-1 .. T-4 (absent = log(ABSENT_RANK)) and whether it was in each list
  * number of lists so far, current unbroken streak, best rank so far
  * last-year movement (log rank T-1 minus T-2), new entry in T-1, re-entry in T-1
  * song age (T - release year)
  * artist: songs in the T-1 list, best artist rank, average movement of the artist's songs

The target is the movement: log rank in T minus log rank in T-1, where a song
that is absent in T counts as rank TARGET_ABSENT (just below the list; a larger
value lets drop-outs dominate the loss and made backtests worse). A gradient
boosting regressor (scikit-learn HistGradientBoostingRegressor) is trained on
target editions FIRST_TARGET .. T-1; the predicted top 2000 is the 2000 candidates with
the lowest predicted log rank, numbered 1..2000. Quantile models (10% and 90%)
give an 80% range per song.

Backtest: train on target editions up to 2025, predict 2026, compare with the
real 2026 list and with two baselines: last year's list unchanged, and the
average log rank of the last three years. Brand-new songs (never in a list
before) cannot be predicted by any of these methods.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from sklearn.ensemble import HistGradientBoostingRegressor

ROOT = Path(__file__).resolve().parent.parent
ABSENT_RANK = 3000   # rank used in features for 'not in that list'
TARGET_ABSENT = 2200  # rank used in the target for 'drops out'
ROLLING = range(2020, 2027)  # editions for the rolling backtest
FIRST_TARGET = 2015  # first target edition with four editions of history (2011-2014)
SEED = 0


def load():
    wide = pd.read_csv(ROOT / "data/top2000_wide.csv")
    years = sorted(int(c) for c in wide.columns if c.isdigit())
    ranks = wide[[str(y) for y in years]].to_numpy(dtype=float)  # NaN = not in list
    return wide, years, ranks


def features(wide, years, ranks, target):
    """Feature frame for all songs seen before `target`, using editions < target only."""
    idx = {y: i for i, y in enumerate(years)}
    past = ranks[:, : idx[target] if target in idx else len(years)]
    seen = ~np.isnan(past).all(axis=1)
    p = past[seen]
    logp = np.log(np.where(np.isnan(p), ABSENT_RANK, p))
    n = p.shape[1]
    f = pd.DataFrame({"song_id": wide.song_id.to_numpy()[seen]})
    for k in range(1, 5):
        f[f"lr{k}"] = logp[:, n - k]
        f[f"in{k}"] = (~np.isnan(p[:, n - k])).astype(int)
    present = ~np.isnan(p)
    f["n_lists"] = present.sum(axis=1)
    streak = np.zeros(len(p), dtype=int)
    for j in range(n - 1, -1, -1):
        alive = present[:, j] & (streak == n - 1 - j)
        streak[alive] += 1
    f["streak"] = streak
    f["best"] = np.log(np.nanmin(p, axis=1))
    f["move1"] = f.lr1 - f.lr2
    f["new1"] = ((f.in1 == 1) & (present[:, : n - 1].sum(axis=1) == 0)).astype(int)
    f["reentry1"] = ((f.in1 == 1) & (f.in2 == 0) & (f.new1 == 0)).astype(int)
    f["age"] = target - wide.release_year.to_numpy()[seen]
    artist = wide.artist.to_numpy()[seen]
    f["artist"] = artist
    g = f.groupby("artist")
    f["artist_n1"] = g.in1.transform("sum")
    f["artist_best1"] = g.lr1.transform("min")
    moved = f.move1.where((f.in1 == 1) & (f.in2 == 1))
    f["artist_move1"] = moved.groupby(f.artist).transform("mean").fillna(0)
    return f.drop(columns="artist")


def target_log(wide, years, ranks, f, target):
    col = ranks[:, years.index(target)]
    r = pd.Series(col, index=wide.song_id).reindex(f.song_id).to_numpy()
    return np.log(np.where(np.isnan(r), TARGET_ABSENT, r))


def model(loss="squared_error", q=None):
    kw = dict(max_iter=300, learning_rate=0.03, max_leaf_nodes=15, min_samples_leaf=100,
              l2_regularization=2.0, random_state=SEED)
    if q is not None:
        return HistGradientBoostingRegressor(loss="quantile", quantile=q, **kw)
    return HistGradientBoostingRegressor(loss=loss, **kw)


def training_set(wide, years, ranks, target):
    train_years = [y for y in years if FIRST_TARGET <= y < target]
    X, y = [], []
    for t in train_years:
        f = features(wide, years, ranks, t)
        X.append(f)
        y.append(target_log(wide, years, ranks, f, t))
    X = pd.concat(X, ignore_index=True)
    y = np.concatenate(y)
    cols = [c for c in X.columns if c != "song_id"]
    return X[cols], y - X.lr1.to_numpy(), cols


def fit_predict(wide, years, ranks, target):
    X, y, cols = training_set(wide, years, ranks, target)
    test = features(wide, years, ranks, target)
    out = test[["song_id"]].copy()
    m = model().fit(X, y)
    base = test.lr1.to_numpy()
    out["score"] = base + m.predict(test[cols])
    out["lo"] = base + model(q=0.1).fit(X, y).predict(test[cols])
    out["hi"] = base + model(q=0.9).fit(X, y).predict(test[cols])
    out = out.sort_values("score").reset_index(drop=True)
    out["pred_rank"] = np.arange(1, len(out) + 1)
    out = out[out.pred_rank <= 2000].copy()
    # 80% range, converted from log rank to a position and clipped to the list
    out["range_lo"] = np.clip(np.exp(out.lo), 1, None).round().astype(int)
    hi = np.exp(out.hi)
    out["range_hi"] = np.where(hi > 2000, -1, np.clip(hi, 1, 2000).round()).astype(int)  # -1 = may drop out
    imp = dict(zip(cols, permutation_importance_cheap(m, X, y)))
    return out, imp, test


def permutation_importance_cheap(m, X, y, n=3):
    rng = np.random.default_rng(SEED)
    sample = rng.choice(len(X), size=min(8000, len(X)), replace=False)
    Xs, ys = X.iloc[sample].reset_index(drop=True), y[sample]
    base = np.mean((m.predict(Xs) - ys) ** 2)
    res = []
    for c in X.columns:
        d = []
        for _ in range(n):
            Xp = Xs.copy()
            Xp[c] = rng.permutation(Xp[c].to_numpy())
            d.append(np.mean((m.predict(Xp) - ys) ** 2) - base)
        res.append(float(np.mean(d)))
    return res


def ranked(score_by_song):
    s = score_by_song.sort_values()
    return pd.Series(np.arange(1, len(s) + 1), index=s.index)[lambda r: r <= 2000]


def evaluate(pred, actual):
    """pred, actual: Series song_id -> rank (1..2000)."""
    both = pred.index.intersection(actual.index)
    err = (pred[both] - actual[both]).abs()
    top100 = len(set(pred[pred <= 100].index) & set(actual[actual <= 100].index))
    top10 = len(set(pred[pred <= 10].index) & set(actual[actual <= 10].index))
    return {
        "overlap_2000": int(len(both)),
        "spearman": round(float(spearmanr(pred[both], actual[both]).statistic), 4),
        "median_abs_error": float(err.median()),
        "mean_abs_error": round(float(err.mean()), 1),
        "within_10pct": round(float((err <= 0.1 * actual[both]).mean()), 3),
        "top100_overlap": top100,
        "top10_overlap": top10,
        "number_one_right": bool(pred.idxmin() == actual.idxmin()),
    }


def movement_explained(wide, years, ranks, target):
    """Share of the year-on-year log-rank movement of songs in both T-1 and T that the model explains."""
    X, y, cols = training_set(wide, years, ranks, target)
    f = features(wide, years, ranks, target)
    pm = model().fit(X, y).predict(f[cols])
    mv = target_log(wide, years, ranks, f, target) - f.lr1.to_numpy()
    both = ((f.in1 == 1).to_numpy()) & (mv + f.lr1.to_numpy() < np.log(2001))
    mv, pm = mv[both], pm[both]
    return round(float(1 - np.sum((mv - pm) ** 2) / np.sum(mv ** 2)), 3)


def main():
    wide, years, ranks = load()
    last = years[-1]
    rank_of = lambda y: pd.Series(ranks[:, years.index(y)], index=wide.song_id).dropna()

    # Backtest on the most recent edition
    pred, imp_bt, test = fit_predict(wide, years, ranks, last)
    actual = rank_of(last)
    model_r = pd.Series(pred.pred_rank.to_numpy(), index=pred.song_id)
    base_last = rank_of(last - 1)
    f = test.set_index("song_id")
    base_avg3 = ranked(f[["lr1", "lr2", "lr3"]].mean(axis=1))
    new_songs = int(len(actual.index.difference(test.song_id)))
    report = {
        "backtest_target": last,
        "train_targets": [FIRST_TARGET, last - 1],
        "unpredictable_new_songs": new_songs,
        "max_possible_overlap": 2000 - new_songs,
        "model": evaluate(model_r, actual),
        "baseline_last_year": evaluate(base_last, actual),
        "baseline_avg3": evaluate(base_avg3, actual),
    }
    # What part of the list could not be predicted at all
    prev_set, act_set = set(base_last.index), set(actual.index)
    report["unpredictable"] = {
        "new_songs_pct": round(100 * new_songs / 2000, 1),
        "reentries_pct": round(100 * (len(act_set - prev_set) - new_songs) / 2000, 1),
        "dropouts_pct": round(100 * len(prev_set - act_set) / 2000, 1),
        "model_wrong_set_pct": round(100 * (2000 - report["model"]["overlap_2000"]) / 2000, 1),
    }
    report["rolling_movement_explained"] = {str(t): movement_explained(wide, years, ranks, t) for t in ROLLING}
    roll = []
    for t in ROLLING:
        seen_before = set(wide.song_id[~np.isnan(ranks[:, : years.index(t)]).all(axis=1)])
        now, before = set(rank_of(t).index), set(rank_of(t - 1).index)
        roll.append({"edition": t, "new_songs": len(now - seen_before),
                     "reentries": len((now - before) & seen_before), "dropouts": len(before - now)})
    report["rolling_churn"] = roll
    in80 = pred.set_index("song_id").join(actual.rename("actual"), how="inner")
    hi = in80.range_hi.where(in80.range_hi > 0, 10**9)
    report["model"]["range80_coverage"] = round(float(((in80.actual >= in80.range_lo) & (in80.actual <= hi)).mean()), 3)

    # Biggest misses and hits for the backtest page
    bt = pd.DataFrame({"pred": model_r}).join(actual.rename("actual"), how="outer").join(base_last.rename("prev"), how="left")
    bt = bt.join(wide.set_index("song_id")[["artist", "title"]])
    bt.index.name = "song_id"
    bt.reset_index().to_csv(ROOT / f"data/backtest_{last}.csv", index=False, float_format="%.0f")

    # Forecast for the next edition, trained on everything
    nxt = last + 1
    fc, imp, _ = fit_predict(wide, years, ranks, nxt)
    meta = wide.set_index("song_id")[["artist", "title", "release_year", str(last)]].rename(columns={str(last): f"rank_{last}"})
    fc = fc.join(meta, on="song_id")
    fc = fc[["pred_rank", "range_lo", "range_hi", f"rank_{last}", "song_id", "artist", "title", "release_year"]]
    fc.to_csv(ROOT / f"data/prediction_{nxt}.csv", index=False, float_format="%.0f")
    prev = rank_of(last)
    report["forecast"] = {
        "target": nxt,
        "dropouts_from_last": int(len(prev.index.difference(fc.song_id))),
        "reentries": int(fc[f"rank_{last}"].isna().sum()),
    }
    report["feature_importance"] = {k: round(v, 4) for k, v in sorted(imp.items(), key=lambda kv: -kv[1])}
    (ROOT / "data/model_report.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
