"""Tiny prediction server called by the Next.js API route."""

import json
import math
import os
import sys

import joblib
import pandas as pd

bundle = joblib.load("model/estimator.joblib")
MODEL = bundle["model"]
COLUMNS = bundle["columns"]
CUT = bundle["cut"]
COLOR = bundle["color"]
CLARITY = bundle["clarity"]
DEPTH_MEDIAN = float(bundle["depth_median"])
TABLE_MEDIAN = float(bundle["table_median"])
MAE = round(bundle["metrics"]["mae"])

# 90% price range: buyer-feature CQR models from analysis/extensions
# (built by scripts/build_range_model.py). Optional; without the file the
# output simply has no lo/hi.
RANGE_PATH = "model/range_cqr.joblib"
RANGE = joblib.load(RANGE_PATH) if os.path.exists(RANGE_PATH) else None

payload = json.loads(sys.stdin.read())

try:
    carat = float(payload["carat"])
    cut = payload["cut"]
    color = payload["color"]
    clarity = payload["clarity"]
except (KeyError, TypeError, ValueError):
    print(json.dumps({"error": "Check the carat and the three grades."}))
    sys.exit(0)

if cut not in CUT or color not in COLOR or clarity not in CLARITY:
    print(json.dumps({"error": "unknown grade"}))
    sys.exit(0)

if not (0.2 <= carat <= 5.01):
    print(json.dumps({"error": "carat out of range"}))
    sys.exit(0)

depth = payload.get("depth")
table = payload.get("table")
used_defaults = []

if depth is None or depth == "":
    depth = DEPTH_MEDIAN
    used_defaults.append("depth")
else:
    depth = float(depth)

if table is None or table == "":
    table = TABLE_MEDIAN
    used_defaults.append("table")
else:
    table = float(table)

if not (40 <= depth <= 80) or not (40 <= table <= 95):
    print(json.dumps({"error": "proportion out of range"}))
    sys.exit(0)

frame = pd.DataFrame([{
    "carat": carat,
    "cut": CUT.index(cut),
    "color": COLOR.index(color),
    "clarity": CLARITY.index(clarity),
    "depth": depth,
    "table": table,
}])

price = float(MODEL.predict(frame[COLUMNS])[0])
price = max(price, 0.0)

result = {
    "price": round(price),
    "mae": MAE,
    "used_defaults": used_defaults,
    "depth": round(depth, 1),
    "table": round(table, 1),
}

if RANGE is not None:
    row = pd.DataFrame([{
        "carat": carat,
        "cut": RANGE["cut"].index(cut),
        "color": RANGE["color"].index(color),
        "clarity": RANGE["clarity"].index(clarity),
        "depth": depth,
        "table": table,
    }])[RANGE["features"]]
    result["lo"] = round(math.exp(float(RANGE["q_lo"].predict(row)[0]) - RANGE["E"]))
    result["hi"] = round(math.exp(float(RANGE["q_hi"].predict(row)[0]) + RANGE["E"]))
    result["level"] = round(1 - RANGE["alpha"], 2)

print(json.dumps(result))
