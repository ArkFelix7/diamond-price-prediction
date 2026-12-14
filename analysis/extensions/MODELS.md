Author: Aarya Shah

# Stronger models for diamond price (CS 559 extension)

This extension asks whether engineered features, tuned GBM libraries (LightGBM, XGBoost, CatBoost), a monotone-constrained boosting model or a stacked ensemble beat the team's boosting baseline (`analysis/run_study.py`). The cleaning, split, ordinal encodings and seed 559 are the same as the team study. Every choice was made by 5-fold CV on the 43,133 training rows. The 10,784 test rows were scored once, at the end.

## Run

```bash
python analysis/extensions/stronger_models.py --csv analysis/diamonds.csv \
    --out analysis/extensions/out_models --fast
```

**The reported run is `--fast`.** It tries 6 random-search configurations per library and took 485 s on a laptop that another job was also using. The script also has a default mode (15 configurations) and `--full` (25 configurations). Neither was used for the numbers below. To keep the test set scored once, only one run's results are reported. That run's outputs are in `out_models/`: `stronger_models_results.json`, `model_comparison.png`, `magic_weights.png` and `permutation_importance.png`.

Dependencies: numpy, pandas, scikit-learn, matplotlib, plus lightgbm 4.7, xgboost 3.2 and catboost 1.2 (all installed fine on macOS).

## Method

1. **Data.** We drop rows with any of x, y, z ≤ 0 or > 30, which leaves 53,917 rows. The split is `train_test_split(test_size=0.2, random_state=559)`, giving 43,133 train and 10,784 test; the script asserts these counts. Grades are ordinal integers in quality order. CatBoost instead gets the grades as native categorical features.
2. **Feature engineering, judged by 5-fold CV on training rows.** The candidate features are:
   - log carat;
   - volume x·y·z and volume/carat, a density and spread check;
   - length/width ratio max(x,y)/min(x,y);
   - "magic weight" flags, meaning carat in [t, t+0.05) for t = 0.5, 0.7, 0.9, 1.0, 1.5 and 2.0.

   Each group was scored with log-target boosting on the team's settings, and with a ridge model on one-hot grades as a linear reference. The feature set was then picked by the boosting model's CV RMSE.
3. **Target.** All candidates are fit on log(price) and converted back with Duan smearing, mean(exp(residual)). Boosting models use training residuals. The forest uses out-of-fold residuals: out-of-bag residuals inside the CV folds, and 5-fold OOF residuals for the final refit.
4. **Candidates.**
   - (a) HistGradientBoosting with monotonic constraints: increasing in carat, color and clarity, with cut left unconstrained.
   - (b) LightGBM, XGBoost and CatBoost, each tuned by a seeded random search (`ParameterSampler`, 6 configurations in `--fast`) scored by 5-fold CV dollar RMSE.
   - (c) A stacked ensemble. It takes the out-of-fold log predictions of the best 4 log-target models by CV RMSE and combines them with a non-negative linear meta-learner (`LinearRegression(positive=True)`). The stack's CV score comes from cross-validating the meta-learner on those OOF predictions with the same folds.
   - For reference, the CV also covers the team's dollar-target boosting and forest, and both of those models on a log target with the team's settings.
5. **Selection.** The final model is the one with the lowest mean 5-fold CV RMSE. This was fixed before any test row was used. Then every candidate was refit on all training rows and scored once on test.
6. **Uncertainty.** We drew 1,000 bootstrap resamples of the test rows, shared across models. From them we report a 95% CI for RMSE and MAPE, and a paired 95% CI for each candidate's error minus the team boosting's error on the same resample.
7. **Interpretation.** For the final model we computed permutation importance on the **test rows**, after scoring; it was not used for any choice. We used 5 repeats. Each of the 9 raw columns is shuffled and the engineered features are recomputed from the shuffled column. Importance is the increase in test RMSE.

## Round-weight ("magic weight") evidence, training rows

Median price per carat just below each round weight compared with at or just above it:

| Threshold | Below (ct) | n | $/ct | At/above (ct) | n | $/ct | Jump |
|---|---|---|---|---|---|---|---|
| 0.5 | 0.45–0.49 | 398 | 2,525 | 0.50–0.54 | 3,658 | 3,131 | +24.0% |
| 0.7 | 0.65–0.69 | 164 | 3,165 | 0.70–0.74 | 3,838 | 3,604 | +13.8% |
| 0.9 | 0.85–0.89 | 147 | 3,783 | 0.90–0.94 | 1,987 | 4,312 | +14.0% |
| 1.0 | 0.95–0.99 | 217 | 4,100 | 1.00–1.04 | 4,538 | 4,956 | +20.9% |
| 1.5 | 1.45–1.49 | 60 | 5,182 | 1.50–1.54 | 1,927 | 6,630 | +27.9% |
| 2.0 | 1.95–1.99 | 14 | 6,693 | 2.00–2.04 | 892 | 7,459 | +11.4% |

The premium is large and present at every threshold. Stones also bunch up just above each round weight: for example, 4,538 stones at 1.00–1.04 ct against 217 at 0.95–0.99 ct. This is raw descriptive evidence. It does not control for grades, and the 2.0 ct "below" bin has only 14 stones. See `out_models/magic_weights.png`.

## Feature study (5-fold CV on training rows, log target, smeared back to dollars)

| Feature set | Boosting CV RMSE ($) | Boosting CV MAPE (%) | Ridge CV RMSE ($) | Ridge CV MAPE (%) |
|---|---|---|---|---|
| base (9 columns) | 534.8 ± 11.6 | 6.37 | 778.5 | 10.39 |
| + log carat | 534.8 | 6.37 | 778.5 | 10.39 |
| **+ volume, volume/carat** | **533.7** ± 11.5 | 6.32 | 730.1 | 10.06 |
| + length/width ratio | 535.6 | 6.37 | 779.8 | 10.39 |
| + magic-weight flags | 534.9 | 6.36 | 766.2 | 9.96 |
| + all | 535.5 | 6.32 | 715.2 | 9.61 |

The boosting model's spread across folds (±11.6) is much larger than any of these differences. For tree models the engineered features are essentially neutral. Log carat cannot change a tree at all, because it is a monotone relabelling of carat. The ridge rows always include log carat, which is why its "+ log carat" row is unchanged. The features do help the linear model: CV MAPE falls from 10.4% to 9.6% with all groups. The magic-weight flags give the linear model a real MAPE gain, but trees already find these steps by splitting on carat. By the selection rule, every model below uses the "+ volume, volume/carat" set.

## CV results (5-fold, training rows only; mean ± SD across folds)

| Model | CV RMSE ($) | CV MAPE (%) |
|---|---|---|
| Team boosting ($ target) | 534.1 ± 16.1 | 7.55 |
| Team forest ($ target) | 538.1 ± 15.6 | 6.68 |
| Boosting, log target (team settings) | 533.7 ± 11.5 | 6.32 |
| Forest, log target (team settings) | 546.5 ± 12.1 | 6.67 |
| HGB monotone (tuned) | 535.4 ± 18.2 | 6.29 |
| LightGBM (tuned) | 521.0 ± 17.3 | 6.05 |
| XGBoost (tuned) | 521.7 ± 12.5 | 6.07 |
| CatBoost (tuned) | 522.7 ± 12.4 | 6.29 |
| **Stacked ensemble** | **513.0 ± 15.2** | **6.01** |

Tuned settings:
- LightGBM: 731 trees, learning rate 0.038, 63 leaves, subsample 0.89, colsample 0.82.
- XGBoost: 1,217 trees, learning rate 0.034, depth 6.
- CatBoost: 1,039 iterations, learning rate 0.087, depth 6, l2 3.
- HGB monotone: 731 iterations, learning rate 0.048, 63 leaves.

The stack's bases were LightGBM, XGBoost, CatBoost and log-target boosting on the team's settings. Its meta weights were 0.41, 0.35, 0.24 and 0.00 respectively, so the team-settings model got no weight. The intercept was −0.004 and the smearing factor 1.0036. Selected by CV: the **stacked ensemble** as the final model, and LightGBM as the best single model.

**Caveat.** The stack's OOF predictions come from the same 5 folds that were used to tune each base model's hyperparameters. The stack's CV score, and the base models' CV scores, are therefore slightly optimistic. Nested CV would remove this but costs about 5× the time. The test scores below are not affected.

## Test results (scored once)

| Model | RMSE ($) | MAE ($) | MAPE (%) | R² | MAPE <1k | 1k–2.5k | 2.5k–5k | 5k–10k | 10k+ |
|---|---|---|---|---|---|---|---|---|---|
| Team boosting ($ target) | 540.4 | 281.8 | 7.64 | 0.9815 | 9.00 | 7.31 | 7.12 | 6.96 | 7.11 |
| Team forest ($ target) | 550.6 | 273.5 | 6.64 | 0.9808 | 6.22 | 6.28 | 7.07 | 6.96 | 7.11 |
| Boosting, log target (team settings) | 536.8 | 269.9 | 6.36 | 0.9817 | 5.27 | 6.37 | 6.84 | 7.02 | 6.99 |
| Forest, log target (team settings) | 548.5 | 271.7 | 6.58 | 0.9809 | 6.20 | 6.23 | 6.94 | 6.92 | 7.08 |
| HGB monotone | 531.5 | 266.7 | 6.31 | 0.9821 | 5.25 | 6.27 | 6.91 | 6.81 | 6.98 |
| LightGBM | 528.2 | 262.7 | 6.11 | 0.9823 | 4.97 | 5.96 | 6.73 | 6.77 | 6.94 |
| XGBoost | 528.8 | 262.1 | 6.12 | 0.9823 | 5.01 | 6.00 | 6.75 | 6.77 | 6.85 |
| CatBoost | 532.1 | 267.7 | 6.35 | 0.9821 | 5.30 | 6.26 | 7.07 | 6.80 | 6.94 |
| **Stacked ensemble (CV pick)** | **521.1** | **259.2** | **6.07** | **0.9828** | 4.94 | 5.96 | 6.75 | 6.69 | 6.76 |

Band sizes in the test set: 2,859 / 2,590 / 2,379 / 1,909 / 1,047. Both team baselines reproduce their reference numbers: $540 / $282 / 7.6% for boosting and $551 / $273 / 6.6% for the forest. The test ranking follows the CV ranking: the stack first, then LightGBM, then XGBoost.

### Bootstrap (1,000 resamples of the test rows, seed 559)

| Model | RMSE 95% CI ($) | MAPE 95% CI (%) |
|---|---|---|
| Stacked ensemble | 499.4 – 542.8 | 5.96 – 6.18 |
| LightGBM | 506.8 – 549.4 | 6.00 – 6.22 |
| Team boosting ($ target) | 519.0 – 561.4 | 7.50 – 7.76 |

Paired difference against team boosting (candidate minus team, on the same resamples):

| Model | ΔRMSE ($), point [95% CI] | Resamples better | ΔMAPE (pts), point [95% CI] | Resamples better |
|---|---|---|---|---|
| Stacked ensemble | −19.2 [−26.1, −11.9] | 100% | −1.56 [−1.65, −1.48] | 100% |
| LightGBM | −12.2 [−19.8, −3.9] | 99.8% | −1.53 [−1.62, −1.44] | 100% |

The RMSE intervals of the individual models overlap a lot, because they mostly reflect which stones land in the test set. The paired intervals cancel that shared noise. On them, the stack's RMSE gain over team boosting excludes zero.

## Permutation importance (final model = stack, test rows, 5 repeats)

| Raw column shuffled | Test RMSE increase ($) | MAPE increase (pts) |
|---|---|---|
| y (width) | 2,195 ± 17 | 41.6 |
| carat | 1,775 ± 18 | 41.4 |
| clarity | 1,194 ± 20 | 18.2 |
| color | 859 ± 6 | 10.8 |
| x (length) | 819 ± 26 | 21.4 |
| z (depth, mm) | 749 ± 8 | 6.7 |
| cut | 48 ± 4 | 1.0 |
| depth (%) | 20 ± 3 | 0.3 |
| table | 12 ± 2 | 0.2 |

Size dominates: carat and the x, y, z dimensions all measure it. Shuffling y also scrambles the engineered volume and volume/carat features computed from it, which is part of why it ranks first. Size and carat are strongly correlated, so these scores show how much the model relies on each column, not each column's separate effect. Clarity and color come next. Cut, depth % and table barely matter once size and the two grades are known. See `out_models/permutation_importance.png`.

## Conclusion

- **Is the improvement real?** The CV-selected stacked ensemble beats the team's boosting on the single test scoring: RMSE $521 vs $540 (−$19, paired 95% CI −$26 to −$12) and MAPE 6.07% vs 7.64%. The paired bootstrap says the gain is real, but it is modest: about 3.6% lower RMSE.
- **Where most of the MAPE gain comes from.** Most of it comes from using a log target, not from the stronger models. Log-target boosting with the team's own settings already gets 6.36%; that work is being done separately.
- **Over the log-target baseline.** Relative to that model ($537, 6.36%), the stack adds about $16 RMSE and 0.3 MAPE points. LightGBM alone adds about $9 and 0.25 points. We did not run a paired bootstrap against the log-target baseline, so this smaller margin is not shown to be significant.
- **What didn't help.**
  - Engineered features: neutral for trees.
  - Monotone constraints: CV RMSE about the same as unconstrained log-target boosting on the team's settings ($535.4 vs $533.7), but they guarantee a sensible shape for the calculator.
  - CatBoost with native categorical grades: no better than ordinal LightGBM or XGBoost.
- **Recommendation.** If the team wants one extra model, take tuned LightGBM on a log target. If the extra complexity is acceptable, the LightGBM, XGBoost and CatBoost stack is the most accurate option tested.

## Notes and deviations

- **The run is `--fast`, as stated above.** The script defaults to 15 configurations per library. A default-mode run was started and then stopped before it reached the test set, so no other test scores exist and nothing was changed after test scoring.
- **Ridge change after the official run.** In the committed script, the ridge reference model inside the feature study is standardized (`StandardScaler` then `Ridge`). A filter also suppresses spurious "divide by zero / overflow / invalid value encountered in matmul" warnings. These come from numpy 2.x with macOS Accelerate: they appear even for a plain random-normal matrix product, and the outputs are finite. The engineered features have no extreme values (volume ≤ 790, volume/carat 44–351). These two changes were made after the reported `--fast` run started, so the ridge column above comes from an unstandardized ridge. Re-running the committed script would change only those ridge numbers slightly. Ridge is never used to select or score anything, so every boosting, CV, test and bootstrap number is unaffected.
- **Earlier smoke test.** Before the official run, an earlier attempt of the feature-study stage was killed when the session restarted. It wrote nothing and never touched the test set.
