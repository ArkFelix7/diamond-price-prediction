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


def sanity_check(train, test) -> dict:
    """Ground rule 6: dollar-target boosting on all training rows."""
    model = HistGradientBoostingRegressor(**BOOST_PARAMS)
    model.fit(ordinal_frame(train, ALL_X), train["price"])
    m = metrics(test["price"], model.predict(ordinal_frame(test, ALL_X)))
    log(f"SANITY dollar-target boosting: RMSE ${m['rmse']:.0f}, MAE ${m['mae']:.0f}, MAPE {m['mape']:.2f}%")
    ok = abs(m["rmse"] - 540) < 10 and abs(m["mae"] - 282) < 6 and abs(m["mape"] - 7.6) < 0.15
    assert ok, f"sanity check failed: {m}"
    return m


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
    results["sanity_dollar_boosting"] = sanity_check(train, test)

    (out / "extension_results.json").write_text(json.dumps(results, indent=2))
    log("done")


if __name__ == "__main__":
    main()
