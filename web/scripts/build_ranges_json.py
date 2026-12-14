"""Write web/src/data/ranges.json from analysis/extensions/out/extension_results.json.

Author: Aarya Shah

    python web/scripts/build_ranges_json.py

Standard library only. Copies the numbers the "How sure is the estimate?"
section needs; nothing is recomputed here.
"""

from __future__ import annotations

import json
from pathlib import Path

WEB = Path(__file__).resolve().parent.parent
SRC = WEB.parent / "analysis" / "extensions" / "out" / "extension_results.json"
OUT = WEB / "src" / "data" / "ranges.json"

BAND_NAMES = {
    "<1k": "Under $1k",
    "1k-2.5k": "$1k–2.5k",
    "2.5k-5k": "$2.5k–5k",
    "5k-10k": "$5k–10k",
    "10k+": "$10k+",
}


def r(x: float, digits: int = 4) -> float:
    return round(float(x), digits)


def main() -> None:
    d = json.loads(SRC.read_text())
    fixed = d["ranges"]["split_conformal"]
    cqr = d["ranges"]["cqr"]
    buyer = d["buyer_ranges"]
    review = d["listing_review"]
    clar = d["clarity_by_carat"]

    bands = [{
        "band": BAND_NAMES[b],
        "n": fixed["by_band"][b]["n"],
        "fixed": r(fixed["by_band"][b]["coverage"]),
        "cqr": r(cqr["by_band"][b]["coverage"]),
        "calculator": r(buyer["by_band"][b]["coverage"]),
        "cqr_width_pct": r(cqr["by_band"][b]["median_width_pct"], 1),
        "calculator_width_pct": r(buyer["by_band"][b]["median_width_pct"], 1),
    } for b in BAND_NAMES]

    carats = list(clar["curves"])
    grades = list(clar["curves"][carats[0]])
    clarity_rows = [{"clarity": g, **{c: round(clar["curves"][c][g]) for c in carats}} for g in grades]

    out = {
        "source": "analysis/extensions/out/extension_results.json",
        "alpha": d["ranges"]["alpha"],
        "n_test": d["n_test"],
        "n_cal": d["n_cal"],
        "fixed": {
            "coverage": r(fixed["overall"]["coverage"]),
            "half_width_up_pct": r(fixed["half_width_up_pct"], 1),
            "half_width_down_pct": r(fixed["half_width_down_pct"], 1),
            "median_width_pct": r(fixed["overall"]["median_width_pct"], 1),
        },
        "cqr": {
            "coverage": r(cqr["overall"]["coverage"]),
            "median_width_pct": r(cqr["overall"]["median_width_pct"], 1),
            "mape_by_width_quartile": [r(v, 2) for v in cqr["point_mape_by_width_quartile"].values()],
        },
        "calculator": {
            "features": buyer["features"],
            "coverage": r(buyer["overall"]["coverage"]),
            "median_width_pct": r(buyer["overall"]["median_width_pct"], 1),
            "median_width_usd": round(buyer["overall"]["median_width_usd"]),
        },
        "bands": bands,
        "listing_review": {
            "n_test": review["n_test"],
            "n_flagged": review["n_flagged"],
            "share_flagged": r(review["share_flagged"]),
            "n_above": review["n_above"],
            "n_below": review["n_below"],
        },
        "clarity_by_carat": {
            "fixed": clar["fixed"],
            "carats": carats,
            "rows": clarity_rows,
            "span_I1_to_IF": {c: round(v) for c, v in clar["span_I1_to_IF"].items()},
            "catalog_max_price": clar["catalog_max_price"],
        },
    }
    OUT.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n")
    print(f"wrote {OUT.relative_to(WEB.parent)}")


if __name__ == "__main__":
    main()
