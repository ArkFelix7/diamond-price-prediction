Author: Aarya Shah

# Price ranges for the diamond price study

This folder extends the team's study (`analysis/run_study.py`, which is left unchanged) of the
Kaggle "Diamonds" catalog (53,940 stones, `analysis/diamonds.csv`). The team's study predicts a
single price per stone. This extension asks how far a quote can be trusted: it (1) refits the two
best models on log price, (2) gives each stone a calibrated 90% price range, (3) turns that range
into a rule for flagging suspicious listings and (4) shows how much clarity is worth at different
weights.

## Method in one paragraph

Data handling copies the team study exactly: rows with any of `x, y, z` at or below 0 or above 30 mm
are dropped (53,917 stones remain), the cleaned rows are split 80/20 with
`train_test_split(..., random_state=559)` (43,133 train / 10,784 test), and cut, color and clarity are
encoded as ordinal integers in quality order. The model settings are the team's cross-validated
choices (histogram gradient boosting with learning rate 0.06, depth 10, 450 iterations; a random
forest with 180 trees, feature fraction 0.5, minimum leaf 2), not retuned. Log-price models are
converted back to dollars with Duan's smearing factor, the mean of exp(residual). For ranges, 20% of
the *training* rows (8,627 stones) are held out as a calibration set; the models are fitted on the
other 34,506. *Split conformal* adds one fixed half-width to the log prediction: the
⌈(n+1)(1−α)⌉-th smallest absolute log residual on the calibration rows. *Conformalized quantile
regression* (CQR; Romano, Patterson and Candès, 2019) fits boosting with quantile loss at 5% and 95%
on log price and widens both ends by the same order statistic of the calibration scores
max(q_lo − log y, log y − q_hi). With α = 0.10 both give a finite-sample guarantee of at least 90%
coverage on average over exchangeable stones. The test rows are used only once, to score.

## How to run

From the repository root:

```bash
python -m venv .venv && source .venv/bin/activate
pip install numpy pandas scikit-learn matplotlib
python analysis/extensions/extensions.py --csv analysis/diamonds.csv --out analysis/extensions/out
```

One run takes about 15–40 s on a laptop (12.5 s on the machine used here when idle). It prints each
result as it goes and writes `out/extension_results.json` plus the figures listed below. Seed 559 is
used everywhere, so a rerun reproduces every number. Tested with Python 3.10, scikit-learn 1.7.2,
NumPy 2.2.6.

## Results (test set, 10,784 stones)

**Sanity check.** Dollar-target boosting on all training rows: RMSE $540, MAE $282, MAPE 7.64%,
matching the team's study.

**Log-price target.**

| Model | Target | RMSE | MAE | MAPE |
|---|---|---|---|---|
| Boosting | dollars | $540 | $282 | 7.64% |
| Boosting | log price (smearing 1.0034, training residuals) | $540 | $273 | 6.42% |
| Forest | dollars | $551 | $273 | 6.64% |
| Forest | log price (smearing 1.0031, calibration residuals) | $551 | $273 | 6.54% |

MAPE by listed price band (boosting, dollars → log): <1k 9.00 → 5.31%, 1k–2.5k 7.31 → 6.44%,
2.5k–5k 7.12 → 6.91%, 5k–10k 6.96 → 7.05%, 10k+ 7.11 → 7.15%. The log target mainly helps cheap
stones, where a fixed dollar error is a large percentage.

**90% price ranges.**

| Band (listed price) | n | Split conformal coverage | CQR coverage | CQR median width (% of price) | CQR median width ($) |
|---|---|---|---|---|---|
| <$1k | 2,859 | 0.938 | 0.910 | 28.5% | $198 |
| $1k–2.5k | 2,590 | 0.895 | 0.880 | 26.9% | $432 |
| $2.5k–5k | 2,379 | 0.883 | 0.888 | 27.9% | $1,046 |
| $5k–10k | 1,909 | 0.880 | 0.885 | 27.7% | $1,820 |
| $10k+ | 1,047 | 0.867 | 0.916 | 32.4% | $4,417 |
| All | 10,784 | 0.898 | 0.894 | 28.2% | $690 |

Split conformal is +14.8% / −12.9% around the fitted price for every stone (median width 27.8%), so
it over-covers cheap stones and under-covers expensive ones. CQR widens where prices are harder to
fit and holds 90% in the top band. The width carries information: the point model's (log-target
boosting) test MAPE by quartile of CQR log-width is 4.89% (narrowest), 5.74%, 6.52%, 8.54% (widest).

**Listing-review rule.** A test stone is flagged when its listed price is outside its CQR range:
1,144 stones (10.6%), 538 above and 606 below. Flag rate by carat: (0, 0.5] 10.3%, (0.5, 1] 11.0%,
(1, 1.5] 9.9%, (1.5, 2] 13.4%, (2, 6] 10.1%. Of the 5 test rows whose recorded depth disagrees with
200z/(x+y) by more than 5 points, 3 (60%) are flagged, against 10.6% of the rest. Largest gaps
(distance outside the range relative to the nearer edge):

| Carat | Cut | Color | Clarity | Listed | Fitted | 90% range | Gap |
|---|---|---|---|---|---|---|---|
| 0.61 | Good | F | SI2 | $3,807 | $1,374 | $1,133–$1,599 | 138% above |
| 1.12 | Premium | H | VS1 | $6,115 | $3,087 | $2,168–$3,295 | 86% above |
| 0.41 | Ideal | D | SI1 | $1,399 | $831 | $712–$991 | 41% above |
| 0.53 | Ideal | F | VVS2 | $2,030 | $3,798 | $3,116–$4,578 | 35% below |
| 1.03 | Good | H | SI2 | $5,768 | $3,802 | $3,141–$4,329 | 33% above |

**Clarity by carat.** Dollar-target boosting on the buyer features (carat, cut, color, clarity,
depth, table), predicted at Ideal cut, G color, depth 62, table 58. The I1 → IF span is $1,223 at
0.5 ct, $5,072 at 1.0 ct, $10,362 at 1.5 ct and $10,421 at 2.0 ct. The 2.0 ct curve flattens because
the catalog's maximum price is $18,823: a tree model cannot predict above prices it has seen, so the
2.0 ct span is a data limit, not evidence that clarity matters less on large stones. One-way partial
dependence on clarity (averaging over the training rows' cut, color, depth and table with carat held
fixed) gives spans of $1,339, $6,138, $10,386 and $10,541.

## Comparison with the plan's expected values

| Quantity | Expected | Actual | Within 1%? |
|---|---|---|---|
| Sanity RMSE / MAE / MAPE | $540 / $282 / 7.6% | $540 / $282 / 7.64% | yes |
| Boosting log RMSE / MAE / MAPE | $539 / $273 / 6.4% | $540 / $273 / 6.42% | yes |
| Boosting dollar MAPE | 7.65% | 7.64% | yes |
| Forest log / dollar MAPE | 6.5% / 6.6% | 6.54% / 6.64% | yes |
| Split conformal half-width | ±14.7% | +14.8% | yes (1.0%) |
| Split conformal coverage, all / <1k / 10k+ | 0.895 / 0.936 / 0.861 | 0.898 / 0.938 / 0.867 | yes (≤0.7%) |
| CQR coverage, all / 10k+ | 0.893 / 0.914 | 0.894 / 0.916 | yes |
| CQR median width, 10k+ | 32.7% | 32.4% | yes (0.9%) |
| CQR median width, other bands | 27.1–29.5% | 26.9–28.5% | no, see below |
| MAPE by width quartile | 4.9 / 6.0 / 6.4 / 8.5% | 4.89 / 5.74 / 6.52 / 8.54% | Q1, Q4 yes; Q2, Q3 no |
| Flagged | 10.7% (544 above, 613 below) | 10.6% (538 above, 606 below) | yes for share, counts 1.1% lower |
| Depth-inconsistent flagged | ≈60% | 60% (3 of 5) | yes |
| I1 → IF span | $1.2k / $5.1k / $10.4k / $10.4k | $1.22k / $5.07k / $10.36k / $10.42k | yes |

Gaps. (1) CQR widths outside the top band come out 26.9–28.5% rather than 27.1–29.5%. The script
measures width as (hi − lo) / listed price; dividing by the fitted price instead gives 27.1–28.3%,
so the expected range was probably computed with a slightly different denominator or run. Either
way the finding is the same: about 27–29% below $10k and about 32–33% above it. (2) The middle
width quartiles give 5.74% and 6.52% instead of 6.0% and 6.4%. The ends (4.9% and 8.5%) match, and
the ordering (MAPE rises with width) is the result that matters; the quartile boundaries depend on
small differences in the quantile models. (3) Flag counts are 13 lower than expected because the
CQR coverage here is 0.894 instead of 0.893 (one minus the coverage is the flag rate). (4) The
depth-inconsistency rate rests on only 5 test rows, so 60% is a weak signal. No settings were
retuned to close these gaps.

## Files

- `extensions.py`: the single entry point.
- `out/extension_results.json`: every number above, plus `plot_data` (the raw values behind each
  figure).
- `out/coverage_by_band.png`: coverage by price band, fixed band vs CQR, 90% target dashed.
- `out/clarity_by_carat.png`: fitted price by clarity at 0.5, 1.0, 1.5 and 2.0 carats.
- `out/ranges_example.png`: 40 random test stones sorted by fitted price, CQR ranges as bars,
  listed prices as dots, stones outside their range as red crosses (log scale).
- `out/fig_extension_combined.png`: coverage and clarity side by side for the report.

## References

- Y. Romano, E. Patterson, E. Candès, "Conformalized quantile regression," NeurIPS 2019.
- V. Vovk, A. Gammerman, G. Shafer, *Algorithmic Learning in a Random World*, Springer, 2005.
- N. Duan, "Smearing estimate: a nonparametric retransformation method," JASA, 1983.
