// CS559 diamond-price deck — clean white editorial redesign.
// node build.js <team results.json> <assets dir> <out.pptx> [extension_results.json]
const fs = require("fs");
const path = require("path");
const pptxgen = require("pptxgenjs");
// Optional helper that writes THEME's colors into the .pptx theme part. Without it the deck still
// builds, but scheme colors fall back to Office's default palette.
let applyTheme = async () => {};
try { ({ applyTheme } = require("./apply_theme.js")); } catch (e) { console.warn("apply_theme.js not found: theme colors not applied"); }

const [, , TEAM_JSON, ASSETS, OUT, EXT_JSON, SM_JSON] = process.argv;
const SM = SM_JSON && fs.existsSync(SM_JSON) ? JSON.parse(fs.readFileSync(SM_JSON, "utf8")) : null;
const T = JSON.parse(fs.readFileSync(TEAM_JSON, "utf8"));
const D = JSON.parse(fs.readFileSync(path.join(ASSETS, "data.json"), "utf8"));
const X = require("./ext_values.js")(EXT_JSON && fs.existsSync(EXT_JSON) ? JSON.parse(fs.readFileSync(EXT_JSON, "utf8")) : null);

const HEX = { ink: "1A1A1A", navy: "1B2A41", grey: "5F6B7A", light: "B9C4D2", hair: "D9DEE5", tint: "F3F5F8", acc: "2E5C8A", accSoft: "C9D7E6", brick: "9E3B36", white: "FFFFFF" };
const THEME = {
  name: "Conference Navy",
  headFontFace: "Arial",
  bodyFontFace: "Arial",
  colors: {
    dk1: HEX.ink, lt1: HEX.white, dk2: HEX.navy, lt2: HEX.tint,
    accent1: HEX.acc, accent2: HEX.brick, accent3: HEX.light, accent4: HEX.grey, accent5: HEX.accSoft, accent6: "8A96A6",
    hlink: HEX.acc, folHlink: HEX.grey,
  },
};

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE"; // 13.333 x 7.5
pres.author = "Sandun Munasinghe, Om Jethva, Aarya Shah";
pres.title = "Predicting diamond price from size and quality grades";
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
const C = pres.SchemeColor;
const W = 13.333, M = 0.7, CW = W - 2 * M;

// ---------- layouts ----------
const footer = (dark) => [
  { text: { text: "Munasinghe, Jethva, Shah  ·  Predicting diamond price  ·  CS 559, Stevens", options: { x: M, y: 6.95, w: 6, h: 0.3, fontSize: 10, color: dark ? C.accent3 : C.accent4, margin: 0 } } },
];
pres.defineSlideMaster({
  title: "Content",
  background: { color: C.background1 },
  objects: [
    ...footer(false),
    { placeholder: { options: { name: "kicker", type: "body", x: M, y: 0.42, w: CW, h: 0.3, fontSize: 12, bold: true, color: C.accent1, margin: 0, valign: "top" }, text: "" } },
    { placeholder: { options: { name: "title", type: "title", x: M, y: 0.74, w: CW, h: 0.95, fontSize: 32, bold: true, color: C.text2, margin: 0, valign: "top", align: "left" }, text: "" } },
  ],
  slideNumber: { x: W - M - 0.6, y: 6.95, w: 0.6, h: 0.3, fontSize: 10, color: C.accent4, align: "right", margin: 0 },
});
pres.defineSlideMaster({
  title: "Divider",
  background: { color: C.text2 },
  objects: [
    ...footer(true),
    { placeholder: { options: { name: "kicker", type: "body", x: M, y: 2.35, w: CW, h: 0.4, fontSize: 14, bold: true, color: C.accent5, margin: 0 }, text: "" } },
    { placeholder: { options: { name: "title", type: "title", x: M, y: 2.8, w: 10.5, h: 1.6, fontSize: 48, bold: true, color: C.background1, margin: 0, valign: "top", align: "left" }, text: "" } },
    { placeholder: { options: { name: "body", type: "body", x: M, y: 4.55, w: 8.4, h: 1.2, fontSize: 18, color: C.accent3, margin: 0, valign: "top" }, text: "" } },
  ],
  slideNumber: { x: W - M - 0.6, y: 6.95, w: 0.6, h: 0.3, fontSize: 10, color: C.accent3, align: "right", margin: 0 },
});
pres.defineSlideMaster({ title: "Title", background: { color: C.background1 }, objects: [] });

// ---------- helpers ----------
const fmt$ = (v) => "$" + Math.round(v).toLocaleString("en-US");
const tb = (s, text, o) => s.addText(text, Object.assign({ isTextBox: true, margin: 0, valign: "top", fontSize: 15, color: C.text1 }, o));
const content = (sec, kicker, title) => {
  const s = pres.addSlide({ masterName: "Content", sectionTitle: sec });
  s.addText(kicker, { placeholder: "kicker" });
  s.addText(title, { placeholder: "title" });
  return s;
};
// big number + caption
const stat = (s, x, y, w, big, cap, o = {}) => {
  tb(s, big, { x, y, w, h: o.bh || 0.85, fontSize: o.size || 44, bold: true, color: o.color || C.accent1, objectName: "stat " + big });
  tb(s, cap, { x, y: y + (o.bh || 0.85) + 0.05, w, h: o.ch || 0.8, fontSize: 14, color: C.text1 });
};
const cite = (s, text) => tb(s, text, { x: W - M - 6, y: 6.62, w: 6, h: 0.25, fontSize: 10, italic: true, color: C.accent4, align: "right" });
const hair = (s, x, y, w, h = 0) => s.addShape(pres.shapes.LINE, { x, y, w, h, line: { color: HEX.hair, width: 0.75 } });
const AX = { catAxisLabelColor: HEX.grey, valAxisLabelColor: HEX.grey, catAxisLabelFontFace: "+mn-lt", valAxisLabelFontFace: "+mn-lt",
  dataLabelFontFace: "+mn-lt", legendFontFace: "+mn-lt", titleFontFace: "+mn-lt", catAxisLabelFontSize: 12, valAxisLabelFontSize: 11,
  dataLabelFontSize: 12, legendFontSize: 12, catAxisLineShow: true, catAxisLineColor: HEX.light, valAxisLineShow: false,
  valGridLine: { color: "EBEBEB", size: 0.75 }, catGridLine: { style: "none" } };
const chartOpts = (o) => Object.assign({}, AX, o);

// ================= SECTION 1: the problem =================
pres.addSection({ title: "The problem" });
{
  const s = pres.addSlide({ masterName: "Title", sectionTitle: "The problem" });
  tb(s, "CS 559 Machine Learning  ·  Stevens Institute of Technology  ·  December 2026", { x: M, y: 0.55, w: 9, h: 0.3, fontSize: 12, color: C.accent4 });
  tb(s, "What should a diamond cost?", { x: M, y: 1.55, w: 6.6, h: 2.0, fontSize: 48, bold: true, color: C.text2, objectName: "deck title" });
  tb(s, "Predicting the listed price of a round diamond from its grading report, and saying how far off the guess could be.", { x: M, y: 3.6, w: 5.6, h: 1.1, fontSize: 18, color: C.accent4 });
  tb(s, [
    { text: "Sandun Munasinghe", options: { breakLine: true } },
    { text: "Om Jethva", options: { breakLine: true } },
    { text: "Aarya Shah" },
  ], { x: M, y: 5.25, w: 5, h: 1.1, fontSize: 16, bold: true, paraSpaceAfter: 2 });
  s.addImage({ path: path.join(ASSETS, "price_carat.png"), x: 7.05, y: 1.35, w: 5.75, h: 3.77, altText: "53,917 diamonds, price against carat on log scales" });
  tb(s, "53,917 stones. Blue: median price of flawless (IF) stones. Dark: lowest clarity (I1).", { x: 7.05, y: 5.2, w: 5.6, h: 0.5, fontSize: 11, color: C.accent4 });
  s.addNotes("Sandun: Our project predicts the listed price of a round diamond from the attributes on its grading report. The chart on the right is the whole dataset: price climbs with weight, and at any weight a flawless stone sits well above the lowest clarity grade.");
}
{
  const s = content("The problem", "01  The problem", "Same weight, very different price");
  const o = D.one_ct;
  stat(s, M, 1.95, 4.4, `${fmt$(o.p05)}–${fmt$(o.p95)}`, `The middle 90% of prices for stones of exactly 1.00 carat (${o.n.toLocaleString()} stones).`, { size: 40, ch: 0.7 });
  tb(s, [
    { text: "A grading report lists carat, cut, color and clarity. It does not list a price.", options: { breakLine: true } },
    { text: "We want a reference price from those attributes, to sanity-check a listing or price an inventory with one rule.", options: { breakLine: true } },
    { text: "Target: listed price in US dollars." , options: { bold: true } },
  ], { x: M, y: 3.75, w: 4.3, h: 2.6, fontSize: 15, paraSpaceAfter: 10 });
  const hi = o.labels.map((l, i) => i);
  s.addChart(pres.charts.BAR, [{ name: "Stones", labels: o.labels.map((l) => "$" + l), values: o.counts }], chartOpts({
    x: 5.6, y: 1.85, w: 7.05, h: 4.75, barDir: "col", barGapWidthPct: 25, chartColors: [HEX.light],
    showTitle: true, title: "Price of 1.00-carat stones (count per $500 bin)", titleFontSize: 12, titleColor: HEX.grey, titleAlign: "left",
    showLegend: false, catAxisLabelFontSize: 10, catAxisLabelRotate: -45, valAxisLabelFormatCode: "#,##0", objectName: "one-carat histogram",
  }));
  s.addNotes("Om: Two one-carat stones can differ by almost five thousand dollars. A model that maps report attributes to price gives a reference value. It describes this catalog; it is not an appraisal.");
}
{
  const s = content("The problem", "02  Data", "Price grows faster than weight");
  s.addImage({ path: path.join(ASSETS, "price_carat.png"), x: M, y: 1.85, w: 7.3, h: 4.79, altText: "Price against carat, log scales, with clarity medians" });
  const x0 = 8.55, w0 = 4.05;
  stat(s, x0, 1.9, w0, "53,917", "stones in the Kaggle Diamonds table after dropping 23 rows with impossible dimensions", { size: 36, bh: 0.7, ch: 0.75 });
  hair(s, x0, 3.5, w0);
  stat(s, x0, 3.65, w0, "1.68", "slope on log scales: doubling the carat roughly triples the price", { size: 36, bh: 0.7, ch: 0.75 });
  hair(s, x0, 5.25, w0);
  tb(s, "Clarity still separates stones at the same weight, so size alone is not enough.", { x: x0, y: 5.45, w: w0, h: 0.8, fontSize: 14 });
  s.addNotes("Sandun: The features are carat, cut, color, clarity, depth and table percent, and length, width and depth in millimetres. There are no missing values. On log scales the relationship is close to a straight line with slope 1.68.");
}
{
  const s = content("The problem", "03  Data", "Raw averages point the wrong way");
  const st = T.stats;
  s.addChart(pres.charts.BAR, [
    { name: "All stones (mean)", labels: ["Fair cut", "Ideal cut"], values: [st.mean_price_by_cut.Fair, st.mean_price_by_cut.Ideal] },
    { name: "0.9–1.1 carat only (median)", labels: ["Fair cut", "Ideal cut"], values: [st.median_by_cut.Fair, st.median_by_cut.Ideal] },
  ], chartOpts({
    x: M, y: 1.85, w: 6.6, h: 4.8, barDir: "col", barGapWidthPct: 60, chartColors: [HEX.light, HEX.acc],
    showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "$#,##0", dataLabelColor: HEX.ink,
    showLegend: true, legendPos: "b", legendColor: HEX.ink, valAxisHidden: true, valGridLine: { style: "none" }, catAxisLabelFontSize: 14, objectName: "cut paradox chart",
  }));
  tb(s, [
    { text: "Across all stones, Fair cut looks more expensive than Ideal.", options: { breakLine: true } },
    { text: `Fair stones are just heavier on average (${st.mean_carat_by_cut.Fair.toFixed(2)} ct vs ${st.mean_carat_by_cut.Ideal.toFixed(2)} ct).`, options: { breakLine: true } },
    { text: "Hold weight near 1 carat and the order flips.", options: { bold: true, color: C.accent1, breakLine: true } },
    { text: "So the model has to learn size and grade together." },
  ], { x: 8.0, y: 2.1, w: 4.6, h: 3.8, fontSize: 16, paraSpaceAfter: 14 });
  s.addNotes("Om: This is the main reason simple averages by grade mislead, and why we need a model that learns size and grade jointly.");
}

// ================= SECTION 2: models =================
pres.addSection({ title: "Models" });
{
  const s = content("Models", "04  Method", "One split, tuned without touching the test set");
  const steps = [
    ["Clean", "Drop 23 rows with zero or impossible dimensions"],
    ["Split", "80/20, seed 559: 43,133 train and 10,784 test stones"],
    ["Tune", "5-fold cross-validation on the training rows only"],
    ["Score", "Test set scored once, after every choice was fixed"],
  ];
  const cw = CW / 4;
  hair(s, M, 2.55, CW);
  steps.forEach(([h, d], i) => {
    const x = M + i * cw;
    s.addShape(pres.shapes.OVAL, { x: x, y: 2.47, w: 0.16, h: 0.16, fill: { color: i === 3 ? C.accent1 : C.text1 }, line: { color: i === 3 ? C.accent1 : C.text1 }, objectName: "step dot " + (i + 1) });
    tb(s, String(i + 1).padStart(2, "0"), { x, y: 1.85, w: 1, h: 0.5, fontSize: 22, bold: true, color: i === 3 ? C.accent1 : C.accent4 });
    tb(s, h, { x, y: 2.9, w: cw - 0.4, h: 0.45, fontSize: 22, bold: true });
    tb(s, d, { x, y: 3.4, w: cw - 0.45, h: 1.0, fontSize: 15, color: C.accent4 });
  });
  s.addShape(pres.shapes.RECTANGLE, { x: M, y: 4.85, w: CW, h: 1.45, fill: { color: C.background2 }, line: { color: C.background2 }, objectName: "models band" });
  tb(s, [
    { text: "Seven models  ", options: { bold: true } },
    { text: "linear, ridge, log-log linear, k-nearest neighbors, decision tree, random forest, gradient boosting", options: { breakLine: true } },
    { text: "Metrics  ", options: { bold: true } },
    { text: "RMSE in dollars, plus MAE, percent error (MAPE) and R²" },
  ], { x: M + 0.35, y: 5.08, w: CW - 0.7, h: 1.05, fontSize: 15, paraSpaceAfter: 8 });
  cite(s, "Log-to-dollar smearing: Duan, JASA 1983");
  s.addNotes("Om: Linear models and kNN use standardized inputs. We tried both integer and one-hot grade codes and kept whichever did better in cross-validation. The log-log model uses Duan smearing to convert back to dollars.");
}
{
  const s = content("Models", "05  Results", "Tree ensembles halve the error of a straight line");
  const kept = T.models.filter((m) => m.kept).sort((a, b) => b.rmse - a.rmse);
  const short = (n) => n.replace(/ \(.*\)/, "").replace(" regression", "").replace("k-nearest neighbors", "k-NN").replace("Log-log linear", "Log-log").replace("Histogram gradient boosting", "Boosting").replace("Gradient boosting", "Boosting").replace("Random forest", "Forest").replace("Decision tree", "Tree").replace("Linear", "Linear");
  const labels = kept.map((m) => short(m.name));
  s.addChart(pres.charts.BAR, [{ name: "Test RMSE", labels, values: kept.map((m) => Math.round(m.rmse)) }], chartOpts({
    x: M, y: 1.85, w: 7.4, h: 4.8, barDir: "bar", barGapWidthPct: 45,
    chartColors: kept.map((m) => (/forest|boost/i.test(m.name) ? HEX.acc : HEX.light)),
    showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "$#,##0", dataLabelColor: HEX.ink,
    showTitle: true, title: "Test RMSE (dollars), 10,784 held-out stones", titleFontSize: 12, titleColor: HEX.grey, titleAlign: "left",
    showLegend: false, valAxisHidden: true, valGridLine: { style: "none" }, catAxisLabelFontSize: 13, objectName: "rmse chart",
  }));
  const x0 = 8.6, w0 = 4.0;
  tb(s, "Forest and boosting are tied", { x: x0, y: 2.0, w: w0, h: 0.4, fontSize: 17, bold: true });
  tb(s, "Their cross-validation scores differ by less than one standard deviation, so our pre-set rule keeps the forest for its smaller typical miss (MAE $273 vs $282).", { x: x0, y: 2.45, w: w0, h: 1.6, fontSize: 14 });
  hair(s, x0, 4.15, w0);
  tb(s, "Why lines fail", { x: x0, y: 4.35, w: w0, h: 0.4, fontSize: 17, bold: true });
  tb(s, "Price curves with carat, and a grade is worth more on a heavy stone. A line explains 92% of variance and is still off by 38% per stone.", { x: x0, y: 4.8, w: w0, h: 1.6, fontSize: 14 });
  s.addNotes("Sandun: Every step from the line to the power curve to the tree to the ensemble helps more than the gap between the two ensembles. A bootstrap 95% interval on forest RMSE is 527 to 573 dollars, and boosting sits inside it.");
}
{
  const s = content("Models", "06  Results", "About 7% off, whatever the price");
  const b = T.bands;
  const lab = ["Under $1k", "$1k–2.5k", "$2.5k–5k", "$5k–10k", "$10k+"];
  s.addChart(pres.charts.BAR, [{ name: "MAPE", labels: lab, values: b.map((r) => +(r.mape).toFixed(1)) }], chartOpts({
    x: M, y: 1.85, w: 7.4, h: 4.8, barDir: "col", barGapWidthPct: 55, chartColors: [HEX.acc],
    showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: '0.0"%"', dataLabelColor: HEX.ink,
    showTitle: true, title: "Random forest, percent error by listed price", titleFontSize: 12, titleColor: HEX.grey, titleAlign: "left",
    showLegend: false, valAxisHidden: true, valGridLine: { style: "none" }, valAxisMinVal: 0, valAxisMaxVal: 9, objectName: "mape by band chart",
  }));
  stat(s, 8.6, 2.0, 4.0, `${fmt$(b[0].rmse)} → ${fmt$(b[b.length - 1].rmse)}`, "Dollar RMSE climbs from the cheapest band to the most expensive", { size: 36, bh: 0.7, ch: 0.8 });
  hair(s, 8.6, 3.75, 4.0);
  tb(s, "Percent error barely moves. Errors scale with price, so the model is really multiplicative. That is what our price ranges build on.", { x: 8.6, y: 3.95, w: 4.0, h: 1.8, fontSize: 15 });
  s.addNotes("Om: Dollar error grows more than twentyfold across bands while percent error stays near seven percent. The model behaves multiplicatively, which motivates the log-target and price-range extension.");
}
{
  const s = content("Models", "07  Interpretation", "At one carat, clarity matters most");
  const ge = T.grade_effects;
  const panels = [["Clarity", ge.clarity, "I1 to IF"], ["Color", ge.color, "J to D"], ["Cut", ge.cut, "Fair to Ideal, not monotone"]];
  const pw = CW / 3;
  panels.forEach(([name, rows, rng], i) => {
    const x = M + i * pw;
    const span = rows[rows.length - 1].price - rows[0].price;
    tb(s, name, { x, y: 1.9, w: pw - 0.3, h: 0.4, fontSize: 17, bold: true });
    tb(s, [{ text: ["+$5,100", "+$3,300", "+$850"][i] /* report wording */, options: { bold: true, color: i === 0 ? C.accent1 : C.text1 } }, { text: "  " + rng, options: { color: C.accent4, fontSize: 13 } }], { x, y: 2.3, w: pw - 0.3, h: 0.5, fontSize: 24 });
    s.addChart(pres.charts.LINE, [{ name, labels: rows.map((r) => r.grade), values: rows.map((r) => Math.round(r.price)) }], chartOpts({
      x: x - 0.1, y: 2.95, w: pw - 0.2, h: 3.7, chartColors: [i === 0 ? HEX.acc : HEX.navy], lineSize: 2.25, lineDataSymbol: "circle", lineDataSymbolSize: 7,
      showLegend: false, valAxisMinVal: 3000, valAxisMaxVal: 9000, valAxisMajorUnit: 2000, valAxisLabelFormatCode: "$#,##0", valAxisHidden: i > 0,
      catAxisLabelFontSize: 10, catAxisLabelRotate: name === "Cut" ? -35 : 0, objectName: name + " effect chart",
    }));
  });
  s.addNotes("Sandun: Fitted price at 1.00 carat when one grade moves and the others stay at Ideal, G, VS2, depth 62 and table 58. These are associations in this catalog, not the effect of re-grading a stone.");
}

// ================= SECTION 3: Aarya's extension =================
pres.addSection({ title: "Price ranges" });
{
  const s = pres.addSlide({ masterName: "Divider", sectionTitle: "Price ranges" });
  s.addText("Extension  ·  Aarya Shah", { placeholder: "kicker" });
  s.addText("One number is not enough", { placeholder: "title" });
  s.addText("A buyer needs to know how far off the estimate could be. This part turns the point estimate into a calibrated price range, the range into a rule for when a listing deserves a second look, and then asks whether a stronger learner can do better.", { placeholder: "body" });
  s.addNotes("Aarya: I joined the project later and built this extension on the same split and the same tuned settings, so every number here is directly comparable to the results you just saw.");
}
{
  const s = content("Price ranges", "08  Price ranges", "A price range for every stone");
  if (X.rangesImg && fs.existsSync(X.rangesImg)) s.addImage({ path: X.rangesImg, x: M, y: 1.8, w: 7.6, h: 4.85, altText: "90% price ranges for 40 random test stones" });
  else s.addShape(pres.shapes.RECTANGLE, { x: M, y: 1.8, w: 7.6, h: 4.85, fill: { color: C.background2 }, line: { color: C.background2 }, objectName: "PENDING ranges figure" }), tb(s, "Range chart lands here after the final run", { x: M, y: 4.0, w: 7.6, h: 0.4, fontSize: 13, color: C.accent4, align: "center" });
  const x0 = 8.75, w0 = 3.9;
  stat(s, x0, 1.9, w0, X.logMape, `percent error when boosting learns log price instead of dollars (was ${X.dollarMape}). The lowest in the study.`, { size: 44, bh: 0.8, ch: 1.0 });
  hair(s, x0, 3.85, w0);
  stat(s, x0, 4.0, w0, "90%", "target coverage. Ranges come from conformalized quantile regression, calibrated on 8,627 held-out training stones.", { size: 44, bh: 0.8, ch: 1.1 });
  cite(s, "Conformalized quantile regression: Romano, Patterson & Candès, NeurIPS 2019");
  s.addNotes(`Aarya: Errors are proportional to price, so I trained boosting on log price instead of dollars. Percent error drops from ${X.dollarMape} to ${X.logMape} with RMSE unchanged. For ranges, I hold out 20 percent of the training rows as a calibration set and use conformalized quantile regression: two quantile models give each stone its own lower and upper bound, and the calibration rows widen them just enough to hit 90 percent. The test set is still used only once. In the chart, each bar is a stone's range, dots are listed prices, and red crosses fall outside.`);
}
{
  const s = content("Price ranges", "09  Price ranges", "Adaptive ranges hold up on expensive stones");
  const lab = ["Under $1k", "$1k–2.5k", "$2.5k–5k", "$5k–10k", "$10k+"];
  const ser = [{ name: `Fixed ±${X.splitHalf} band`, labels: lab, values: X.covSplit }];
  if (X.covNorm) ser.push({ name: "Residual-scaled band", labels: lab, values: X.covNorm });
  ser.push({ name: "Adaptive range (CQR)", labels: lab, values: X.covCqr });
  s.addChart(pres.charts.BAR, ser, chartOpts({
    x: M, y: 1.85, w: 7.6, h: 4.8, barDir: "col", barGapWidthPct: 45, chartColors: X.covNorm ? [HEX.light, "8A96A6", HEX.acc] : [HEX.light, HEX.acc],
    showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0", dataLabelColor: HEX.ink, dataLabelFontSize: 10,
    showTitle: true, title: "% of test stones inside their 90% range, by listed price", titleFontSize: 12, titleColor: HEX.grey, titleAlign: "left",
    showLegend: true, legendPos: "b", legendColor: HEX.ink, legendFontSize: 11, valAxisMinVal: 80, valAxisMaxVal: 96, valAxisMajorUnit: 5, valAxisLabelFormatCode: '0"%"', objectName: "coverage chart",
  }));
  const x0 = 8.75, w0 = 3.9;
  stat(s, x0, 1.9, w0, X.splitTop, `A fixed ±${X.splitHalf} band misses too often above $10k.`, { size: 40, bh: 0.75, color: C.accent4, ch: 0.6 });
  stat(s, x0, 3.3, w0, X.cqrTop, X.robust ? `CQR holds 90% there, and ${X.robust.top} across ${X.robust.k} calibration re-splits.` : "CQR widens where the model is less sure, and holds 90% there.", { size: 40, bh: 0.75, ch: 0.75 });
  hair(s, x0, 4.95, w0);
  tb(s, X.bigStones ? `Above 2 carats (${X.bigStones.n} stones) the fixed band covers only ${X.bigStones.split}; CQR covers ${X.bigStones.cqr}.` : `Overall: ${X.splitAll} fixed vs ${X.cqrAll} adaptive.`, { x: x0, y: 5.1, w: w0, h: 0.9, fontSize: 14, color: C.accent4 });
  cite(s, "Split conformal: Vovk, Gammerman & Shafer, 2005  ·  CQR: Romano et al., 2019");
  s.addNotes(`Aarya: All three methods hit about 90 percent overall: ${X.splitAll} for the fixed band, ${X.normAll} for a residual-scaled band, and ${X.cqrAll} for CQR. The difference is where they miss. A single fixed band is too narrow for expensive stones, so coverage falls to ${X.splitTop} above ten thousand dollars, and ${X.bigStones ? X.bigStones.split : ""} above two carats. CQR is wider there, a median of ${X.cqrTopWidth} of price, and covers ${X.cqrTop}. Repeating the calibration split ten times moves that by less than half a point. In fairness, the residual-scaled band I added as a check also holds up and is a bit narrower overall, ${X.widthAll ? X.widthAll.norm : ""} percent of price against ${X.widthAll ? X.widthAll.cqr : ""} percent for CQR.`);
}
{
  const s = content("Price ranges", "10  Price ranges", "Wider ranges mark harder stones, so they can flag listings");
  s.addChart(pres.charts.BAR, [{ name: "MAPE", labels: ["Narrowest\nquarter", "2nd", "3rd", "Widest\nquarter"], values: X.mapeByWidth }], chartOpts({
    x: M, y: 1.85, w: 4.6, h: 4.8, barDir: "col", barGapWidthPct: 45, chartColors: [HEX.light, HEX.light, HEX.light, HEX.acc],
    showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: '0.0"%"', dataLabelColor: HEX.ink,
    showTitle: true, title: "Point-estimate error by range width", titleFontSize: 12, titleColor: HEX.grey, titleAlign: "left",
    showLegend: false, valAxisHidden: true, valGridLine: { style: "none" }, valAxisMinVal: 0, catAxisLabelFontSize: 11, objectName: "mape by width chart",
  }));
  const x1 = 5.75;
  tb(s, "Review rule: a listing outside its 90% range gets a second look", { x: x1, y: 1.95, w: 6.9, h: 0.4, fontSize: 16, bold: true });
  stat(s, x1, 2.45, 2.2, X.flagPct, `of test stones flagged (${X.flagAbove} above, ${X.flagBelow} below)`, { size: 36, bh: 0.7, ch: 0.75 });
  if (X.depthN) stat(s, x1 + 2.45, 2.45, 2.2, `${X.depthK} of ${X.depthN}`, "test rows whose depth % disagrees with their dimensions", { size: 36, bh: 0.7, ch: 0.75 });
  else stat(s, x1 + 2.45, 2.45, 2.2, X.depthFlag, "of rows whose depth % disagrees with their dimensions", { size: 36, bh: 0.7, ch: 0.75 });
  tb(s, "A flag is a reason to inspect, not proof of an error.", { x: x1 + 4.9, y: 2.55, w: 2.0, h: 1.2, fontSize: 13, color: C.accent4 });
  // table of largest gaps
  const hdr = ["Carat", "Cut", "Color", "Clarity", "Listed", "Fitted", "90% range"].map((t) => ({ text: t, options: { bold: true, color: C.accent4, fontSize: 11 } }));
  const rows = X.gaps.map((g) => [g.carat, g.cut, g.color, g.clarity, g.price, g.fitted, g.range].map((t, j) => ({ text: String(t), options: { fontSize: 12, color: j === 4 ? C.accent2 : C.text1, bold: j === 4 } })));
  tb(s, "Largest gaps in the test set", { x: x1, y: 4.1, w: 6.9, h: 0.35, fontSize: 13, bold: true });
  if (!rows.length) tb(s, "Table of the five largest gaps lands here after the final run", { x: x1, y: 4.5, w: 6.9, h: 0.4, fontSize: 13, color: C.accent4 });
  if (rows.length) s.addTable([hdr, ...rows], { x: x1, y: 4.45, w: 6.9, colW: [0.7, 1.05, 0.7, 0.85, 1.0, 1.0, 1.6], fontFace: "Arial", rowH: 0.3, margin: [0.02, 0.05, 0.02, 0.05],
    border: { type: "solid", pt: 0.5, color: HEX.hair }, valign: "middle", objectName: "largest gaps table" });
  s.addNotes(`Aarya: The width is informative. Stones in the narrowest quarter of ranges have ${X.mapeByWidth[0]} percent error, the widest quarter ${X.mapeByWidth[3]} percent. That gives the report's idea of a "wide miss" a concrete rule: if a listing falls outside its range, flag it. That flags ${X.flagPct} of test stones, split almost evenly above and below, and ${X.depthN ? X.depthK + " of the " + X.depthN : X.depthFlag + " of the"} test rows whose recorded depth disagrees with their measurements. That is a small sample, but it suggests the rule picks up real data problems.`);
}
{
  const s = content("Price ranges", "11  Interpretation", "A clarity upgrade is worth more on a bigger stone");
  const cl = X.clarityCurves; // {grades:[], series:[{carat, values}]}
  if (!cl.series.length) s.addShape(pres.shapes.RECTANGLE, { x: M, y: 1.85, w: 7.6, h: 4.8, fill: { color: C.background2 }, line: { color: C.background2 }, objectName: "PENDING clarity chart" }), tb(s, "Clarity-by-carat chart lands here after the final run", { x: M, y: 4.0, w: 7.6, h: 0.4, fontSize: 13, color: C.accent4, align: "center" });
  else s.addChart(pres.charts.LINE, cl.series.map((r) => ({ name: r.carat + " ct", labels: cl.grades, values: r.values.map(Math.round) })), chartOpts({
    x: M, y: 1.85, w: 7.6, h: 4.8, chartColors: [HEX.light, "8A96A6", HEX.acc, HEX.navy], lineSize: 2.25, lineDataSymbol: "circle", lineDataSymbolSize: 6,
    showTitle: true, title: "Fitted price by clarity (Ideal cut, G color, depth 62, table 58)", titleFontSize: 12, titleColor: HEX.grey, titleAlign: "left",
    showLegend: true, legendPos: "r", legendColor: HEX.ink, valAxisLabelFormatCode: "$#,##0", valAxisMinVal: 0, objectName: "clarity by carat chart",
  }));
  const x0 = 8.75, w0 = 3.9;
  tb(s, "I1 → IF adds", { x: x0, y: 1.95, w: w0, h: 0.4, fontSize: 16, bold: true });
  X.claritySpan.slice(0, 3).forEach((sp, i) => {
    tb(s, [{ text: sp.v, options: { bold: true, color: i === 2 ? C.accent1 : C.text1 } }, { text: `  at ${sp.c} ct`, options: { color: C.accent4, fontSize: 15 } }], { x: x0, y: 2.45 + i * 0.62, w: w0, h: 0.55, fontSize: 28 });
  });
  hair(s, x0, 4.4, w0);
  tb(s, "At 2 ct the curve flattens because the catalog stops at $18,823, not because clarity stops mattering.", { x: x0, y: 4.55, w: w0, h: 1.4, fontSize: 14, color: C.accent4 });
  s.addNotes("Aarya: This is the size-by-grade interaction a straight line cannot represent: the same clarity upgrade is worth about a thousand dollars on a half-carat stone and ten thousand on a one-and-a-half-carat stone. The 2-carat curve is capped by the maximum price in the dataset, which is a limit of the data.");
}
if (SM) {
  const s = content("Price ranges", "12  Better point estimate", "A tuned, stacked learner beats the team's best model");
  const order = [["Team forest ($ target)", "Team forest"], ["Team boosting ($ target)", "Team boosting"], ["Boosting, log target (team settings)", "Boosting, log price"], ["CatBoost", "CatBoost"], ["XGBoost", "XGBoost"], ["LightGBM", "LightGBM"], ["Stacked ensemble", "Stacked ensemble"]];
  const T2 = SM.test;
  s.addChart(pres.charts.BAR, [{ name: "Test RMSE", labels: order.map((o) => o[1]), values: order.map((o) => Math.round(T2[o[0]].rmse)) }], chartOpts({
    x: M, y: 1.85, w: 7.4, h: 4.75, barDir: "bar", barGapWidthPct: 40,
    chartColors: order.map((o) => (o[0] === "Stacked ensemble" ? HEX.acc : o[0].startsWith("Team") ? "8A96A6" : HEX.light)),
    showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "$#,##0", dataLabelColor: HEX.ink,
    showTitle: true, title: "Test RMSE (dollars), all models on log price except the team's", titleFontSize: 12, titleColor: HEX.grey, titleAlign: "left",
    showLegend: false, valAxisHidden: true, valGridLine: { style: "none" }, valAxisMinVal: 480, valAxisMaxVal: 560, catAxisLabelFontSize: 12, objectName: "stronger models chart",
  }));
  const pv = SM.bootstrap.paired_vs_team_boosting["Stacked ensemble"], st = T2["Stacked ensemble"], tb0 = T2["Team boosting ($ target)"];
  const x0 = 8.6, w0 = 4.05;
  stat(s, x0, 1.9, w0, `−$${Math.round(-pv.rmse_diff_point)}`, `RMSE vs team boosting. Paired bootstrap 95% CI [−$${Math.round(-pv.rmse_diff_95ci[0])}, −$${Math.round(-pv.rmse_diff_95ci[1])}]: the gain is not noise.`, { size: 40, bh: 0.75, ch: 0.95 });
  stat(s, x0, 3.75, w0, `${tb0.mape.toFixed(1)}% → ${st.mape.toFixed(1)}%`, `percent error; MAE $${Math.round(st.mae)}, below the forest's $273.`, { size: 32, bh: 0.65, ch: 0.6 });
  hair(s, x0, 5.15, w0);
  const mw = SM.magic_weights.find((m) => m.threshold === 1.0);
  tb(s, `Round weights carry a premium: price per carat jumps ${Math.round(mw.jump_pct)}% from 0.95–0.99 ct to 1.00–1.04 ct. Trees already find these steps.`, { x: x0, y: 5.28, w: w0, h: 0.95, fontSize: 13, color: C.accent4 });
  cite(s, "Tuned by 5-fold CV on training rows; test set scored once");
  s.addNotes(`Aarya: I also asked whether a stronger learner could beat the team's best model. I tuned LightGBM, XGBoost and CatBoost on log price with cross-validation on training rows only, and stacked them with non-negative weights. Chosen by cross-validation and scored once on the test set, the stack reaches ${Math.round(st.rmse)} dollars RMSE and ${st.mape.toFixed(1)} percent error, against 540 and 7.6 for the team's boosting. A paired bootstrap puts the RMSE gain between ${Math.round(-pv.rmse_diff_95ci[1])} and ${Math.round(-pv.rmse_diff_95ci[0])} dollars, so it is real but modest. I also checked a diamond-specific effect: prices jump at round weights like one carat. Encoding that explicitly did not help the trees, because they already split on carat at those points.`);
}
if (X.calc) {
  const s = content("Price ranges", "13  Try it", "The calculator now quotes a range, not just a number");
  if (X.calc.img && fs.existsSync(X.calc.img)) s.addImage({ path: X.calc.img, x: M, y: 1.8, w: 4.85 * 1968 / 1414, h: 4.85, altText: "Web calculator showing a 90% price range and a listing check" });
  tb(s, X.calc.text, { x: 8.75, y: 1.95, w: 3.9, h: 4.2, fontSize: 15, paraSpaceAfter: 10 });
  s.addNotes(X.calc.notes);
}

// ================= SECTION 4: wrap-up =================
pres.addSection({ title: "Wrap-up" });
{
  const s = content("Wrap-up", "Takeaways", "What to take away");
  const items = [
    ["Shape beats method", "Price curves with carat, and grades interact with size. Trees capture both; lines cannot."],
    ["Read errors in percent", `About 7% per stone at every price level; ${X.logMape} with a log target, ${SM ? SM.test["Stacked ensemble"].mape.toFixed(1) + "% with a tuned stack" : ""}.`],
    ["Give a range, not a number", "Calibrated 90% ranges hold on expensive stones and flag about 1 in 10 listings for a second look."],
    ["Know the limits", "Few stones above 3 ct, prices capped at $18,823, no dealer or fluorescence data. A reference, not an appraisal."],
  ];
  items.forEach(([h, d], i) => {
    const y = 1.95 + i * 1.15;
    tb(s, String(i + 1).padStart(2, "0"), { x: M, y, w: 0.8, h: 0.5, fontSize: 22, bold: true, color: i === 2 ? C.accent1 : C.accent4 });
    tb(s, h, { x: M + 0.9, y, w: 4.2, h: 0.5, fontSize: 20, bold: true });
    tb(s, d, { x: M + 5.3, y: y + 0.03, w: CW - 5.3, h: 0.9, fontSize: 15, color: C.accent4 });
    if (i < items.length - 1) hair(s, M, y + 0.98, CW);
  });
  s.addNotes("Thank you. Sandun Munasinghe, Om Jethva and Aarya Shah.");
}

(async () => {
  await pres.writeFile({ fileName: OUT });
  await applyTheme(OUT, THEME);
  require("child_process").execFileSync("python3", [path.join(__dirname, "fixxlsx.py"), OUT], { stdio: "inherit" });
  console.log("wrote", OUT);
})();
