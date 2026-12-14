"use client";

import { useState, type FormEvent } from "react";
import { getResults } from "@/lib/data";

const data = getResults();
const CUT = data.orders.cut;
const COLOR = [...data.orders.color].reverse();
const CLARITY = [...data.orders.clarity].reverse();
const DEPTH_MEDIAN = data.defaults.depth;
const TABLE_MEDIAN = data.defaults.table;

type PredictionResult = {
  price: number;
  mae: number;
  used_defaults: string[];
  depth: number;
  table: number;
  lo?: number;
  hi?: number;
  level?: number;
};

function usd(value: number) {
  return value.toLocaleString("en-US", {
    style: "currency",
    currency: "USD",
    maximumFractionDigits: 0,
  });
}

const presets = [
  { label: "1.00 ct · Ideal · D · VS1", carat: "1", cut: "Ideal", color: "D", clarity: "VS1" },
  { label: "1.00 ct · Fair · J · I1", carat: "1", cut: "Fair", color: "J", clarity: "I1" },
  { label: "0.50 ct · Premium · G · SI1", carat: "0.5", cut: "Premium", color: "G", clarity: "SI1" },
];

export default function Calculator() {
  const [carat, setCarat] = useState("1.00");
  const [cut, setCut] = useState("Ideal");
  const [color, setColor] = useState("G");
  const [clarity, setClarity] = useState("VS2");
  const [depth, setDepth] = useState("");
  const [table, setTable] = useState("");
  const [listed, setListed] = useState("");
  const [result, setResult] = useState<PredictionResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function predict(payload: Record<string, string>) {
    setLoading(true);
    setError(null);
    try {
      const res = await fetch("/api/predict", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const body = await res.json();
      if (!res.ok) {
        setError(body.error || "That input did not work.");
        setResult(null);
      } else {
        setResult(body);
        setError(null);
      }
    } catch {
      setError("Could not reach the server.");
      setResult(null);
    } finally {
      setLoading(false);
    }
  }

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    const payload: Record<string, string> = { carat, cut, color, clarity };
    if (depth) payload.depth = depth;
    if (table) payload.table = table;
    predict(payload);
  }

  function applyPreset(p: typeof presets[number]) {
    setCarat(p.carat);
    setCut(p.cut);
    setColor(p.color);
    setClarity(p.clarity);
    setDepth("");
    setTable("");
    setListed("");
    predict({ carat: p.carat, cut: p.cut, color: p.color, clarity: p.clarity });
  }

  const priceDisplay = loading ? "..." : result ? usd(result.price) : "—";

  const range =
    !loading && result && result.lo != null && result.hi != null
      ? { lo: result.lo, hi: result.hi, level: Math.round((result.level ?? 0.9) * 100) }
      : null;

  const listedPrice = Number(listed);
  let listing: { text: string; flag: boolean } | null = null;
  if (range && listed !== "" && listedPrice > 0) {
    if (listedPrice > range.hi) {
      const pct = Math.round(((listedPrice - range.hi) / range.hi) * 100);
      listing = {
        text: `Listed at ${usd(listedPrice)}: above the range by ${usd(listedPrice - range.hi)} (${pct}%).`,
        flag: true,
      };
    } else if (listedPrice < range.lo) {
      const pct = Math.round(((range.lo - listedPrice) / range.lo) * 100);
      listing = {
        text: `Listed at ${usd(listedPrice)}: below the range by ${usd(range.lo - listedPrice)} (${pct}%).`,
        flag: true,
      };
    } else {
      listing = {
        text: `Listed at ${usd(listedPrice)}: inside the range.`,
        flag: false,
      };
    }
  }

  const pointOutside =
    range && result && (result.price < range.lo || result.price > range.hi);

  const hint = result
    ? `Reference from the catalog model.${
        result.used_defaults.length
          ? ` Depth and table left blank were filled with ${result.depth}% and ${result.table}%.`
          : ` Depth ${result.depth}% and table ${result.table}% were used as entered.`
      } On held-out stones the average absolute miss for this calculator was about $${result.mae.toLocaleString(
        "en-US"
      )}.${
        result.lo != null
          ? " About nine in ten held-out stones landed inside their range."
          : ""
      }`
    : error
    ? error
    : "The price appears here. It will not update the listing, and it is not a substitute for looking at the stone.";

  return (
    <section id="estimate" className="py-16">
      <div className="mx-auto max-w-5xl px-5">
        <div className="overflow-hidden rounded-2xl bg-green text-[#f6f1e7]">
          <div className="p-6 md:p-10">
            <p className="mb-2 text-xs font-semibold uppercase tracking-[0.16em] text-gold-soft">
              Calculator
            </p>
            <h2 className="font-serif text-2xl font-semibold text-[#f6f1e7] md:text-3xl">
              Price a stone from the report
            </h2>
            <p className="mt-2 max-w-xl text-sm text-[#d5c7b4]">
              Enter the weight and the three grades. Leave depth and table blank
              if the report is not in front of you; the form will use the
              catalog medians, {DEPTH_MEDIAN}% and {TABLE_MEDIAN}%. A typical
              absolute miss on the test stones was about $
              {Math.round(data.buyer_metrics.mae).toLocaleString()}.
            </p>

            <div className="mt-8 grid gap-8 md:grid-cols-[1.1fr_0.9fr]">
              <form onSubmit={handleSubmit}>
                <div className="grid grid-cols-2 gap-x-3 gap-y-1">
                  <div className="col-span-2">
                    <label className="mb-1.5 block text-xs uppercase tracking-wider text-[#d5c7b4]">
                      Carat
                    </label>
                    <input
                      type="number"
                      min="0.2"
                      max="5.01"
                      step="0.01"
                      value={carat}
                      onChange={(e) => setCarat(e.target.value)}
                      required
                      className="w-full rounded-lg border border-[#3d5c50] bg-[#16362b] px-3 py-2.5 text-base text-[#f6f1e7] placeholder-[#8aa396] outline-none focus:border-gold-soft focus:ring-1 focus:ring-gold-soft"
                    />
                  </div>

                  <div>
                    <label className="mb-1.5 block text-xs uppercase tracking-wider text-[#d5c7b4]">
                      Cut
                    </label>
                    <select
                      value={cut}
                      onChange={(e) => setCut(e.target.value)}
                      className="w-full rounded-lg border border-[#3d5c50] bg-[#16362b] px-3 py-2.5 text-base text-[#f6f1e7] outline-none focus:border-gold-soft"
                    >
                      {CUT.map((g) => (
                        <option key={g}>{g}</option>
                      ))}
                    </select>
                  </div>

                  <div>
                    <label className="mb-1.5 block text-xs uppercase tracking-wider text-[#d5c7b4]">
                      Color
                    </label>
                    <select
                      value={color}
                      onChange={(e) => setColor(e.target.value)}
                      className="w-full rounded-lg border border-[#3d5c50] bg-[#16362b] px-3 py-2.5 text-base text-[#f6f1e7] outline-none focus:border-gold-soft"
                    >
                      {COLOR.map((g) => (
                        <option key={g}>{g}</option>
                      ))}
                    </select>
                  </div>

                  <div>
                    <label className="mb-1.5 block text-xs uppercase tracking-wider text-[#d5c7b4]">
                      Clarity
                    </label>
                    <select
                      value={clarity}
                      onChange={(e) => setClarity(e.target.value)}
                      className="w-full rounded-lg border border-[#3d5c50] bg-[#16362b] px-3 py-2.5 text-base text-[#f6f1e7] outline-none focus:border-gold-soft"
                    >
                      {CLARITY.map((g) => (
                        <option key={g}>{g}</option>
                      ))}
                    </select>
                  </div>

                  <div>
                    <label className="mb-1.5 block text-xs uppercase tracking-wider text-[#d5c7b4]">
                      Depth % <span className="normal-case tracking-normal">(optional)</span>
                    </label>
                    <input
                      type="number"
                      min="40"
                      max="80"
                      step="0.1"
                      value={depth}
                      onChange={(e) => setDepth(e.target.value)}
                      placeholder={String(DEPTH_MEDIAN)}
                      className="w-full rounded-lg border border-[#3d5c50] bg-[#16362b] px-3 py-2.5 text-base text-[#f6f1e7] placeholder-[#8aa396] outline-none focus:border-gold-soft focus:ring-1 focus:ring-gold-soft"
                    />
                  </div>

                  <div className="col-span-2">
                    <label className="mb-1.5 block text-xs uppercase tracking-wider text-[#d5c7b4]">
                      Table % <span className="normal-case tracking-normal">(optional)</span>
                    </label>
                    <input
                      type="number"
                      min="40"
                      max="95"
                      step="0.1"
                      value={table}
                      onChange={(e) => setTable(e.target.value)}
                      placeholder={String(TABLE_MEDIAN)}
                      className="w-full rounded-lg border border-[#3d5c50] bg-[#16362b] px-3 py-2.5 text-base text-[#f6f1e7] placeholder-[#8aa396] outline-none focus:border-gold-soft focus:ring-1 focus:ring-gold-soft"
                    />
                  </div>

                  <div className="col-span-2">
                    <label className="mb-1.5 block text-xs uppercase tracking-wider text-[#d5c7b4]">
                      Listed price $ <span className="normal-case tracking-normal">(optional)</span>
                    </label>
                    <input
                      type="number"
                      min="0"
                      step="1"
                      value={listed}
                      onChange={(e) => setListed(e.target.value)}
                      placeholder="Price on the listing"
                      className="w-full rounded-lg border border-[#3d5c50] bg-[#16362b] px-3 py-2.5 text-base text-[#f6f1e7] placeholder-[#8aa396] outline-none focus:border-gold-soft focus:ring-1 focus:ring-gold-soft"
                    />
                  </div>
                </div>

                <button
                  type="submit"
                  disabled={loading}
                  className="mt-5 w-full rounded-full bg-[#f3efe6] px-5 py-3 text-sm font-bold text-green transition-opacity hover:opacity-90 disabled:opacity-60 md:w-auto"
                >
                  Get a reference price
                </button>

                <div className="mt-4 flex flex-wrap gap-2">
                  {presets.map((p) => (
                    <button
                      key={p.label}
                      type="button"
                      onClick={() => applyPreset(p)}
                      className="rounded-full border border-[#3d5c50] px-3 py-1.5 text-xs text-[#f6f1e7] transition-colors hover:border-gold-soft hover:text-gold-soft"
                    >
                      {p.label}
                    </button>
                  ))}
                </div>
              </form>

              <div className="flex flex-col justify-end">
                <p className="text-xs font-semibold uppercase tracking-[0.16em] text-gold-soft">
                  Reference
                </p>
                <p className="mt-1 font-serif text-[clamp(3rem,6vw,4.5rem)] leading-none tracking-tighter">
                  {priceDisplay}
                </p>
                {range && (
                  <p className="mt-3 text-sm text-[#f6f1e7]">
                    {range.level}% range: {usd(range.lo)} – {usd(range.hi)}
                  </p>
                )}
                {listing && (
                  <p className="mt-1 text-sm text-[#d5c7b4]">
                    {listing.text}{" "}
                    {listing.flag && (
                      <span className="font-semibold text-gold-soft">
                        Worth a second look.
                      </span>
                    )}
                  </p>
                )}
                {pointOutside && (
                  <p className="mt-1 text-xs text-[#8aa396]">
                    The reference price and the range come from two different
                    fits, and for this stone they disagree. Read both loosely.
                  </p>
                )}
                <p className="mt-3 max-w-sm text-sm text-[#d5c7b4]">
                  {hint}
                </p>
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
