import { getRanges } from "@/lib/ranges";
import { money, plain } from "@/lib/format";
import { CoverageByBandChart, ClarityByCaratChart } from "./RangesCharts";

function pct(v: number, digits = 1) {
  return plain(v * 100, digits) + "%";
}

export default function Ranges() {
  const r = getRanges();
  const target = 1 - r.alpha;
  const top = r.bands[r.bands.length - 1];
  const calcCoverage = r.bands.map((b) => b.calculator);
  const clar = r.clarity_by_carat;
  const span = clar.span_I1_to_IF;
  const review = r.listing_review;

  return (
    <section id="ranges" className="py-16">
      <div className="mx-auto max-w-5xl px-5">
        <h2 className="font-serif text-3xl font-semibold tracking-tight">
          How sure is the estimate?
        </h2>

        <div className="prose mt-4 max-w-3xl text-base leading-relaxed">
          <p>
            One number hides how far off it could be, so the calculator also
            gives a {pct(target, 0)} range. It comes from conformalized
            quantile regression (Romano, Patterson and Cand&egrave;s, NeurIPS
            2019): boosting is fit to the 5th and 95th percentiles of log
            price, then both ends are pushed out by one amount, chosen on{" "}
            {plain(r.n_cal)} training stones the models never saw, so that{" "}
            {pct(target, 0)} of those stones land inside.
          </p>
          <p>
            The simpler option is a fixed band, the same +
            {plain(r.fixed.half_width_up_pct, 1)}% / &minus;
            {plain(r.fixed.half_width_down_pct, 1)}% around every fitted price.
            On the {plain(r.n_test)} test stones both cover about{" "}
            {pct(target, 0)} overall ({pct(r.fixed.coverage)} and{" "}
            {pct(r.cqr.coverage)}), but the fixed band is too wide for cheap
            stones and too narrow for expensive ones: above $10k it covers{" "}
            {pct(top.fixed)}. CQR widens where prices are harder to fit and
            covers {pct(top.cqr)} there.
          </p>
          <p>
            The calculator&rsquo;s range is the same method on the features a
            buyer has (carat, the three grades, depth, and table). On the test
            stones it covered {pct(r.calculator.coverage)}, and the median
            range was {plain(r.calculator.median_width_pct, 1)}% of the price,
            about {money(r.calculator.median_width_usd)}.
          </p>
        </div>

        <div className="mt-8 grid gap-6 md:grid-cols-2">
          <div className="rounded-lg border border-line bg-card p-4">
            <p className="mb-3 text-xs font-semibold uppercase tracking-wider text-muted">
              Share of test stones inside their {pct(target, 0)} range
            </p>
            <CoverageByBandChart bands={r.bands} target={target} />
          </div>
          <div className="rounded-lg border border-line bg-card p-4">
            <p className="mb-3 text-xs font-semibold uppercase tracking-wider text-muted">
              Fitted price by clarity, at four weights
            </p>
            <ClarityByCaratChart
              rows={clar.rows}
              carats={clar.carats}
              ceiling={clar.catalog_max_price}
            />
          </div>
        </div>

        <div className="prose mt-8 max-w-3xl text-base leading-relaxed">
          <p>
            What clarity is worth depends on size. At {clar.fixed.cut} cut,{" "}
            {clar.fixed.color} color, depth {clar.fixed.depth} and table{" "}
            {clar.fixed.table}, going from I1 to IF adds about{" "}
            {money(span["0.5"])} at half a carat, {money(span["1.0"])} at one
            carat, and {money(span["1.5"])} at one and a half. The two-carat
            curve flattens near the catalog&rsquo;s top price of{" "}
            {money(clar.catalog_max_price)}. A tree model cannot predict far
            above prices it has seen, so that is a limit of the data, not
            evidence that clarity matters less on large stones.
          </p>
          <p>
            A listing outside its range is worth a second look. With the
            all-features range, {pct(review.share_flagged)} of test listings
            fell outside ({plain(review.n_above)} above, {plain(review.n_below)}{" "}
            below), which is about what a {pct(target, 0)} range gives by chance
            alone. A flag says &ldquo;look again,&rdquo; not &ldquo;mispriced.&rdquo;
          </p>
        </div>

        <div className="mt-6 max-w-3xl rounded-lg border border-line bg-card p-4 text-sm leading-relaxed">
          <p className="mb-1 text-xs font-semibold uppercase tracking-wider text-muted">
            What the range does not promise
          </p>
          <p>
            These ranges describe this catalog. The {pct(target, 0)} is an
            average over stones like the test set, not a promise for every
            stone. By price band the calculator&rsquo;s coverage runs from{" "}
            {pct(Math.min(...calcCoverage))} to{" "}
            {pct(Math.max(...calcCoverage))}, and a stone unlike the catalog,
            or a market that has moved, can miss more often.
          </p>
        </div>

        <p className="mt-6 text-sm text-muted">
          Price-range extension by Aarya Shah, built on the team&rsquo;s split,
          features, and model settings. Source:{" "}
          <code className="rounded bg-paper-2 px-1.5 py-0.5 text-xs">
            analysis/extensions/
          </code>
          .
        </p>
      </div>
    </section>
  );
}
