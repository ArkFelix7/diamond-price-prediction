Author: Aarya Shah

# Slides and report text for the extension

- `CS559_final_presentation_v2.pptx` / `.pdf`: the team's final deck (16 slides). The price-range section is slides 9–15. Speaker notes are included.
- `report_additions_v2.tex`: blocks to paste into the IEEE report: author block, abstract sentence, setup paragraph, the "From a Point Estimate to a Price Range" and "Can a Stronger Learner Do Better?" subsections, two figures, conclusion sentence, bibliography entries, and the contributions section. Every number comes from `../out/extension_results.json` and `../out_models/stronger_models_results.json`. The header lists what to cut to stay within 5 pages.
- `deck_src/`: the generator for the deck. Every chart is a native, editable PowerPoint chart built from the JSON results.

## Rebuilding the deck
```bash
cd analysis/extensions/presentation/deck_src
npm install pptxgenjs
python figs.py ../../../diamonds.csv assets                          # scatter figure + 1-carat histogram data
python ranges_fig.py ../../out/extension_results.json assets          # range example figure
node build.js ../../../../web/src/data/results.json assets deck.pptx \
  ../../out/extension_results.json ../../out_models/stronger_models_results.json
```
`fixxlsx.py` runs automatically after the build. It fixes a pptxgenjs bug: the embedded workbook of a single-series chart gets a malformed table range, so Keynote shows the chart blank.

Style: white background, navy titles (#1B2A41), one steel-blue accent (#2E5C8A), Arial.
