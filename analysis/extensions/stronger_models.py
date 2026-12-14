"""Stronger models for the CS559 diamond-price study (author: Aarya Shah).

Run from the repo root:
    python analysis/extensions/stronger_models.py --csv analysis/diamonds.csv \
        --out analysis/extensions/out_models [--fast | --full]

Ground rules match analysis/run_study.py: same cleaning, same 80/20 split with
seed 559, same ordinal grade encodings. Every choice (features, hyperparameters,
which model is "final") is made by 5-fold CV on the training rows only. The test
rows are touched once, at the end, to score the models already chosen.
"""

from __future__ import annotations

import argparse
import json
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import KFold, train_test_split

SEED = 559
CUT = ["Fair", "Good", "Very Good", "Premium", "Ideal"]
COLOR = ["J", "I", "H", "G", "F", "E", "D"]  # rising quality, D best
CLARITY = ["I1", "SI2", "SI1", "VS2", "VS1", "VVS2", "VVS1", "IF"]
GRADES = ["cut", "color", "clarity"]
ALL_X = ["carat", "cut", "color", "clarity", "depth", "table", "x", "y", "z"]
MAGIC = [0.5, 0.7, 0.9, 1.0, 1.5, 2.0]
MAGIC_WINDOW = 0.05  # "at or just above": carat in [t, t + 0.05)

TEAM_HGB = dict(learning_rate=0.06, max_depth=10, max_iter=450, random_state=SEED)
TEAM_RF = dict(n_estimators=180, max_features=0.5, min_samples_leaf=2, random_state=SEED, n_jobs=-1)

T0 = time.time()

# numpy 2.x linked against macOS Accelerate emits spurious "divide by zero / overflow / invalid value
# encountered in matmul" warnings even for a plain random-normal matrix product; the results are finite.
# Checked: the Ridge inputs here have no extreme values (volume <= 790, vol_per_carat 44-351).
warnings.filterwarnings("ignore", message=r".*encountered in matmul", category=RuntimeWarning)


def log(msg: str) -> None:
    print(f"[{time.time() - T0:6.1f}s] {msg}", flush=True)


# --------------------------------------------------------------------------- data


def load_and_split(csv: Path):
    raw = pd.read_csv(csv)
    raw = raw.drop(columns=[c for c in raw.columns if c.startswith("Unnamed")])
    bad = (raw[["x", "y", "z"]] <= 0).any(axis=1) | (raw[["x", "y", "z"]] > 30).any(axis=1)
    clean = raw.loc[~bad].reset_index(drop=True)
    tr, te = train_test_split(np.arange(len(clean)), test_size=0.2, random_state=SEED)
    assert len(clean) == 53_917, len(clean)
    assert len(tr) == 43_133 and len(te) == 10_784, (len(tr), len(te))
    train = clean.iloc[tr].reset_index(drop=True)
    test = clean.iloc[te].reset_index(drop=True)
    return train, test


def ordinal(df: pd.DataFrame) -> pd.DataFrame:
    out = df[ALL_X].copy()
    out["cut"] = out["cut"].map({k: i for i, k in enumerate(CUT)}).astype(int)
    out["color"] = out["color"].map({k: i for i, k in enumerate(COLOR)}).astype(int)
    out["clarity"] = out["clarity"].map({k: i for i, k in enumerate(CLARITY)}).astype(int)
    return out


FEATURE_GROUPS = {
    "log_carat": ["log_carat"],
    "volume_density": ["volume", "vol_per_carat"],
    "lw_ratio": ["lw_ratio"],
    "magic_weights": [f"magic_{t:.1f}" for t in MAGIC],
}


def engineer(df: pd.DataFrame, groups: list[str]) -> pd.DataFrame:
    """Ordinal base frame plus the chosen engineered groups (computed row by row, no fitting)."""
    X = ordinal(df)
    if "log_carat" in groups:
        X["log_carat"] = np.log(df["carat"].to_numpy())
    if "volume_density" in groups:
        vol = (df["x"] * df["y"] * df["z"]).to_numpy()
        X["volume"] = vol
        X["vol_per_carat"] = vol / df["carat"].to_numpy()  # ~ 1/density; shape/spread check
    if "lw_ratio" in groups:
        a, b = df["x"].to_numpy(), df["y"].to_numpy()
        X["lw_ratio"] = np.maximum(a, b) / np.minimum(a, b)
    if "magic_weights" in groups:
        c = df["carat"].to_numpy()
        for t in MAGIC:
            X[f"magic_{t:.1f}"] = ((c >= t - 1e-9) & (c < t + MAGIC_WINDOW - 1e-9)).astype(int)
    return X


# --------------------------------------------------------------------------- metrics


def metrics(y, p) -> dict:
    y = np.asarray(y, float)
    p = np.asarray(p, float)
    e = y - p
    return {
        "rmse": float(np.sqrt(np.mean(e**2))),
        "mae": float(np.mean(np.abs(e))),
        "mape": float(np.mean(np.abs(e) / y) * 100),
        "r2": float(1 - np.sum(e**2) / np.sum((y - y.mean()) ** 2)),
    }


BANDS = [(0, 1000, "<1k"), (1000, 2500, "1k-2.5k"), (2500, 5000, "2.5k-5k"), (5000, 10000, "5k-10k"), (10000, 10**9, "10k+")]


def band_mape(y, p) -> dict:
    y = np.asarray(y, float)
    p = np.asarray(p, float)
    out = {}
    for lo, hi, name in BANDS:
        m = (y >= lo) & (y < hi)
        out[name] = {"n": int(m.sum()), "mape": float(np.mean(np.abs(y[m] - p[m]) / y[m]) * 100)}
    return out


# --------------------------------------------------------------------------- CV harness


def folds_for(n: int):
    return list(KFold(n_splits=5, shuffle=True, random_state=SEED).split(np.arange(n)))


CV_WORKERS = 5  # folds run in parallel
CV_THREADS = 2  # threads per fold model


def _limit_threads(m):
    """Cap a model's own threads so 5 parallel folds don't oversubscribe the CPU."""
    params = m.get_params()
    if "n_jobs" in params:
        m.set_params(n_jobs=CV_THREADS)
    if "thread_count" in params:
        m.set_params(thread_count=CV_THREADS)
    return m


def _fit_fold(make, X, target, tr, va, smear, fit_kw):
    from threadpoolctl import threadpool_limits

    warnings.filterwarnings("ignore", message=r".*encountered in matmul", category=RuntimeWarning)  # see top
    with threadpool_limits(limits=CV_THREADS):
        m = _limit_threads(make())
        m.fit(X.iloc[tr], target[tr], **fit_kw)
        if smear == "oob":
            res = target[tr] - m.oob_prediction_
        elif smear == "train":
            res = target[tr] - m.predict(X.iloc[tr])
        else:
            res = None
        s = float(np.mean(np.exp(res))) if res is not None else 1.0
        return m.predict(X.iloc[va]), s


def _run_folds(make, X, target, folds, smear, fit_kw=None):
    from joblib import Parallel, delayed

    return Parallel(n_jobs=CV_WORKERS)(delayed(_fit_fold)(make, X, target, tr, va, smear, fit_kw or {}) for tr, va in folds)


def _pack(y, folds, oof_usd, oof_log=None):
    fr = [metrics(y[va], oof_usd[va])["rmse"] for _, va in folds]
    fm = [metrics(y[va], oof_usd[va])["mape"] for _, va in folds]
    out = {
        "oof_usd": oof_usd,
        "cv_rmse": float(np.mean(fr)),
        "cv_rmse_sd": float(np.std(fr, ddof=1)),
        "cv_mape": float(np.mean(fm)),
        "cv_mape_sd": float(np.std(fm, ddof=1)),
        "fold_rmse": fr,
    }
    if oof_log is not None:
        out["oof_log"] = oof_log
    return out


def cv_log_model(make, X, y, folds, smear="train", fit_kw=None):
    """5-fold CV of a model fit on log(price), back-transformed with Duan smearing.

    smear="train": smearing factor from the fold-training residuals (boosting).
    smear="oob":   from the forest's out-of-bag residuals on the fold-training rows.
    Returns out-of-fold log predictions (unsmeared), OOF dollar predictions and fold scores.
    """
    ylog = np.log(y)
    oof_log = np.zeros(len(y))
    oof_usd = np.zeros(len(y))
    for (tr, va), (p, s) in zip(folds, _run_folds(make, X, ylog, folds, smear, fit_kw)):
        oof_log[va] = p
        oof_usd[va] = np.exp(p) * s
    return _pack(y, folds, oof_usd, oof_log)


def cv_dollar_model(make, X, y, folds):
    """5-fold CV of a model fit directly on price (the team's baselines)."""
    oof = np.zeros(len(y))
    for (tr, va), (p, _) in zip(folds, _run_folds(make, X, y, folds, None)):
        oof[va] = p
    return _pack(y, folds, oof)


def summary(r: dict) -> dict:
    return {k: v for k, v in r.items() if k not in ("oof_log", "oof_usd")}


# --------------------------------------------------------------------------- magic weights


def magic_weight_evidence(train: pd.DataFrame) -> list[dict]:
    """Median price per carat just below vs at/just above each round weight (training rows)."""
    c = train["carat"].to_numpy()
    ppc = (train["price"] / train["carat"]).to_numpy()
    rows = []
    for t in MAGIC:
        below = (c >= t - 0.05 - 1e-9) & (c <= t - 0.01 + 1e-9)
        above = (c >= t - 1e-9) & (c <= t + 0.04 + 1e-9)
        mb, ma = float(np.median(ppc[below])), float(np.median(ppc[above]))
        rows.append(
            {
                "threshold": t,
                "below_range": f"{t - 0.05:.2f}-{t - 0.01:.2f}",
                "above_range": f"{t:.2f}-{t + 0.04:.2f}",
                "n_below": int(below.sum()),
                "n_above": int(above.sum()),
                "median_ppc_below": mb,
                "median_ppc_above": ma,
                "jump_pct": (ma / mb - 1) * 100,
                "median_carat_below": float(np.median(c[below])),
                "median_carat_above": float(np.median(c[above])),
            }
        )
    return rows


# --------------------------------------------------------------------------- feature study


def feature_study(train: pd.DataFrame, y: np.ndarray, folds) -> dict:
    """Judge each engineered group by 5-fold CV (team-setting boosting on log price, and a ridge)."""
    sets = {"base": []}
    for g in FEATURE_GROUPS:
        sets[f"+{g}"] = [g]
    sets["+all"] = list(FEATURE_GROUPS)
    out = {}
    for name, groups in sets.items():
        X = engineer(train, groups)
        hgb = cv_log_model(lambda: HistGradientBoostingRegressor(**TEAM_HGB), X, y, folds)
        # ridge on log price with one-hot grades: shows where the features matter for a linear model
        Xl = X.drop(columns=GRADES).join(pd.get_dummies(train[GRADES], drop_first=True).astype(float))
        if "log_carat" not in Xl:
            Xl["log_carat"] = np.log(train["carat"].to_numpy())  # keep the ridge sensible in every row
        ridge = cv_log_model(lambda: make_pipeline(StandardScaler(), Ridge(alpha=1.0)), Xl, y, folds)  # standardized, Ridge only
        out[name] = {
            "groups": groups,
            "hgb_cv_rmse": hgb["cv_rmse"],
            "hgb_cv_rmse_sd": hgb["cv_rmse_sd"],
            "hgb_cv_mape": hgb["cv_mape"],
            "ridge_cv_rmse": ridge["cv_rmse"],
            "ridge_cv_mape": ridge["cv_mape"],
        }
        log(f"features {name:16s} HGB RMSE {hgb['cv_rmse']:.1f} MAPE {hgb['cv_mape']:.2f} | ridge RMSE {ridge['cv_rmse']:.1f} MAPE {ridge['cv_mape']:.2f}")
    return out


# --------------------------------------------------------------------------- candidate models


def monotone_cst(cols) -> list[int]:
    """+1 for carat (and log carat), color and clarity; cut and everything else unconstrained."""
    up = {"carat", "log_carat", "color", "clarity"}
    return [1 if c in up else 0 for c in cols]


def to_catboost_frame(train: pd.DataFrame, X: pd.DataFrame) -> pd.DataFrame:
    Xc = X.copy()
    for g in GRADES:
        Xc[g] = train[g].astype(str).to_numpy()
    return Xc


def make_hgb_mono(cols):
    cst = monotone_cst(cols)

    def make(p):
        return lambda: HistGradientBoostingRegressor(random_state=SEED, monotonic_cst=cst, early_stopping=False, **p)

    return make


def make_lgbm(p):
    import lightgbm as lgb

    return lambda: lgb.LGBMRegressor(random_state=SEED, n_jobs=-1, verbose=-1, subsample_freq=1, **p)


def make_xgb(p):
    import xgboost as xgb

    return lambda: xgb.XGBRegressor(random_state=SEED, n_jobs=-1, tree_method="hist", **p)


def make_cat(p):
    from catboost import CatBoostRegressor

    return lambda: CatBoostRegressor(random_seed=SEED, verbose=0, thread_count=-1, cat_features=GRADES, **p)


def spaces(rng_seed=SEED) -> dict:
    from scipy.stats import loguniform, randint, uniform

    return {
        "HGB monotone": {
            "learning_rate": loguniform(0.03, 0.15),
            "max_iter": randint(300, 1201),
            "max_leaf_nodes": [15, 31, 63, 127],
            "max_depth": [None, 6, 8, 10],
            "min_samples_leaf": [10, 20, 40],
            "l2_regularization": [0.0, 0.1, 1.0],
        },
        "LightGBM": {
            "n_estimators": randint(300, 1501),
            "learning_rate": loguniform(0.02, 0.1),
            "num_leaves": [15, 31, 63, 127],
            "min_child_samples": [10, 20, 40],
            "subsample": uniform(0.7, 0.3),
            "colsample_bytree": uniform(0.6, 0.4),
            "reg_lambda": [0.0, 1.0, 5.0],
        },
        "XGBoost": {
            "n_estimators": randint(300, 1501),
            "learning_rate": loguniform(0.02, 0.1),
            "max_depth": [4, 6, 8, 10],
            "min_child_weight": [1, 3, 10],
            "subsample": uniform(0.7, 0.3),
            "colsample_bytree": uniform(0.6, 0.4),
            "reg_lambda": [0.0, 1.0, 5.0],
        },
        "CatBoost": {
            "iterations": randint(400, 1201),
            "learning_rate": loguniform(0.04, 0.15),
            "depth": [4, 6, 8],
            "l2_leaf_reg": [1.0, 3.0, 10.0],
        },
    }


def clean_params(p: dict) -> dict:
    out = {}
    for k, v in p.items():
        if isinstance(v, (np.integer,)):
            v = int(v)
        elif isinstance(v, (np.floating, float)):
            v = float(v)
        out[k] = v
    return out


def random_search(name, maker, space, X, y, folds, n_iter):
    from sklearn.model_selection import ParameterSampler

    trials = []
    best = None
    for i, p in enumerate(ParameterSampler(space, n_iter=n_iter, random_state=SEED)):
        p = clean_params(p)
        t = time.time()
        r = cv_log_model(maker(p), X, y, folds)
        trials.append({"params": p, "cv_rmse": r["cv_rmse"], "cv_mape": r["cv_mape"], "sec": time.time() - t})
        log(f"{name} {i + 1}/{n_iter} RMSE {r['cv_rmse']:.1f} MAPE {r['cv_mape']:.2f} ({time.time() - t:.0f}s) {p}")
        if best is None or r["cv_rmse"] < best[1]["cv_rmse"]:
            best = (p, r)
    return {"best_params": best[0], "cv": best[1], "trials": trials}


# --------------------------------------------------------------------------- stacking


def fit_meta(Z: np.ndarray, ylog: np.ndarray):
    """Non-negative linear meta-learner on log predictions (with intercept)."""
    from sklearn.linear_model import LinearRegression

    return LinearRegression(positive=True).fit(Z, ylog)


def cv_stack(Z: np.ndarray, y: np.ndarray, folds) -> dict:
    """CV of the meta-learner on the base models' OOF log predictions (same folds).

    Smearing factor per fold = mean exp(residual) of the meta fit on its training folds; those
    residuals are already out-of-fold for the base models.
    """
    ylog = np.log(y)
    oof_log = np.zeros(len(y))
    oof_usd = np.zeros(len(y))
    fr, fm = [], []
    for tr, va in folds:
        meta = fit_meta(Z[tr], ylog[tr])
        s = float(np.mean(np.exp(ylog[tr] - meta.predict(Z[tr]))))
        oof_log[va] = meta.predict(Z[va])
        oof_usd[va] = np.exp(oof_log[va]) * s
        mm = metrics(y[va], oof_usd[va])
        fr.append(mm["rmse"])
        fm.append(mm["mape"])
    return {
        "oof_log": oof_log,
        "oof_usd": oof_usd,
        "cv_rmse": float(np.mean(fr)),
        "cv_rmse_sd": float(np.std(fr, ddof=1)),
        "cv_mape": float(np.mean(fm)),
        "cv_mape_sd": float(np.std(fm, ddof=1)),
        "fold_rmse": fr,
    }


# --------------------------------------------------------------------------- figures

INK, GREY, ACCENT = "#141414", "#6E6E6E", "#E4472B"


def _plt():
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update(
        {
            "font.family": "Arial",
            "font.size": 9,
            "text.color": INK,
            "axes.labelcolor": INK,
            "axes.edgecolor": GREY,
            "xtick.color": INK,
            "ytick.color": INK,
            "figure.facecolor": "white",
            "axes.facecolor": "white",
            "savefig.facecolor": "white",
            "axes.spines.top": False,
            "axes.spines.right": False,
            "savefig.dpi": 200,
        }
    )
    return plt


def plot_magic(magic, path):
    plt = _plt()
    fig, ax = plt.subplots(figsize=(6.2, 3.2))
    xs = np.arange(len(magic))
    w = 0.36
    below = [r["median_ppc_below"] for r in magic]
    above = [r["median_ppc_above"] for r in magic]
    ax.bar(xs - w / 2, below, w, color=GREY, label="just below (t-0.05 to t-0.01 ct)")
    ax.bar(xs + w / 2, above, w, color=ACCENT, label="at or just above (t to t+0.04 ct)")
    for i, r in enumerate(magic):
        ax.text(xs[i] + w / 2, above[i], f"{r['jump_pct']:+.0f}%", ha="center", va="bottom", fontsize=8, color=INK)
    ax.set_xticks(xs, [f"{r['threshold']:.1f} ct" for r in magic])
    ax.set_ylabel("Median price per carat ($)")
    ax.set_title("Round-weight premium (training rows)", loc="left", fontsize=10, color=INK)
    ax.legend(frameon=False, fontsize=8, loc="upper left")
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def plot_comparison(test_res, cv_res, best, path):
    plt = _plt()
    names = sorted(test_res, key=lambda k: test_res[k]["rmse"], reverse=True)
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 3.4), sharey=True)
    for ax, key, lab, fmt in [(axes[0], "rmse", "Test RMSE ($)", "{:.0f}"), (axes[1], "mape", "Test MAPE (%)", "{:.2f}")]:
        vals = [test_res[k][key] for k in names]
        cols = [ACCENT if k == best else (INK if k.startswith("Team") else GREY) for k in names]
        ax.barh(names, vals, color=cols)
        for i, v in enumerate(vals):
            ax.text(v, i, " " + fmt.format(v), va="center", fontsize=7.5, color=INK)
        lo = min(vals) * 0.9
        ax.set_xlim(lo, max(vals) * 1.04)
        tb = test_res["Team boosting ($ target)"][key]
        ax.axvline(tb, color=INK, lw=0.8, ls="--")
        ax.set_xlabel(lab)
    axes[0].tick_params(axis="y", labelsize=7.5)
    fig.suptitle("Stronger models vs team baselines (black; dashed = team boosting); accent = CV-selected", x=0.01, ha="left", fontsize=9, color=INK)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def plot_importance(imp, best, path):
    plt = _plt()
    fig, ax = plt.subplots(figsize=(6.2, 3.2))
    names = list(imp)[::-1]
    vals = [imp[k]["rmse_increase"] for k in names]
    ax.barh(names, vals, color=[ACCENT if k == list(imp)[0] else GREY for k in names])
    ax.set_xscale("symlog", linthresh=10)
    ax.set_xlabel("Increase in test RMSE when the column is shuffled ($, symlog)")
    ax.set_title(f"Permutation importance: {best}", loc="left", fontsize=10, color=INK)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", default="analysis/diamonds.csv")
    ap.add_argument("--out", default="analysis/extensions/out_models")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--fast", action="store_true", help="6 random-search configurations per library")
    mode.add_argument("--full", action="store_true", help="25 configurations per library (default: 15)")
    args = ap.parse_args()
    args.n_iter = 6 if args.fast else (25 if args.full else 15)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    train, test = load_and_split(Path(args.csv))
    y_tr = train["price"].to_numpy(float)
    log(f"split {len(train)} / {len(test)}")
    folds = folds_for(len(train))

    magic = magic_weight_evidence(train)
    for r in magic:
        log(f"magic {r['below_range']} vs {r['above_range']}: ${r['median_ppc_below']:.0f} -> ${r['median_ppc_above']:.0f} per ct ({r['jump_pct']:+.1f}%)")
    feats = feature_study(train, y_tr, folds)
    # feature set chosen by HGB CV RMSE only
    chosen = min(feats, key=lambda k: feats[k]["hgb_cv_rmse"])
    groups = feats[chosen]["groups"]
    log(f"chosen feature set: {chosen} {groups}")
    X_tr = engineer(train, groups)
    Xc_tr = to_catboost_frame(train, X_tr)

    # team baselines, CV on the same folds (dollar target, team settings)
    cv_res = {}
    cv_res["Team boosting ($ target)"] = cv_dollar_model(lambda: HistGradientBoostingRegressor(**TEAM_HGB), ordinal(train), y_tr, folds)
    cv_res["Team forest ($ target)"] = cv_dollar_model(lambda: RandomForestRegressor(**TEAM_RF), ordinal(train), y_tr, folds)
    cv_res["Boosting, log target (team settings)"] = cv_log_model(lambda: HistGradientBoostingRegressor(**TEAM_HGB), X_tr, y_tr, folds)
    cv_res["Forest, log target (team settings)"] = cv_log_model(
        lambda: RandomForestRegressor(oob_score=True, **TEAM_RF), X_tr, y_tr, folds, smear="oob"
    )
    for k in list(cv_res):
        log(f"CV {k}: RMSE {cv_res[k]['cv_rmse']:.1f} MAPE {cv_res[k]['cv_mape']:.2f}")

    sp = spaces()
    makers = {
        "HGB monotone": (make_hgb_mono(list(X_tr.columns)), X_tr),
        "LightGBM": (make_lgbm, X_tr),
        "XGBoost": (make_xgb, X_tr),
        "CatBoost": (make_cat, Xc_tr),
    }
    tuned = {}
    for name, (maker, X) in makers.items():
        try:
            tuned[name] = random_search(name, maker, sp[name], X, y_tr, folds, args.n_iter)
            cv_res[name] = tuned[name]["cv"]
        except ImportError as e:  # library not available on this machine
            log(f"skip {name}: {e}")
            tuned[name] = {"skipped": str(e)}

    # stacked ensemble on the best 4 log-target base models by CV RMSE
    log_models = [k for k in cv_res if "oof_log" in cv_res[k]]
    bases = sorted(log_models, key=lambda k: cv_res[k]["cv_rmse"])[:4]
    Z = np.column_stack([cv_res[k]["oof_log"] for k in bases])
    cv_res["Stacked ensemble"] = cv_stack(Z, y_tr, folds)
    meta = fit_meta(Z, np.log(y_tr))
    stack_info = {
        "bases": bases,
        "weights": dict(zip(bases, map(float, meta.coef_))),
        "intercept": float(meta.intercept_),
        "smear": float(np.mean(np.exp(np.log(y_tr) - meta.predict(Z)))),
    }
    log(f"stack bases {bases} weights {stack_info['weights']} -> CV RMSE {cv_res['Stacked ensemble']['cv_rmse']:.1f} MAPE {cv_res['Stacked ensemble']['cv_mape']:.2f}")

    # ---- selection, by CV only, locked before any test row is used
    candidates = [k for k in cv_res if not k.startswith("Team")]
    ranked = sorted(candidates, key=lambda k: cv_res[k]["cv_rmse"])
    best = ranked[0]
    best_single = next(k for k in ranked if k != "Stacked ensemble")
    selection = {"rule": "lowest mean 5-fold CV RMSE (dollars) on training rows", "ranking": ranked, "final": best, "best_single": best_single}
    log(f"selected by CV: final={best}, best single={best_single}")

    # ---- refit on all training rows and score every candidate once on test
    Xte_ord = ordinal(test)
    y_te = test["price"].to_numpy(float)
    ylog_tr = np.log(y_tr)
    params = {k: tuned[k]["best_params"] for k in tuned if "best_params" in tuned[k]}

    def frame_for(name, df):
        X = engineer(df, groups)
        return to_catboost_frame(df, X) if name == "CatBoost" else X

    makers_final = {
        "Boosting, log target (team settings)": lambda: HistGradientBoostingRegressor(**TEAM_HGB),
        "Forest, log target (team settings)": lambda: RandomForestRegressor(**TEAM_RF),
        "HGB monotone": lambda: make_hgb_mono(list(X_tr.columns))(params["HGB monotone"])(),
        "LightGBM": lambda: make_lgbm(params["LightGBM"])(),
        "XGBoost": lambda: make_xgb(params["XGBoost"])(),
        "CatBoost": lambda: make_cat(params["CatBoost"])(),
    }
    fitted = {}  # name -> (model, smear)
    for name in log_models:
        t = time.time()
        m = makers_final[name]()
        Xf = frame_for(name, train)
        m.fit(Xf, ylog_tr)
        if name.startswith("Forest"):
            s = float(np.mean(np.exp(ylog_tr - cv_res[name]["oof_log"])))  # out-of-fold residuals
        else:
            s = float(np.mean(np.exp(ylog_tr - m.predict(Xf))))  # training residuals
        fitted[name] = (m, s)
        log(f"refit {name} smear {s:.4f} ({time.time() - t:.0f}s)")

    def predict_log(name, df):
        return fitted[name][0].predict(frame_for(name, df))

    def predict_usd(name, df):
        if name == "Stacked ensemble":
            Zt = np.column_stack([predict_log(b, df) for b in bases])
            return np.exp(meta.predict(Zt)) * stack_info["smear"]
        return np.exp(predict_log(name, df)) * fitted[name][1]

    team_boost = HistGradientBoostingRegressor(**TEAM_HGB).fit(ordinal(train), y_tr)
    team_rf = RandomForestRegressor(**TEAM_RF).fit(ordinal(train), y_tr)
    test_pred = {
        "Team boosting ($ target)": team_boost.predict(Xte_ord),
        "Team forest ($ target)": team_rf.predict(Xte_ord),
    }
    for name in candidates:
        test_pred[name] = predict_usd(name, test)
    test_res = {k: {**metrics(y_te, p), "bands": band_mape(y_te, p)} for k, p in test_pred.items()}
    for k, v in test_res.items():
        log(f"TEST {k:40s} RMSE {v['rmse']:.1f} MAE {v['mae']:.1f} MAPE {v['mape']:.2f} R2 {v['r2']:.4f}")

    # ---- bootstrap: CIs and paired difference vs team boosting
    rng = np.random.default_rng(SEED)
    n = len(y_te)
    compare = list(dict.fromkeys([best, best_single, "Team boosting ($ target)"]))
    boot = {k: {"rmse": [], "mape": []} for k in compare}
    for _ in range(1000):
        idx = rng.integers(0, n, n)
        for k in compare:
            mm = metrics(y_te[idx], test_pred[k][idx])
            boot[k]["rmse"].append(mm["rmse"])
            boot[k]["mape"].append(mm["mape"])
    ci = lambda a: [float(np.percentile(a, 2.5)), float(np.percentile(a, 97.5))]  # noqa: E731
    bootstrap = {"n_resamples": 1000, "ci": {}, "paired_vs_team_boosting": {}}
    for k in compare:
        bootstrap["ci"][k] = {"rmse_95ci": ci(boot[k]["rmse"]), "mape_95ci": ci(boot[k]["mape"])}
    tb = "Team boosting ($ target)"
    for k in compare:
        if k == tb:
            continue
        d_r = np.array(boot[k]["rmse"]) - np.array(boot[tb]["rmse"])
        d_m = np.array(boot[k]["mape"]) - np.array(boot[tb]["mape"])
        bootstrap["paired_vs_team_boosting"][k] = {
            "rmse_diff_point": test_res[k]["rmse"] - test_res[tb]["rmse"],
            "rmse_diff_95ci": ci(d_r),
            "share_resamples_better_rmse": float(np.mean(d_r < 0)),
            "mape_diff_point": test_res[k]["mape"] - test_res[tb]["mape"],
            "mape_diff_95ci": ci(d_m),
            "share_resamples_better_mape": float(np.mean(d_m < 0)),
        }
        log(f"paired {k} - team: RMSE {bootstrap['paired_vs_team_boosting'][k]['rmse_diff_point']:+.1f} CI {ci(d_r)}; MAPE CI {ci(d_m)}")

    # ---- permutation importance of the final model, on the test rows (after scoring, not used for any choice)
    base_rmse = test_res[best]["rmse"]
    base_mape = test_res[best]["mape"]
    prng = np.random.default_rng(SEED)
    imp = {}
    for col in ALL_X:
        dr, dm = [], []
        for _ in range(5):
            df = test.copy()
            df[col] = prng.permutation(df[col].to_numpy())  # derived features are recomputed from the permuted raw column
            p = predict_usd(best, df)
            mm = metrics(y_te, p)
            dr.append(mm["rmse"] - base_rmse)
            dm.append(mm["mape"] - base_mape)
        imp[col] = {"rmse_increase": float(np.mean(dr)), "rmse_increase_sd": float(np.std(dr)), "mape_increase": float(np.mean(dm))}
    imp = dict(sorted(imp.items(), key=lambda kv: -kv[1]["rmse_increase"]))
    log("importance: " + ", ".join(f"{k} +${v['rmse_increase']:.0f}" for k, v in imp.items()))

    results = {
        "runtime_note": None,
        "split": {"n_clean": len(train) + len(test), "n_train": len(train), "n_test": len(test)},
        "selection": selection,
        "stack": stack_info,
        "test": test_res,
        "bootstrap": bootstrap,
        "permutation_importance": {"model": best, "data": "test rows, 5 repeats, raw columns permuted and engineered features recomputed", "metric": "increase in test RMSE ($) and MAPE (pts)", "values": imp},
        "magic_weights": magic,
        "feature_study": feats,
        "chosen_feature_set": {"name": chosen, "groups": groups, "columns": list(X_tr.columns)},
        "cv": {k: summary(v) for k, v in cv_res.items()},
        "tuning": {k: {kk: vv for kk, vv in v.items() if kk != "cv"} for k, v in tuned.items()},
    }
    results["runtime_note"] = f"{time.time() - T0:.0f} s, n_iter={args.n_iter} per library"
    json.dump(results, open(out / "stronger_models_results.json", "w"), indent=2)
    plot_magic(magic, out / "magic_weights.png")
    plot_comparison(test_res, cv_res, best, out / "model_comparison.png")
    plot_importance(imp, best, out / "permutation_importance.png")
    log(f"done in {time.time() - T0:.0f}s")


if __name__ == "__main__":
    main()
