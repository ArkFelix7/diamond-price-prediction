// Values for the price-range slides, read from extension_results.json (falls back to plan values).
const path = require("path");
module.exports = function (E) {
  const pct = (v, d = 1) => (100 * v).toFixed(d) + "%";
  const p0 = (v) => Math.round(100 * v) + "%";
  const usd = (v) => "$" + Math.round(v).toLocaleString("en-US");
  const X = {
    prelim: !E,
    logMape: "6.4%", dollarMape: "7.7%",
    splitHalf: "15%", splitAll: "89.5%", cqrAll: "89.3%", normAll: "", splitTop: "86%", cqrTop: "91%", cqrTopWidth: "33%",
    covSplit: [93.6, 89.4, 87.7, 87.7, 86.1], covCqr: [90.9, 88.1, 88.8, 87.7, 91.4], covNorm: null,
    mapeByWidth: [4.9, 6.0, 6.4, 8.5],
    flagPct: "10.7%", flagAbove: 544, flagBelow: 613, depthFlag: "60%", depthN: null, depthK: null,
    gaps: [],
    clarityCurves: { grades: ["I1", "SI2", "SI1", "VS2", "VS1", "VVS2", "VVS1", "IF"], series: [] },
    claritySpan: [{ c: "0.5", v: "+$1,200" }, { c: "1.0", v: "+$5,100" }, { c: "1.5", v: "+$10,400" }],
    rangesImg: null, calc: null,
  };
  if (!E) return X;
  const lb = E.log_target.boosting, r = E.ranges, bands = ["<1k", "1k-2.5k", "2.5k-5k", "5k-10k", "10k+"];
  X.logMape = pct(lb.log.mape / 100); X.dollarMape = pct(lb.dollar.mape / 100);
  X.splitHalf = Math.round(r.split_conformal.half_width_up_pct) + "%";
  X.splitAll = pct(r.split_conformal.overall.coverage); X.cqrAll = pct(r.cqr.overall.coverage); X.normAll = pct(r.normalized_conformal.overall.coverage);
  X.splitTop = p0(r.split_conformal.by_band["10k+"].coverage); X.cqrTop = p0(r.cqr.by_band["10k+"].coverage);
  X.cqrTopWidth = Math.round(r.cqr.by_band["10k+"].median_width_pct) + "%";
  X.widthAll = { split: Math.round(r.split_conformal.overall.median_width_pct), cqr: Math.round(r.cqr.overall.median_width_pct), norm: Math.round(r.normalized_conformal.overall.median_width_pct) };
  X.covSplit = bands.map((b) => +(100 * r.split_conformal.by_band[b].coverage).toFixed(1));
  X.covCqr = bands.map((b) => +(100 * r.cqr.by_band[b].coverage).toFixed(1));
  X.covNorm = bands.map((b) => +(100 * r.normalized_conformal.by_band[b].coverage).toFixed(1));
  X.mapeByWidth = Object.values(r.cqr.point_mape_by_width_quartile).map((v) => +v.toFixed(1));
  const L = E.listing_review;
  X.flagPct = pct(L.share_flagged); X.flagAbove = L.n_above; X.flagBelow = L.n_below;
  X.depthK = L.depth_inconsistent.n_flagged; X.depthN = L.depth_inconsistent.n;
  X.gaps = L.largest_gaps.map((g) => ({ carat: g.carat.toFixed(2), cut: g.cut, color: g.color, clarity: g.clarity, price: usd(g.price), fitted: usd(g.fitted), range: `${usd(g.range_lo)}–${usd(g.range_hi)}` }));
  const cc = E.clarity_by_carat;
  X.clarityCurves.series = Object.entries(cc.curves).map(([c, v]) => ({ carat: c, values: X.clarityCurves.grades.map((g) => v[g]) }));
  X.claritySpan = ["0.5", "1.0", "1.5"].map((c) => ({ c, v: "+$" + (Math.round(cc.span_I1_to_IF[c] / 100) * 100).toLocaleString("en-US") }));
  const g = E.coverage_by_group.carat["(2,6]"];
  X.bigStones = { n: g.n, split: p0(g.split_conformal), cqr: p0(g.cqr), norm: p0(g.normalized_conformal) };
  const rb = E.robustness;
  if (rb && rb.coverage_10k_plus) X.robust = { top: `${(100 * rb.coverage_10k_plus.mean).toFixed(1)}% ± ${(100 * rb.coverage_10k_plus.sd).toFixed(1)}`, all: `${(100 * rb.coverage.mean).toFixed(1)}% ± ${(100 * rb.coverage.sd).toFixed(1)}`, k: rb.seeds.length };
  X.buyer = E.buyer_ranges && { cov: pct(E.buyer_ranges.overall.coverage), width: Math.round(E.buyer_ranges.overall.median_width_pct) + "%" };
  X.rangesImg = path.join(__dirname, "assets", "ranges_example.png");
  X.calc = {
    img: path.join(__dirname, "assets", "calc.png"),
    text: [
      { text: "The team's web calculator now returns a 90% range next to its price, from CQR on the fields a buyer has: carat, grades, depth, table.", options: { breakLine: true } },
      { text: `Range coverage on test stones: ${X.buyer ? X.buyer.cov : "89.6%"}, median width ${X.buyer ? X.buyer.width : "29%"} of price.`, options: { breakLine: true } },
      { text: "Paste a listed price and it says whether the listing sits inside the range or deserves a second look.", options: { bold: true } },
    ],
    notes: "Aarya: To make this usable, I added the range to the team's calculator. The point price is unchanged; underneath it you now get the 90 percent range, and if you paste a listed price it tells you whether that listing is inside the range or worth a second look. Here a one-carat Ideal G VS2 listed at 7,900 dollars is 13 percent above its range.",
  };
  return X;
};
