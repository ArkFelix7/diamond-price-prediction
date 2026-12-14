"""Price-range extensions to the team's diamond price study.

Author: Aarya Shah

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

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import joblib
import numpy as np
import pandas as pd
from sklearn.inspection import partial_dependence
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.model_selection import KFold, train_test_split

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


ALPHA = 0.10


def conformal_quantile(scores, alpha: float = ALPHA) -> float:
    """The ceil((n+1)(1-alpha))-th smallest calibration score (clipped to n)."""
    scores = np.sort(np.asarray(scores, float))
    n = len(scores)
    k = min(int(np.ceil((n + 1) * (1 - alpha))), n)
    return float(scores[k - 1])


def interval_report(y, lo, hi) -> dict:
    """Coverage and median width (in % of listed price and in $), overall and by band."""
    y, lo, hi = (np.asarray(a, float) for a in (y, lo, hi))
    inside = (y >= lo) & (y <= hi)
    width = hi - lo
    bands = band_of(y)

    def summary(m):
        return {
            "n": int(m.sum()),
            "coverage": float(inside[m].mean()),
            "median_width_pct": float(np.median(width[m] / y[m]) * 100),
            "median_width_usd": float(np.median(width[m])),
        }

    return {"overall": summary(np.ones_like(y, bool)), "by_band": {b: summary(bands == b) for b in BAND_LABELS}}


def cqr(X_fit, ly_fit, X_cal, ly_cal, X_new, alpha: float = ALPHA):
    """CQR on log price: quantile boosting at alpha/2 and 1-alpha/2, conformal correction E.

    Returns (q_lo model, q_hi model, E, lo_log, hi_log) where lo/hi are for X_new."""
    q_lo = HistGradientBoostingRegressor(loss="quantile", quantile=alpha / 2, **BOOST_PARAMS).fit(X_fit, ly_fit)
    q_hi = HistGradientBoostingRegressor(loss="quantile", quantile=1 - alpha / 2, **BOOST_PARAMS).fit(X_fit, ly_fit)
    E = conformal_quantile(np.maximum(q_lo.predict(X_cal) - ly_cal, ly_cal - q_hi.predict(X_cal)), alpha)
    return q_lo, q_hi, E, q_lo.predict(X_new) - E, q_hi.predict(X_new) + E


def price_ranges(train, test, fit_pos, cal_pos, pred_point) -> tuple[dict, dict]:
    """Task 3: 90% ranges from split conformal (log scale) and CQR."""
    Xtr, Xte = ordinal_frame(train, ALL_X), ordinal_frame(test, ALL_X)
    ly_tr = np.log(train["price"].to_numpy(float))
    y_te = test["price"].to_numpy(float)
    X_fit, ly_fit = Xtr.iloc[fit_pos], ly_tr[fit_pos]
    X_cal, ly_cal = Xtr.iloc[cal_pos], ly_tr[cal_pos]
    res = {"alpha": ALPHA, "n_cal": int(len(cal_pos))}

    # (a) split conformal: absolute log residual, fixed half-width
    mean_model = HistGradientBoostingRegressor(**BOOST_PARAMS).fit(X_fit, ly_fit)
    s = conformal_quantile(np.abs(ly_cal - mean_model.predict(X_cal)))
    p_te = mean_model.predict(Xte)
    lo_a, hi_a = np.exp(p_te - s), np.exp(p_te + s)
    res["split_conformal"] = {
        "s_log": s,
        "half_width_up_pct": float((np.exp(s) - 1) * 100),
        "half_width_down_pct": float((1 - np.exp(-s)) * 100),
        **interval_report(y_te, lo_a, hi_a),
    }

    # (b) CQR, Romano et al. 2019
    _, _, E, lo_log, hi_log = cqr(X_fit, ly_fit, X_cal, ly_cal, Xte, ALPHA)
    lo_b, hi_b = np.exp(lo_log), np.exp(hi_log)
    res["cqr"] = {"correction_log": E, **interval_report(y_te, lo_b, hi_b)}

    # does the width track difficulty? point-model MAPE by quartile of log width
    log_width = hi_log - lo_log
    quart = pd.qcut(log_width, 4, labels=["Q1 (narrowest)", "Q2", "Q3", "Q4 (widest)"])
    ape = np.abs(y_te - pred_point) / y_te * 100
    res["cqr"]["point_mape_by_width_quartile"] = {
        str(q): float(ape[np.asarray(quart == q)].mean()) for q in quart.categories
    }

    for name in ("split_conformal", "cqr"):
        r = res[name]
        bands = ", ".join(f"{b} {r['by_band'][b]['coverage']:.3f}" for b in BAND_LABELS)
        log(f"{name}: coverage {r['overall']['coverage']:.3f} ({bands})")
    log(f"split conformal half-width +{res['split_conformal']['half_width_up_pct']:.1f}%")
    log("CQR width % by band: " + ", ".join(f"{b} {res['cqr']['by_band'][b]['median_width_pct']:.1f}" for b in BAND_LABELS))
    log("point MAPE by width quartile: " + ", ".join(f"{v:.2f}" for v in res["cqr"]["point_mape_by_width_quartile"].values()))
    ranges = {"lo": lo_b, "hi": hi_b, "lo_split": lo_a, "hi_split": hi_a,
              "mean_model": mean_model, "cal_abs_resid": np.abs(ly_cal - mean_model.predict(X_cal)), "p_te_log": p_te}
    return res, ranges


CARAT_BINS = [0, 0.5, 1, 1.5, 2, 6]
CARAT_LABELS = ["(0,0.5]", "(0.5,1]", "(1,1.5]", "(1.5,2]", "(2,6]"]


def listing_review(test, ranges, pred_point) -> dict:
    """Task 4: flag a test stone when its listed price falls outside its CQR range."""
    y = test["price"].to_numpy(float)
    lo, hi = ranges["lo"], ranges["hi"]
    above, below = y > hi, y < lo
    flagged = above | below
    res = {
        "n_test": int(len(y)),
        "n_flagged": int(flagged.sum()),
        "share_flagged": float(flagged.mean()),
        "n_above": int(above.sum()),
        "n_below": int(below.sum()),
    }
    cbin = pd.cut(test["carat"], CARAT_BINS, labels=CARAT_LABELS)
    res["flag_rate_by_carat"] = {
        str(b): {"n": int((cbin == b).sum()), "flag_rate": float(flagged[np.asarray(cbin == b)].mean())}
        for b in CARAT_LABELS
    }
    implied = 200 * test["z"] / (test["x"] + test["y"])
    off = np.asarray((test["depth"] - implied).abs() > 5)
    res["depth_inconsistent"] = {
        "n": int(off.sum()),
        "n_flagged": int(flagged[off].sum()),
        "flag_rate": float(flagged[off].mean()),
        "flag_rate_others": float(flagged[~off].mean()),
    }
    # relative gap: how far outside the range, as a share of the nearer range edge
    gap = np.where(above, y / hi - 1, np.where(below, 1 - y / lo, 0.0))
    top = np.argsort(-gap)[:5]
    res["largest_gaps"] = [
        {
            "carat": float(test["carat"].iloc[i]),
            "cut": test["cut"].iloc[i],
            "color": test["color"].iloc[i],
            "clarity": test["clarity"].iloc[i],
            "price": int(y[i]),
            "fitted": float(pred_point[i]),
            "range_lo": float(lo[i]),
            "range_hi": float(hi[i]),
            "side": "above" if above[i] else "below",
            "relative_gap_pct": float(gap[i] * 100),
        }
        for i in top
    ]
    log(f"flagged {res['n_flagged']} ({res['share_flagged']*100:.1f}%): {res['n_above']} above, {res['n_below']} below")
    log("flag rate by carat: " + ", ".join(f"{k} {v['flag_rate']*100:.1f}%" for k, v in res["flag_rate_by_carat"].items()))
    d = res["depth_inconsistent"]
    log(f"depth-inconsistent rows: {d['n_flagged']}/{d['n']} flagged ({d['flag_rate']*100:.1f}%)")
    for r in res["largest_gaps"]:
        log(f"  {r['carat']:.2f}ct {r['cut']} {r['color']} {r['clarity']} ${r['price']:,} fitted ${r['fitted']:,.0f} "
            f"range ${r['range_lo']:,.0f}-${r['range_hi']:,.0f} ({r['side']}, {r['relative_gap_pct']:.0f}%)")
    return res


CARATS = [0.5, 1.0, 1.5, 2.0]
FIXED = {"cut": "Ideal", "color": "G", "depth": 62.0, "table": 58.0}


def clarity_by_carat(train) -> dict:
    """Task 5: buyer-feature boosting (dollar target), clarity curves at four weights."""
    Xb = ordinal_frame(train, BUYER)
    model = HistGradientBoostingRegressor(**BOOST_PARAMS).fit(Xb, train["price"])
    curves, span = {}, {}
    for c in CARATS:
        grid = pd.DataFrame([{"carat": c, **FIXED, "clarity": g} for g in CLARITY])[BUYER]
        pred = model.predict(ordinal_frame(grid, BUYER))
        curves[str(c)] = {g: float(v) for g, v in zip(CLARITY, pred)}
        span[str(c)] = float(pred[-1] - pred[0])
    res = {"fixed": FIXED, "curves": curves, "span_I1_to_IF": span,
           "catalog_max_price": int(train["price"].max())}

    # optional: one-way partial dependence on clarity with carat held at each value,
    # averaging over the training rows' other features (sklearn partial_dependence)
    pdp = {}
    for c in CARATS:
        Xc = Xb.astype(float)  # float dtypes avoid sklearn's integer-column PDP warning
        Xc["carat"] = c
        pd_res = partial_dependence(model, Xc, ["clarity"], kind="average", method="brute",
                                    custom_values={"clarity": np.arange(len(CLARITY))})
        vals = pd_res["average"][0]
        grid_vals = pd_res["grid_values"][0]
        pdp[str(c)] = {CLARITY[int(g)]: float(v) for g, v in zip(grid_vals, vals)}
    res["partial_dependence_clarity"] = pdp
    res["pdp_span_I1_to_IF"] = {c: v["IF"] - v["I1"] for c, v in pdp.items()}
    log("I1->IF span at Ideal/G/62/58: " + ", ".join(f"{c}ct ${v:,.0f}" for c, v in span.items()))
    log("PDP I1->IF span: " + ", ".join(f"{c}ct ${v:,.0f}" for c, v in res["pdp_span_I1_to_IF"].items()))
    return res


PAPER, INK, GOLD, GREEN, MUTED, RED = "#f4f0e8", "#1c1915", "#8c6239", "#1f4d3a", "#8a8175", "#8c3b2a"
CURVE_COLORS = [MUTED, GOLD, GREEN, INK]


def setup_style() -> None:
    plt.rcParams.update({
        "font.family": "serif",
        "font.serif": ["DejaVu Serif", "Times New Roman", "Times"],
        "figure.facecolor": PAPER,
        "axes.facecolor": PAPER,
        "savefig.facecolor": PAPER,
        "savefig.dpi": 200,
        "axes.edgecolor": "#d9d0c4",
        "axes.labelcolor": INK,
        "axes.titlecolor": INK,
        "text.color": INK,
        "xtick.color": INK,
        "ytick.color": INK,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "font.size": 9,
        "legend.frameon": False,
    })


def plot_coverage(ax, ranges: dict, groups=BAND_LABELS, key="by_band", xlabel="Listed price band ($)") -> None:
    x = np.arange(len(groups))
    w = 0.38
    for off, name, label, color in ((-w / 2, "split_conformal", "Fixed band", MUTED), (w / 2, "cqr", "CQR", GREEN)):
        cov = [ranges[name][key][g]["coverage"] for g in groups]
        ax.bar(x + off, cov, w, color=color, label=label)
    ax.axhline(0.9, color=RED, ls="--", lw=1, label="90% target")
    ax.set_xticks(x, groups)
    ax.set_ylim(0.8, 1.0)
    ax.set_ylabel("Test coverage")
    ax.set_xlabel(xlabel)
    ax.legend(fontsize=7, loc="upper right", ncol=3)


def plot_clarity(ax, clar: dict) -> None:
    for c, color in zip(CARATS, CURVE_COLORS):
        vals = [clar["curves"][str(c)][g] for g in CLARITY]
        ax.plot(range(len(CLARITY)), vals, marker="o", ms=3, lw=1.6, color=color, label=f"{c} ct")
        ax.text(len(CLARITY) - 0.8, vals[-1], f"{c} ct", color=color, fontsize=7, va="center")
    ax.hlines(clar["catalog_max_price"], -0.4, len(CLARITY) - 1, color=RED, ls=":", lw=1)
    ax.text(0, clar["catalog_max_price"] * 1.01, f"catalog max ${clar['catalog_max_price']:,}",
            color=RED, fontsize=7, va="bottom")
    ax.set_xticks(range(len(CLARITY)), CLARITY)
    ax.set_xlabel("Clarity (worst to best)")
    ax.set_ylabel("Fitted price ($)")
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"${v/1000:g}k"))
    ax.set_ylim(0, clar["catalog_max_price"] * 1.12)
    ax.set_xlim(-0.4, len(CLARITY) - 0.1)


def make_figures(out: Path, results: dict, test, ranges, pred_point) -> None:
    setup_style()
    rng_res, clar = results["ranges"], results["clarity_by_carat"]
    # raw numbers behind each figure, so the slides can redraw them in their own style
    results["plot_data"] = {
        "coverage_by_band": {
            "bands": BAND_LABELS,
            "target": 0.9,
            "split_conformal": [rng_res["split_conformal"]["by_band"][b]["coverage"] for b in BAND_LABELS],
            "cqr": [rng_res["cqr"]["by_band"][b]["coverage"] for b in BAND_LABELS],
        },
        "clarity_by_carat": {
            "clarity": CLARITY,
            "fixed": FIXED,
            "catalog_max_price": clar["catalog_max_price"],
            "fitted": {str(c): [clar["curves"][str(c)][g] for g in CLARITY] for c in CARATS},
        },
    }

    fig, ax = plt.subplots(figsize=(6.2, 3.2))
    plot_coverage(ax, rng_res)
    ax.set_title("90% ranges: fixed band vs CQR, by listed price", fontsize=10)
    fig.tight_layout()
    fig.savefig(out / "coverage_by_band.png")
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(6.2, 3.2))
    plot_clarity(ax, clar)
    ax.set_title("Clarity is worth more on bigger stones (Ideal, G, depth 62, table 58)", fontsize=10)
    fig.tight_layout()
    fig.savefig(out / "clarity_by_carat.png")
    plt.close(fig)

    rng = np.random.default_rng(SEED)
    pick = rng.choice(len(test), 40, replace=False)
    pick = pick[np.argsort(pred_point[pick])]
    y = test["price"].to_numpy(float)[pick]
    lo, hi = ranges["lo"][pick], ranges["hi"][pick]
    outside = (y < lo) | (y > hi)
    xs = np.arange(len(pick))
    results["plot_data"]["ranges_example"] = [
        {"test_row": int(i), "carat": float(test["carat"].iloc[i]), "fitted": float(pred_point[i]),
         "lo": float(a), "hi": float(b), "listed": float(p), "outside": bool(o)}
        for i, a, b, p, o in zip(pick, lo, hi, y, outside)
    ]
    fig, ax = plt.subplots(figsize=(6.2, 3.2))
    ax.vlines(xs, lo, hi, color=GOLD, lw=2.2, alpha=0.75, label="CQR 90% range")
    ax.scatter(xs[~outside], y[~outside], s=12, color=GREEN, zorder=3, label="Listed price")
    ax.scatter(xs[outside], y[outside], s=30, color=RED, marker="x", zorder=4, label="Outside range")
    ax.set_yscale("log")
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"${v:,.0f}"))
    ax.set_xticks([])
    ax.set_xlabel("40 random test stones, sorted by fitted price")
    ax.set_ylabel("Price (log scale)")
    ax.legend(fontsize=7, loc="upper left")
    fig.tight_layout()
    fig.savefig(out / "ranges_example.png")
    plt.close(fig)

    fig, (a1, a2) = plt.subplots(1, 2, figsize=(7, 2.6))
    plot_coverage(a1, rng_res)
    a1.legend(fontsize=6, loc="upper right", ncol=3, handlelength=1.2, columnspacing=0.8)
    a1.set_title("(a) Coverage by price band", fontsize=9)
    plot_clarity(a2, clar)
    a2.set_title("(b) Fitted price by clarity", fontsize=9)
    for a in (a1, a2):
        a.tick_params(labelsize=7)
        a.xaxis.label.set_size(8)
        a.yaxis.label.set_size(8)
    a2.tick_params(axis="x", labelsize=6)
    fig.tight_layout()
    fig.savefig(out / "fig_extension_combined.png")
    plt.close(fig)
    log("figures written")


ALPHAS = [0.20, 0.10, 0.05]


def alpha_sweep(train, test, fit_pos, cal_pos, ranges) -> dict:
    """Item A: coverage and median width at nominal levels 80%, 90% and 95%.

    Split conformal reuses the fit-row mean model; CQR refits the quantile
    models at alpha/2 and 1-alpha/2 for each level."""
    Xtr, Xte = ordinal_frame(train, ALL_X), ordinal_frame(test, ALL_X)
    ly_tr = np.log(train["price"].to_numpy(float))
    y_te = test["price"].to_numpy(float)
    res = {}
    for a in ALPHAS:
        s = conformal_quantile(ranges["cal_abs_resid"], a)
        lo_s, hi_s = np.exp(ranges["p_te_log"] - s), np.exp(ranges["p_te_log"] + s)
        _, _, E, lo_log, hi_log = cqr(Xtr.iloc[fit_pos], ly_tr[fit_pos], Xtr.iloc[cal_pos], ly_tr[cal_pos], Xte, a)
        row = {"nominal": 1 - a}
        for name, lo, hi in (("split_conformal", lo_s, hi_s), ("cqr", np.exp(lo_log), np.exp(hi_log))):
            r = interval_report(y_te, lo, hi)
            row[name] = {"coverage": r["overall"]["coverage"],
                         "median_width_pct": r["overall"]["median_width_pct"],
                         "coverage_10k_plus": r["by_band"]["10k+"]["coverage"]}
        res[f"alpha_{a:.2f}"] = row
        log(f"alpha {a:.2f}: split cov {row['split_conformal']['coverage']:.3f} width {row['split_conformal']['median_width_pct']:.1f}% | "
            f"CQR cov {row['cqr']['coverage']:.3f} width {row['cqr']['median_width_pct']:.1f}%")
    return res


GROUPINGS = {"carat": CARAT_LABELS, "cut": CUT, "clarity": CLARITY}


def coverage_by_group(test, methods: dict) -> dict:
    """Item B: test coverage by carat bin, cut and clarity for each interval method.

    methods maps a method name to (lo, hi) arrays in dollars."""
    y = test["price"].to_numpy(float)
    keys = {
        "carat": np.asarray(pd.cut(test["carat"], CARAT_BINS, labels=CARAT_LABELS).astype(str)),
        "cut": test["cut"].to_numpy(),
        "clarity": test["clarity"].to_numpy(),
    }
    res = {}
    for gname, levels in GROUPINGS.items():
        res[gname] = {}
        for lev in levels:
            m = keys[gname] == lev
            res[gname][lev] = {"n": int(m.sum())}
            for name, (lo, hi) in methods.items():
                res[gname][lev][name] = float(((y[m] >= lo[m]) & (y[m] <= hi[m])).mean())
        log(f"coverage by {gname}: " + "; ".join(
            f"{lev} " + "/".join(f"{res[gname][lev][n]:.3f}" for n in methods) for lev in levels))
    return res


def plot_coverage_by_group(out: Path, groups: dict, methods: list[tuple[str, str, str]]) -> None:
    setup_style()
    fig, axes = plt.subplots(1, 3, figsize=(6.2, 3.2), sharey=True,
                             gridspec_kw={"width_ratios": [len(v) for v in GROUPINGS.values()]})
    w = 0.8 / len(methods)
    for ax, (gname, levels) in zip(axes, GROUPINGS.items()):
        x = np.arange(len(levels))
        for k, (name, label, color) in enumerate(methods):
            ax.bar(x + (k - (len(methods) - 1) / 2) * w, [groups[gname][lev][name] for lev in levels],
                   w, color=color, label=label)
        ax.axhline(0.9, color=RED, ls="--", lw=1)
        ticks = [lev.replace("(", "").replace("]", "").replace(",", "-") for lev in levels]
        ax.set_xticks(x, ticks, rotation=60, fontsize=6.5, ha="right", rotation_mode="anchor")
        ax.set_xlabel(gname.capitalize(), fontsize=8)
        ax.tick_params(axis="y", labelsize=7)
    axes[0].set_ylim(0.6, 1.0)
    axes[0].set_ylabel("Test coverage", fontsize=8)
    fig.legend(*axes[0].get_legend_handles_labels(), loc="upper right", ncol=len(methods), fontsize=6.5)
    fig.suptitle("90% range coverage by carat, cut and clarity (dashed: target)", fontsize=9, color=INK,
                 x=0.02, ha="left")
    fig.tight_layout()
    fig.align_xlabels(axes)
    fig.savefig(out / "coverage_by_group.png")
    plt.close(fig)


SIGMA_EPS = 1e-3  # floor on the predicted log-residual scale


def normalized_conformal(train, test, fit_pos, cal_pos, ranges) -> tuple[dict, tuple]:
    """Item C: normalized (locally weighted) split conformal on log price.

    A second boosting model predicts |log residual| from the features. Its
    training targets are out-of-fold residuals (5-fold on the fit rows), so
    it learns honest error sizes. Score = |r| / max(sigma_hat, eps); the range
    is exp(pred +/- q * sigma_hat)."""
    Xtr, Xte = ordinal_frame(train, ALL_X), ordinal_frame(test, ALL_X)
    ly_tr = np.log(train["price"].to_numpy(float))
    y_te = test["price"].to_numpy(float)
    X_fit, ly_fit = Xtr.iloc[fit_pos], ly_tr[fit_pos]
    X_cal, ly_cal = Xtr.iloc[cal_pos], ly_tr[cal_pos]

    oof = np.empty(len(fit_pos))
    for k_tr, k_va in KFold(n_splits=5, shuffle=True, random_state=SEED).split(X_fit):
        m = HistGradientBoostingRegressor(**BOOST_PARAMS).fit(X_fit.iloc[k_tr], ly_fit[k_tr])
        oof[k_va] = ly_fit[k_va] - m.predict(X_fit.iloc[k_va])
    sigma_model = HistGradientBoostingRegressor(**BOOST_PARAMS).fit(X_fit, np.abs(oof))

    mean_model = ranges["mean_model"]  # boosting on log price, fit rows (as in Task 3a)
    sig_cal = np.maximum(sigma_model.predict(X_cal), SIGMA_EPS)
    q = conformal_quantile(np.abs(ly_cal - mean_model.predict(X_cal)) / sig_cal)
    sig_te = np.maximum(sigma_model.predict(Xte), SIGMA_EPS)
    lo, hi = np.exp(ranges["p_te_log"] - q * sig_te), np.exp(ranges["p_te_log"] + q * sig_te)
    res = {"q": q, "eps": SIGMA_EPS, "median_sigma_test": float(np.median(sig_te)),
           "oof_mean_abs_resid": float(np.mean(np.abs(oof))), **interval_report(y_te, lo, hi)}
    bands = ", ".join(f"{b} {res['by_band'][b]['coverage']:.3f}" for b in BAND_LABELS)
    log(f"normalized conformal: q {q:.3f}, coverage {res['overall']['coverage']:.3f} ({bands})")
    log("normalized width % by band: " + ", ".join(f"{b} {res['by_band'][b]['median_width_pct']:.1f}" for b in BAND_LABELS))
    return res, (lo, hi)


MODEL_LIMIT_MB = 20


def fit_buyer_models(train, fit_pos, cal_pos) -> dict:
    """Item D: models a price calculator could use (no x, y, z).

    Point: log-price boosting on all training rows, Duan smearing from its
    training residuals. Range: CQR at alpha = 0.10, quantile models on the fit
    rows, correction E from the calibration rows."""
    Xb = ordinal_frame(train, BUYER)
    ly = np.log(train["price"].to_numpy(float))
    point = HistGradientBoostingRegressor(**BOOST_PARAMS).fit(Xb, ly)
    smear = float(np.mean(np.exp(ly - point.predict(Xb))))
    q_lo, q_hi, E, _, _ = cqr(Xb.iloc[fit_pos], ly[fit_pos], Xb.iloc[cal_pos], ly[cal_pos], Xb.iloc[:1], ALPHA)
    return {"features": BUYER, "cut": CUT, "color": COLOR, "clarity": CLARITY, "alpha": ALPHA,
            "point": point, "smearing": smear, "q_lo": q_lo, "q_hi": q_hi, "E": E}


def quote(bundle: dict, rows: pd.DataFrame) -> pd.DataFrame:
    """Point estimate and 90% range in dollars for rows with the buyer features."""
    X = ordinal_frame(rows, bundle["features"])
    return pd.DataFrame({
        "point": bundle["smearing"] * np.exp(bundle["point"].predict(X)),
        "lo": np.exp(bundle["q_lo"].predict(X) - bundle["E"]),
        "hi": np.exp(bundle["q_hi"].predict(X) + bundle["E"]),
    })


def buyer_ranges(out: Path, train, test, fit_pos, cal_pos) -> dict:
    bundle = fit_buyer_models(train, fit_pos, cal_pos)
    q = quote(bundle, test)
    y_te = test["price"].to_numpy(float)
    res = {"features": BUYER, "correction_log": bundle["E"], "smearing": bundle["smearing"],
           "point_metrics": metrics(y_te, q["point"]), **interval_report(y_te, q["lo"], q["hi"])}
    bands = ", ".join(f"{b} {res['by_band'][b]['coverage']:.3f}" for b in BAND_LABELS)
    log(f"buyer CQR: coverage {res['overall']['coverage']:.3f} ({bands}), "
        f"median width {res['overall']['median_width_pct']:.1f}% / ${res['overall']['median_width_usd']:,.0f}")

    # save the models only if they are small enough to commit
    models_dir = out / "models"
    models_dir.mkdir(exist_ok=True)
    path = models_dir / "buyer_cqr.joblib"
    joblib.dump(bundle, path, compress=3)
    size_mb = path.stat().st_size / 1e6
    if size_mb > MODEL_LIMIT_MB:
        path.unlink()
        res["saved_models"] = None
        log(f"buyer models are {size_mb:.1f} MB > {MODEL_LIMIT_MB} MB, not saved")
    else:
        res["saved_models"] = str(path)
        log(f"buyer models saved to {path} ({size_mb:.1f} MB)")
    res["saved_models_mb"] = round(size_mb, 2)
    return res


ROBUST_SEEDS = list(range(1, 11))


def robustness(train, test, train_idx) -> dict:
    """Item F (--robust): re-split the training rows into fit/cal with 10 other
    seeds (test rows fixed) and refit CQR each time."""
    Xtr, Xte = ordinal_frame(train, ALL_X), ordinal_frame(test, ALL_X)
    ly_tr = np.log(train["price"].to_numpy(float))
    y_te = test["price"].to_numpy(float)
    pos = {v: i for i, v in enumerate(train_idx)}
    runs = []
    for seed in ROBUST_SEEDS:
        fit_rows, cal_rows = train_test_split(train_idx, test_size=0.2, random_state=seed)
        fp = np.array([pos[v] for v in fit_rows])
        cp = np.array([pos[v] for v in cal_rows])
        _, _, E, lo_log, hi_log = cqr(Xtr.iloc[fp], ly_tr[fp], Xtr.iloc[cp], ly_tr[cp], Xte, ALPHA)
        r = interval_report(y_te, np.exp(lo_log), np.exp(hi_log))
        runs.append({"seed": seed, "coverage": r["overall"]["coverage"],
                     "coverage_10k_plus": r["by_band"]["10k+"]["coverage"],
                     "median_width_pct": r["overall"]["median_width_pct"]})
        log(f"robust seed {seed}: coverage {runs[-1]['coverage']:.3f}, 10k+ {runs[-1]['coverage_10k_plus']:.3f}")
    res = {"seeds": ROBUST_SEEDS, "runs": runs}
    for k in ("coverage", "coverage_10k_plus", "median_width_pct"):
        v = np.array([r[k] for r in runs])
        res[k] = {"mean": float(v.mean()), "sd": float(v.std(ddof=1)), "min": float(v.min()), "max": float(v.max())}
    log(f"robust CQR coverage {res['coverage']['mean']:.3f} +/- {res['coverage']['sd']:.3f}, "
        f"10k+ {res['coverage_10k_plus']['mean']:.3f} +/- {res['coverage_10k_plus']['sd']:.3f}")
    return res


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", default="analysis/diamonds.csv")
    ap.add_argument("--out", default="analysis/extensions/out")
    ap.add_argument("--robust", action="store_true",
                    help="also repeat the fit/cal split with 10 seeds (slow, about 20 extra model fits)")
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
    results["ranges"], ranges = price_ranges(train, test, fit_pos, cal_pos, pred_point)
    results["listing_review"] = listing_review(test, ranges, pred_point)
    results["clarity_by_carat"] = clarity_by_carat(train)
    make_figures(out, results, test, ranges, pred_point)
    results["alpha_sweep"] = alpha_sweep(train, test, fit_pos, cal_pos, ranges)
    results["ranges"]["normalized_conformal"], norm_lohi = normalized_conformal(train, test, fit_pos, cal_pos, ranges)
    methods = {"split_conformal": (ranges["lo_split"], ranges["hi_split"]), "cqr": (ranges["lo"], ranges["hi"]),
               "normalized_conformal": norm_lohi}
    results["coverage_by_group"] = coverage_by_group(test, methods)
    results["plot_data"]["coverage_by_group"] = {
        "groups": GROUPINGS, "target": 0.9,
        "coverage": {g: {m: [results["coverage_by_group"][g][lev][m] for lev in levels] for m in methods}
                     for g, levels in GROUPINGS.items()},
    }
    results["buyer_ranges"] = buyer_ranges(out, train, test, fit_pos, cal_pos)
    plot_coverage_by_group(out, results["coverage_by_group"],
                           [("split_conformal", "Fixed band", MUTED), ("cqr", "CQR", GREEN)])
    if args.robust:
        results["robustness"] = robustness(train, test, train_idx)
    else:
        # keep results from an earlier --robust run rather than dropping them
        prev = out / "extension_results.json"
        if prev.exists() and "robustness" in json.loads(prev.read_text()):
            results["robustness"] = json.loads(prev.read_text())["robustness"]
    results["runtime_seconds"] = round(time.time() - T0, 1)
    results["ran_robust"] = bool(args.robust)

    (out / "extension_results.json").write_text(json.dumps(results, indent=2))
    log("done")


if __name__ == "__main__":
    main()
