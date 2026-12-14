Author: Aarya Shah

# Price ranges for the diamond price study

This folder extends the team's study (`analysis/run_study.py`, which is left unchanged) of the
Kaggle "Diamonds" catalog (53,940 stones, `analysis/diamonds.csv`). The team's study predicts a
single price per stone. This extension asks how far a quote can be trusted: it (1) refits the two
best models on log price, (2) gives each stone a calibrated 90% price range, (3) turns that range
into a rule for flagging suspicious listings and (4) shows how much clarity is worth at different
weights. Follow-up checks (A to F below) test the ranges at other nominal levels, across stone
groups, against a stronger baseline, with only the features a shopper knows, and across random
calibration splits; a small command-line tool quotes a range for any stone.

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
# optional, slow: also repeat the fit/cal split with 10 seeds (item F)
python analysis/extensions/extensions.py --csv analysis/diamonds.csv --out analysis/extensions/out --robust
# quote one stone (item E)
python analysis/extensions/quote.py --carat 1.0 --cut Ideal --color G --clarity VS2
```

The default run makes about 20 boosting fits and 3 forest fits. On a 10-core laptop it took about
42 s with light background load, and 567 s from a fresh clone while another heavy job was running
on the same machine (load average 20–27); the time is dominated by CPU contention, not by the code.
The fresh-clone run reproduced every number in the JSON and the figures byte for byte. The
`runtime_seconds` field in the JSON is from the last committed run. `--robust` adds 20 quantile-boosting fits. It prints each result as it goes and
writes `out/extension_results.json` plus the figures listed below. A run without `--robust` keeps
the `robustness` block from an earlier `--robust` run if one is in the output folder
(`ran_robust` records whether the last run recomputed it). Seed 559 is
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

## Follow-up checks (A to F)

**A. Coverage against the nominal level.** Both methods at α = 0.20, 0.10 and 0.05. CQR's quantile
models are refitted at α/2 and 1 − α/2 for each level.

| Nominal | Split coverage | Split median width | Split coverage $10k+ | CQR coverage | CQR median width | CQR coverage $10k+ |
|---|---|---|---|---|---|---|
| 80% | 0.788 | 19.6% | 0.741 | 0.798 | 20.2% | 0.815 |
| 90% | 0.898 | 27.8% | 0.867 | 0.894 | 28.2% | 0.916 |
| 95% | 0.947 | 35.6% | 0.935 | 0.945 | 36.9% | 0.948 |

Both methods land within about 1 point of the nominal level overall at every α. Split conformal is
below nominal in the top band at every level; CQR is not.

**B. Coverage beyond price.** Test coverage of the 90% ranges by group
(`out/coverage_by_group.png`; normalized conformal from item C is included for comparison).

| Group | n | Split | CQR | Normalized |
|---|---|---|---|---|
| carat (0, 0.5] | 3,726 | 0.925 | 0.897 | 0.907 |
| carat (0.5, 1] | 3,515 | 0.900 | 0.890 | 0.902 |
| carat (1, 1.5] | 2,475 | 0.888 | 0.901 | 0.889 |
| carat (1.5, 2] | 702 | 0.849 | 0.866 | 0.880 |
| carat (2, 6] | 366 | 0.770 | 0.899 | 0.893 |
| cut Fair | 326 | 0.745 | 0.825 | 0.917 |
| cut Good | 946 | 0.897 | 0.889 | 0.913 |
| cut Very Good | 2,418 | 0.922 | 0.902 | 0.907 |
| cut Premium | 2,798 | 0.893 | 0.893 | 0.901 |
| cut Ideal | 4,296 | 0.901 | 0.896 | 0.889 |
| clarity I1 | 142 | 0.690 | 0.866 | 0.951 |
| clarity SI2 | 1,853 | 0.847 | 0.873 | 0.892 |
| clarity SI1 | 2,525 | 0.903 | 0.906 | 0.907 |
| clarity VS2 | 2,535 | 0.919 | 0.905 | 0.901 |
| clarity VS1 | 1,640 | 0.917 | 0.893 | 0.891 |
| clarity VVS2 | 1,037 | 0.907 | 0.893 | 0.896 |
| clarity VVS1 | 697 | 0.908 | 0.878 | 0.892 |
| clarity IF | 355 | 0.941 | 0.887 | 0.907 |

The fixed band fails badly on large stones (0.77 above 2 ct), Fair cut (0.75) and I1 clarity (0.69).
CQR repairs the carat gap but still under-covers Fair (0.83) and I1 (0.87). Conformal methods only
promise 90% on average, not within every group, and the small groups (Fair 326 rows, I1 142) have
wide sampling error (about ±3 to ±5 points).

**C. Normalized (locally weighted) split conformal.** A second boosting model predicts the size of
the log residual. Its targets are 5-fold out-of-fold absolute residuals on the fit rows, so it learns
honest error sizes rather than in-sample ones. Score = |log y − pred| / max(σ̂, 0.001), the
calibrated multiplier is q = 2.127, and the range is exp(pred ± q σ̂).

| Band | Coverage | Median width (% of price) | Median width ($) |
|---|---|---|---|
| <$1k | 0.917 | 22.8% | $160 |
| $1k–2.5k | 0.892 | 24.7% | $401 |
| $2.5k–5k | 0.896 | 26.9% | $1,029 |
| $5k–10k | 0.876 | 25.4% | $1,733 |
| $10k+ | 0.917 | 28.2% | $3,768 |
| All | 0.899 | 25.2% | $680 |

This baseline is stronger than CQR here: the same overall coverage with ranges about 3 points
narrower (25.2% against 28.2% median), 0.917 in the top band, and better coverage for Fair cut and
I1 clarity (table B). The report should present CQR's result as "adaptive ranges beat a fixed band",
not as "CQR is the best adaptive method".

**D. Buyer-feature ranges.** CQR using only carat, cut, color, clarity, depth and table (no x, y, z),
the inputs a calculator user can type. The point estimate is log-price boosting on all training rows
with smearing (test RMSE $550, MAE $283, MAPE 7.49%). Correction E = 0.0075 on the log scale.

| Band | Coverage | Median width (% of price) | Median width ($) |
|---|---|---|---|
| <$1k | 0.919 | 33.9% | $238 |
| $1k–2.5k | 0.892 | 27.0% | $423 |
| $2.5k–5k | 0.884 | 27.4% | $1,046 |
| $5k–10k | 0.873 | 26.8% | $1,761 |
| $10k+ | 0.908 | 34.4% | $4,835 |
| All | 0.896 | 29.4% | $681 |

The four models (point, two quantile models, correction) are saved with joblib to
`out/models/buyer_cqr.joblib` (1.45 MB, under the 20 MB limit, so the file is committed). It was
written with scikit-learn 1.7.2; other versions may refuse to load it, in which case `quote.py`
refits.

**E. Quote tool.** `quote.py` loads the item D models; if the file is missing it refits them with
the same split and seed (about 15 s) and caches them at the same path. Depth and table default to 62
and 58.

```
$ python analysis/extensions/quote.py --carat 1.0 --cut Ideal --color G --clarity VS2
1.00 ct, Ideal, G, VS2, depth 62, table 58
  point estimate: $6,366
  90% range:      $5,297 to $6,630
```

The range need not be centred on the point estimate: it comes from separate 5% and 95% quantile
models, and here most of the uncertainty is on the downside.

**F. Robustness (`--robust`).** The training rows are re-split into fit and calibration rows with
seeds 1 to 10 (test rows fixed) and CQR is refitted each time. Test coverage overall is
0.891 ± 0.003 (mean ± sd, range 0.885–0.894) and at $10k+ 0.908 ± 0.004 (range 0.901–0.912);
median width 28.0% ± 0.2%. The main split's 0.894 / 0.916 sits at the upper end of this spread, so
"about 0.89 overall and 0.91 above $10k" is the safe statement.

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

- `extensions.py`: the single entry point (`--robust` for item F).
- `quote.py`: command-line quote from the buyer-feature models (item E).
- `out/models/buyer_cqr.joblib`: the saved buyer-feature models (item D).
- `out/coverage_by_group.png`: coverage by carat bin, cut and clarity, fixed band vs CQR (item B).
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
