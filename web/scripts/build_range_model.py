"""Build web/model/range_cqr.joblib, the 90% price-range models used by predict.py.

Author: Aarya Shah

    cd web && venv/bin/python scripts/build_range_model.py

The models are the buyer-feature CQR models from analysis/extensions
(fit_buyer_models in extensions.py: quantile boosting at 5% and 95% on log
price, conformal correction E from the calibration rows, seed 559). The copy in
analysis/extensions/out/models/buyer_cqr.joblib was pickled with scikit-learn
1.7.2, which the web venv (scikit-learn 1.4.2, needed by estimator.joblib)
cannot load. So this script refits the same models with the same split, seed
and settings under the web venv's scikit-learn and keeps only the range parts.
It imports extensions.py (which imports matplotlib), so the venv needs
matplotlib to run this script, though not to serve predictions.
"""

from __future__ import annotations

import sys
from pathlib import Path

import joblib
import sklearn

WEB = Path(__file__).resolve().parent.parent
ROOT = WEB.parent
sys.path.insert(0, str(ROOT / "analysis" / "extensions"))
import extensions as ext  # noqa: E402

OUT = WEB / "model" / "range_cqr.joblib"


def main() -> None:
    _, train, test, train_idx, _ = ext.load_and_split(ROOT / "analysis" / "diamonds.csv")
    fit_pos, cal_pos = ext.fit_cal_split(train_idx)
    bundle = ext.fit_buyer_models(train, fit_pos, cal_pos)

    q = ext.quote(bundle, test)
    report = ext.interval_report(test["price"].to_numpy(float), q["lo"], q["hi"])
    o = report["overall"]
    print(f"test coverage {o['coverage']:.4f}, median width {o['median_width_pct']:.1f}% "
          f"(analysis run: 0.8957, 29.4%)")

    OUT.parent.mkdir(exist_ok=True)
    joblib.dump({
        "features": bundle["features"],
        "cut": bundle["cut"],
        "color": bundle["color"],
        "clarity": bundle["clarity"],
        "alpha": bundle["alpha"],
        "q_lo": bundle["q_lo"],
        "q_hi": bundle["q_hi"],
        "E": bundle["E"],
        "sklearn": sklearn.__version__,
        "test_coverage": o["coverage"],
    }, OUT, compress=3)
    print(f"wrote {OUT.relative_to(ROOT)} ({OUT.stat().st_size / 1e6:.2f} MB, scikit-learn {sklearn.__version__})")


if __name__ == "__main__":
    main()
