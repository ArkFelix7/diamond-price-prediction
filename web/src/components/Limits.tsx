import { getResults } from "@/lib/data";
import { money, plain } from "@/lib/format";

export default function Limits() {
  const data = getResults();
  const stats = data.stats as Record<string, number>;

  return (
    <section id="limits" className="py-16">
      <div className="mx-auto max-w-5xl px-5">
        <h2 className="font-serif text-3xl font-semibold tracking-tight">
          Where this stops
        </h2>

        <div className="prose mt-4 max-w-3xl text-base leading-relaxed">
          <ul className="mt-4 space-y-3 pl-5 marker:text-gold">
            <li>
              No price in the source table falls between{" "}
              {money(stats.gap_low)} and {money(stats.gap_high)}. The model
              will still print numbers in that gap, because it is a smooth fit,
              not a copy of the catalog.
            </li>
            <li>
              Stones of three carats and up are scarce, and their prices do not
              keep climbing the way smaller stones do. A quote at the top of the
              carat range is standing on very few examples. The recorded range is{" "}
              {plain(stats.carat_min, 2)} to {plain(stats.carat_max, 2)} carats
              and {money(stats.price_min)} to {money(stats.price_max)}.
            </li>
            <li>
              The fit describes this catalog. It does not know the dealer, the
              fluorescence, the brand, or what the same stone would bring next
              month.
            </li>
            <li>
              A wide miss against a listed price is a reason to look again. It
              is not, by itself, evidence that the listing is wrong.
            </li>
          </ul>

          <p className="mt-6 text-sm text-muted">
            Sandun Munasinghe, Om Jethva, and Aarya Shah, Department of
            Computer Science, Stevens Institute of Technology. The study design
            is the CS 559 proposal: one shared split, linear and ridge
            baselines, a log-log baseline, nearest neighbors, a tree, a forest,
            and gradient boosting. Aarya Shah added the 90% price ranges.
          </p>
        </div>
      </div>
    </section>
  );
}
