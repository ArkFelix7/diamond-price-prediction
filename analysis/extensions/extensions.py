"""Price-range extensions to the team's diamond price study.

Single entry point:

    python analysis/extensions/extensions.py --csv analysis/diamonds.csv --out analysis/extensions/out

Cleaning, split, ordinal encoding and model settings are copied from
analysis/run_study.py (which is not modified). Seed 559 everywhere. The test
rows are only scored; every model and calibration step uses training rows.
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.model_selection import train_test_split

SEED = 559
CUT = ["Fair", "Good", "Very Good", "Premium", "Ideal"]
COLOR = ["J", "I", "H", "G", "F", "E", "D"]  # rising quality, D best
CLARITY = ["I1", "SI2", "SI1", "VS2", "VS1", "VVS2", "VVS1", "IF"]
ALL_X = ["carat", "cut", "color", "clarity", "depth", "table", "x", "y", "z"]
BUYER = ["carat", "cut", "color", "clarity", "depth", "table"]

N_CLEAN, N_TRAIN, N_TEST = 53_917, 43_133, 10_784
N_FIT, N_CAL = 34_506, 8_627

BOOST_PARAMS = dict(learning_rate=0.06, max_depth=10, max_iter=450, random_state=SEED)
FOREST_PARAMS = dict(n_estimators=180, max_features=0.5, min_samples_leaf=2, random_state=SEED, n_jobs=-1)

BAND_EDGES = [0, 1000, 2500, 5000, 10000, np.inf]
BAND_LABELS = ["<1k", "1k-2.5k", "2.5k-5k", "5k-10k", "10k+"]

T0 = time.time()


def log(msg: str) -> None:
    print(f"[{time.time() - T0:6.1f}s] {msg}", flush=True)


def ordinal_frame(df: pd.DataFrame, cols: list[str]) -> pd.DataFrame:
    out = df[cols].copy()
    out["cut"] = out["cut"].map({k: i for i, k in enumerate(CUT)}).astype(int)
    out["color"] = out["color"].map({k: i for i, k in enumerate(COLOR)}).astype(int)
    out["clarity"] = out["clarity"].map({k: i for i, k in enumerate(CLARITY)}).astype(int)
    return out


def load_and_split(csv: Path):
    """Ground rules 1-3: clean, drop index columns, split 80/20 with seed 559."""
    raw = pd.read_csv(csv)
    raw = raw.drop(columns=[c for c in raw.columns if c.startswith("Unnamed") or c.lower() == "index"])
    bad_dim = (raw[["x", "y", "z"]] <= 0).any(axis=1) | (raw[["x", "y", "z"]] > 30).any(axis=1)
    clean = raw.loc[~bad_dim].reset_index(drop=True)
    assert len(clean) == N_CLEAN, len(clean)
    train_idx, test_idx = train_test_split(np.arange(len(clean)), test_size=0.2, random_state=SEED)
    assert (len(train_idx), len(test_idx)) == (N_TRAIN, N_TEST), (len(train_idx), len(test_idx))
    train = clean.iloc[train_idx].reset_index(drop=True)
    test = clean.iloc[test_idx].reset_index(drop=True)
    return clean, train, test, train_idx, test_idx


def metrics(y_true, y_pred) -> dict:
    y_true = np.asarray(y_true, float)
    y_pred = np.asarray(y_pred, float)
    err = y_true - y_pred
    return {
        "rmse": float(np.sqrt(np.mean(err**2))),
        "mae": float(np.mean(np.abs(err))),
        "mape": float(np.mean(np.abs(err) / y_true) * 100),
    }


def band_of(price) -> np.ndarray:
    return pd.cut(np.asarray(price, float), BAND_EDGES, right=False, labels=BAND_LABELS).astype(str)


def mape_by_band(y_true, y_pred) -> dict:
    y_true = np.asarray(y_true, float)
    y_pred = np.asarray(y_pred, float)
    bands = band_of(y_true)
    return {
        b: float(np.mean(np.abs(y_true[bands == b] - y_pred[bands == b]) / y_true[bands == b]) * 100)
        for b in BAND_LABELS
    }


def sanity_check(train, test) -> tuple[dict, np.ndarray]:
    """Ground rule 6: dollar-target boosting on all training rows."""
    model = HistGradientBoostingRegressor(**BOOST_PARAMS)
    model.fit(ordinal_frame(train, ALL_X), train["price"])
    m = metrics(test["price"], model.predict(ordinal_frame(test, ALL_X)))
    log(f"SANITY dollar-target boosting: RMSE ${m['rmse']:.0f}, MAE ${m['mae']:.0f}, MAPE {m['mape']:.2f}%")
    ok = abs(m["rmse"] - 540) < 10 and abs(m["mae"] - 282) < 6 and abs(m["mape"] - 7.6) < 0.15
    assert ok, f"sanity check failed: {m}"
    return m, model.predict(ordinal_frame(test, ALL_X))


def fit_cal_split(train_idx):
    """Ground rule 5: carve calibration rows from training rows only.

    Returns positions into the training frame (34,506 fit / 8,627 cal)."""
    fit_rows, cal_rows = train_test_split(train_idx, test_size=0.2, random_state=SEED)
    pos = {v: i for i, v in enumerate(train_idx)}
    fit_pos = np.array([pos[v] for v in fit_rows])
    cal_pos = np.array([pos[v] for v in cal_rows])
    assert (len(fit_pos), len(cal_pos)) == (N_FIT, N_CAL), (len(fit_pos), len(cal_pos))
    return fit_pos, cal_pos


def log_target_ensembles(train, test, fit_pos, cal_pos, dollar_boost: dict) -> tuple[dict, np.ndarray]:
    """Task 2: boosting and forest on log(price), back-transformed with Duan smearing."""
    Xtr, Xte = ordinal_frame(train, ALL_X), ordinal_frame(test, ALL_X)
    y_tr, y_te = train["price"].to_numpy(float), test["price"].to_numpy(float)
    ly_tr = np.log(y_tr)
    res = {}

    # boosting: smearing factor from training-row residuals
    boost = HistGradientBoostingRegressor(**BOOST_PARAMS).fit(Xtr, ly_tr)
    smear_b = float(np.mean(np.exp(ly_tr - boost.predict(Xtr))))
    pred_boost_log = smear_b * np.exp(boost.predict(Xte))
    res["boosting"] = {
        "dollar": dollar_boost,
        "log": {**metrics(y_te, pred_boost_log), "smearing": smear_b,
                "mape_by_band": mape_by_band(y_te, pred_boost_log)},
    }

    # forest, dollar target, all training rows (team baseline)
    forest_d = RandomForestRegressor(**FOREST_PARAMS).fit(Xtr, y_tr)
    pred_forest_d = forest_d.predict(Xte)
    # forest, log target, all training rows; the forest's in-sample residuals are
    # too optimistic, so the smearing factor comes from a forest fit on the fit
    # rows and scored on the (unseen) calibration rows.
    forest_fit = RandomForestRegressor(**FOREST_PARAMS).fit(Xtr.iloc[fit_pos], ly_tr[fit_pos])
    smear_f = float(np.mean(np.exp(ly_tr[cal_pos] - forest_fit.predict(Xtr.iloc[cal_pos]))))
    forest_l = RandomForestRegressor(**FOREST_PARAMS).fit(Xtr, ly_tr)
    pred_forest_log = smear_f * np.exp(forest_l.predict(Xte))
    res["forest"] = {
        "dollar": {**metrics(y_te, pred_forest_d), "mape_by_band": mape_by_band(y_te, pred_forest_d)},
        "log": {**metrics(y_te, pred_forest_log), "smearing": smear_f,
                "mape_by_band": mape_by_band(y_te, pred_forest_log)},
    }
    for name in ("boosting", "forest"):
        for tgt in ("dollar", "log"):
            m = res[name][tgt]
            log(f"{name:8s} {tgt:6s}: RMSE ${m['rmse']:.0f}, MAE ${m['mae']:.0f}, MAPE {m['mape']:.2f}%")
    return res, pred_boost_log


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", default="analysis/diamonds.csv")
    ap.add_argument("--out", default="analysis/extensions/out")
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    clean, train, test, train_idx, test_idx = load_and_split(Path(args.csv))
    log(f"clean {len(clean)}, train {len(train)}, test {len(test)}")
    results = {"n_clean": len(clean), "n_train": len(train), "n_test": len(test)}
    sanity, pred_boost_dollar = sanity_check(train, test)
    results["sanity_dollar_boosting"] = sanity
    fit_pos, cal_pos = fit_cal_split(train_idx)
    results["n_fit"], results["n_cal"] = len(fit_pos), len(cal_pos)
    dollar_boost = {**sanity, "mape_by_band": mape_by_band(test["price"], pred_boost_dollar)}
    results["log_target"], pred_point = log_target_ensembles(train, test, fit_pos, cal_pos, dollar_boost)

    (out / "extension_results.json").write_text(json.dumps(results, indent=2))
    log("done")


if __name__ == "__main__":
    main()
