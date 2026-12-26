"""Baseline, pooled random forest, backtest and seven-day forecast."""
import platform
from datetime import timedelta
from decimal import ROUND_HALF_UP, Decimal

import numpy as np
import pandas as pd
import sklearn
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder

HORIZON = 7
VALIDATION_BLOCKS = 3
WARMUP = 28  # longest trailing mean
SEED = 42
PARAMS = {"n_estimators": 200, "min_samples_leaf": 3, "max_features": 0.5}
BASELINE, CANDIDATE = "seasonal_naive", "random_forest"
VERSIONS = {"python": platform.python_version(), "numpy": np.__version__,
            "pandas": pd.__version__, "scikit-learn": sklearn.__version__}


class NoEligibleSeries(ValueError):
    pass


def split_origins(end):
    """Forecast origins, oldest first: three validation blocks, then the final holdout."""
    return [end - timedelta(days=HORIZON * k) for k in range(VALIDATION_BLOCKS + 1, 0, -1)]


def predict_baseline(series, origin):
    rows = []
    for s in series:
        for h in range(1, HORIZON + 1):
            day = origin + timedelta(days=h)
            rows.append((day, s.outlet, s.item, s.units[s.index(day) - 7]))
    return pd.DataFrame(rows, columns=["date", "outlet_id", "item_id", "forecast"])


def _features(s, origins):
    """One row per origin and horizon, using only values dated at or before the origin."""
    total = np.concatenate([[0.0], np.cumsum(s.units)])
    frames = []
    for h in range(1, HORIZON + 1):
        frames.append(pd.DataFrame({
            "target": origins + h, "horizon": h,
            "weekday": (s.start.weekday() + origins + h) % 7,
            "lag0": s.units[origins], "lag6": s.units[origins - 6], "lag13": s.units[origins - 13],
            "mean7": (total[origins + 1] - total[origins - 6]) / 7,
            "mean28": (total[origins + 1] - total[origins - 27]) / 28}))
    frame = pd.concat(frames, ignore_index=True)
    frame["series"] = f"{s.outlet}\x1f{s.item}"
    return frame


def predict_candidate(series, origin, calendar, seed=SEED):
    """Fit on labels dated up to `origin` only, then predict the next seven days."""
    train_x, train_y, future, keys = [], [], [], []
    for s in series:
        cut = s.index(origin)
        known = type(s)(s.outlet, s.item, s.start, s.units[:cut + 1])
        frame = _features(known, np.arange(WARMUP - 1, cut))
        frame = frame[frame["target"] <= cut]
        # Known closures are forced to zero later, so they carry no demand signal.
        is_open = [calendar.get((s.start + timedelta(days=int(t)), s.outlet), True)
                   for t in frame["target"]]
        frame = frame[is_open]
        train_x.append(frame)
        train_y.append(known.units[frame["target"].to_numpy()])
        future.append(_features(known, np.array([cut])))
        keys += [(origin + timedelta(days=h), s.outlet, s.item) for h in range(1, HORIZON + 1)]
    columns = ["horizon", "weekday", "lag0", "lag6", "lag13", "mean7", "mean28", "series"]
    model = make_pipeline(
        ColumnTransformer([("category", OneHotEncoder(handle_unknown="ignore"), ["weekday", "series"])],
                          remainder="passthrough"),
        RandomForestRegressor(**PARAMS, random_state=seed, n_jobs=1))
    model.fit(pd.concat(train_x)[columns], np.concatenate(train_y))
    out = pd.DataFrame(keys, columns=["date", "outlet_id", "item_id"])
    out["forecast"] = model.predict(pd.concat(future)[columns])
    return out


def apply_rules(frame, calendar):
    """Clip negatives and zero known closures. Runs before scoring and before publishing."""
    is_open = [calendar.get((d, o), True) for d, o in zip(frame["date"], frame["outlet_id"])]
    return frame.assign(forecast=frame["forecast"].clip(lower=0).where(is_open, 0.0).round(6))


def planning_units(value):
    return int(Decimal(str(value)).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def metrics(actual, forecast):
    actual, error = np.asarray(actual, float), np.asarray(forecast, float) - np.asarray(actual, float)
    total = actual.sum()
    return {"rows": len(actual), "mae": round(float(np.abs(error).mean()), 6),
            "rmse": round(float(np.sqrt((error ** 2).mean())), 6),
            "wape_percent": round(float(100 * np.abs(error).sum() / total), 6) if total else None}


def _score(series, origin, block, model, frame):
    lookup = {(s.outlet, s.item): s for s in series}
    actual = [lookup[o, i].units[lookup[o, i].index(d)]
              for d, o, i in zip(frame["date"], frame["outlet_id"], frame["item_id"])]
    return frame.assign(actual=actual, block=block, origin=origin, model=model)


def choose(baseline_mae, candidate_mae):
    """The baseline wins ties: extra complexity must earn its place."""
    return CANDIDATE if candidate_mae is not None and candidate_mae < baseline_mae - 1e-9 else BASELINE


def train(series, calendar, seed=SEED):
    """Backtest, lock the winner on validation, score the holdout once, refit, forecast."""
    if not series:
        raise NoEligibleSeries("no eligible series: nothing was trained")
    end = series[0].end
    *validation, holdout = split_origins(end)

    def predict(model, origin):
        raw = (predict_baseline(series, origin) if model == BASELINE
               else predict_candidate(series, origin, calendar, seed))
        return apply_rules(raw, calendar)

    def backtest(model):
        return pd.concat([_score(series, o, f"validation_{n}", model, predict(model, o))
                          for n, o in enumerate(validation, 1)], ignore_index=True)

    scored = [backtest(BASELINE)]
    candidate = {"status": "completed", "error": None}
    try:
        scored.append(backtest(CANDIDATE))
    except Exception as exc:  # recorded as a failure, never reported as a lost comparison
        candidate = {"status": "failed", "error": type(exc).__name__}
    pooled = {f["model"].iloc[0]: metrics(f["actual"], f["forecast"]) for f in scored}
    selected = choose(pooled[BASELINE]["mae"], pooled.get(CANDIDATE, {}).get("mae"))

    for model in dict.fromkeys([BASELINE, selected]):  # baseline kept as the reference line
        scored.append(_score(series, holdout, "holdout", model, predict(model, holdout)))
    predictions = pd.concat(scored, ignore_index=True)

    def table(keys, frame):
        return [dict(zip(keys, map(str, group)), **metrics(g["actual"], g["forecast"]))
                for group, g in frame.groupby(keys)]

    in_validation = predictions[predictions["block"] != "holdout"]
    in_holdout = predictions[predictions["block"] == "holdout"]
    forecast = predict(selected, end)
    forecast["planning_units"] = forecast["forecast"].map(planning_units)
    horizon = [end + timedelta(days=h) for h in range(1, HORIZON + 1)]
    summary = {
        "cutoff": str(end), "seed": seed, "selected_model": selected, "candidate": candidate,
        "parameters": PARAMS, "versions": VERSIONS,
        "splits": [{"block": b, "origin": str(o), "first": str(o + timedelta(days=1)),
                    "last": str(o + timedelta(days=HORIZON))}
                   for b, o in zip(["validation_1", "validation_2", "validation_3", "holdout"],
                                   [*validation, holdout])],
        "validation_overall": table(["model"], in_validation),
        "validation_by_block": table(["model", "block"], in_validation),
        "validation_by_series": table(["model", "outlet_id", "item_id"], in_validation),
        "holdout_overall": table(["model"], in_holdout),
        "holdout_by_series": table(["model", "outlet_id", "item_id"], in_holdout),
        "calendar_defaulted_open": [f"{d} {o}" for o in sorted({s.outlet for s in series})
                                    for d in horizon if (d, o) not in calendar]}
    return summary, forecast, predictions
