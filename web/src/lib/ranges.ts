import ranges from "@/data/ranges.json";

export type CoverageBand = {
  band: string;
  n: number;
  fixed: number;
  cqr: number;
  calculator: number;
  cqr_width_pct: number;
  calculator_width_pct: number;
};

export type ClarityRow = { clarity: string } & Record<string, number | string>;

export function getRanges() {
  return ranges as {
    source: string;
    alpha: number;
    n_test: number;
    n_cal: number;
    fixed: {
      coverage: number;
      half_width_up_pct: number;
      half_width_down_pct: number;
      median_width_pct: number;
    };
    cqr: {
      coverage: number;
      median_width_pct: number;
      mape_by_width_quartile: number[];
    };
    calculator: {
      features: string[];
      coverage: number;
      median_width_pct: number;
      median_width_usd: number;
    };
    bands: CoverageBand[];
    listing_review: {
      n_test: number;
      n_flagged: number;
      share_flagged: number;
      n_above: number;
      n_below: number;
    };
    clarity_by_carat: {
      fixed: { cut: string; color: string; depth: number; table: number };
      carats: string[];
      rows: ClarityRow[];
      span_I1_to_IF: Record<string, number>;
      catalog_max_price: number;
    };
  };
}
