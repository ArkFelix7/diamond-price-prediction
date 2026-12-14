"""Quote a diamond: point estimate and 90% price range from the buyer-feature models.

Author: Aarya Shah

    python analysis/extensions/quote.py --carat 1.0 --cut Ideal --color G --clarity VS2 [--depth 62 --table 58]

Loads analysis/extensions/out/models/buyer_cqr.joblib (written by extensions.py).
If that file is missing, it refits the same models from the CSV with the same
split and seed, and caches them at that path for the next call.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import joblib
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import extensions as ext  # noqa: E402

DEFAULT_MODELS = HERE / "out" / "models" / "buyer_cqr.joblib"
DEFAULT_CSV = HERE.parent / "diamonds.csv"


def load_bundle(path: Path, csv: Path) -> dict:
    if path.exists():
        return joblib.load(path)
    print(f"{path} not found; refitting from {csv} (about 15 s) and caching it", file=sys.stderr)
    _, train, _, train_idx, _ = ext.load_and_split(csv)
    fit_pos, cal_pos = ext.fit_cal_split(train_idx)
    bundle = ext.fit_buyer_models(train, fit_pos, cal_pos)
    path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(bundle, path, compress=3)
    return bundle


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--carat", type=float, required=True)
    ap.add_argument("--cut", required=True, choices=ext.CUT)
    ap.add_argument("--color", required=True, choices=ext.COLOR)
    ap.add_argument("--clarity", required=True, choices=ext.CLARITY)
    ap.add_argument("--depth", type=float, default=62.0, help="total depth percent (default 62)")
    ap.add_argument("--table", type=float, default=58.0, help="table percent (default 58)")
    ap.add_argument("--models", type=Path, default=DEFAULT_MODELS)
    ap.add_argument("--csv", type=Path, default=DEFAULT_CSV)
    a = ap.parse_args()

    bundle = load_bundle(a.models, a.csv)
    row = pd.DataFrame([{"carat": a.carat, "cut": a.cut, "color": a.color, "clarity": a.clarity,
                         "depth": a.depth, "table": a.table}])
    q = ext.quote(bundle, row).iloc[0]
    print(f"{a.carat:.2f} ct, {a.cut}, {a.color}, {a.clarity}, depth {a.depth:g}, table {a.table:g}")
    print(f"  point estimate: ${q['point']:,.0f}")
    print(f"  90% range:      ${q['lo']:,.0f} to ${q['hi']:,.0f}")
    if not 0.2 <= a.carat <= 5.01:
        print("  note: carat is outside the catalog's range (0.2 to 5.01); treat the quote with caution")


if __name__ == "__main__":
    main()
