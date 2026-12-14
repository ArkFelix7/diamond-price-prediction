"use client";

import { useState } from "react";
import type { CoverageBand, ClarityRow } from "@/lib/ranges";

function formatDollar(v: number) {
  return "$" + Math.round(v).toLocaleString("en-US");
}

function pct(v: number) {
  return (v * 100).toFixed(1) + "%";
}

const SERIES = [
  { key: "fixed", label: "Fixed band", color: "#c4b7a6" },
  { key: "cqr", label: "CQR", color: "#1b3f32" },
  { key: "calculator", label: "CQR, calculator features", color: "#8a6232" },
] as const;

export function CoverageByBandChart({
  bands,
  target,
}: {
  bands: CoverageBand[];
  target: number;
}) {
  const [hover, setHover] = useState<number | null>(null);

  const yMin = 0.84;
  const yMax = 0.96;
  const leftPad = 40;
  const rightPad = 10;
  const topPad = 10;
  const bottomPad = 30;
  const chartW = 400;
  const chartH = 220;
  const plotW = chartW - leftPad - rightPad;
  const plotH = chartH - topPad - bottomPad;
  const bandSpacing = plotW / bands.length;

  function py(v: number) {
    return topPad + plotH - ((v - yMin) / (yMax - yMin)) * plotH;
  }

  const shown = hover !== null ? bands[hover] : null;

  return (
    <div>
      <svg
        viewBox={`0 0 ${chartW} ${chartH}`}
        className="h-auto w-full"
        role="img"
        aria-label="Coverage of the 90% range by listed price band, fixed band against CQR"
      >
        {[0.85, 0.9, 0.95].map((tick) => {
          const y = py(tick);
          return (
            <g key={tick}>
              <line
                x1={leftPad}
                x2={chartW - rightPad}
                y1={y}
                y2={y}
                stroke="#e3d9cb"
                strokeDasharray="3 3"
              />
              <text
                x={leftPad - 4}
                y={y}
                textAnchor="end"
                dominantBaseline="central"
                fontSize="10"
                fill="#5f584f"
              >
                {Math.round(tick * 100)}%
              </text>
            </g>
          );
        })}
        <line
          x1={leftPad}
          x2={chartW - rightPad}
          y1={py(target)}
          y2={py(target)}
          stroke="#1c1915"
          strokeWidth="1"
          strokeDasharray="6 4"
        />
        <text
          x={chartW - rightPad}
          y={py(target) - 5}
          textAnchor="end"
          fontSize="9"
          fill="#1c1915"
        >
          {Math.round(target * 100)}% target
        </text>
        {bands.map((b, i) => {
          const cx = leftPad + i * bandSpacing + bandSpacing / 2;
          const isHovered = hover === i;
          return (
            <g
              key={b.band}
              onMouseEnter={() => setHover(i)}
              onMouseLeave={() => setHover(null)}
              style={{ cursor: "default" }}
            >
              <rect
                x={cx - bandSpacing / 2}
                y={topPad}
                width={bandSpacing}
                height={plotH}
                fill={isHovered ? "#faf7f1" : "transparent"}
              />
              {SERIES.map((s, j) => (
                <circle
                  key={s.key}
                  cx={cx + (j - 1) * 12}
                  cy={py(b[s.key])}
                  r={isHovered ? 5.5 : 4.5}
                  fill={s.color}
                  stroke="#fffdf9"
                  strokeWidth="1.5"
                />
              ))}
              <text
                x={cx}
                y={topPad + plotH + 16}
                textAnchor="middle"
                fontSize="9"
                fill="#5f584f"
              >
                {b.band}
              </text>
            </g>
          );
        })}
      </svg>
      <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted">
        {SERIES.map((s) => (
          <span key={s.key} className="inline-flex items-center gap-1.5">
            <span
              className="inline-block h-2.5 w-2.5 rounded-full"
              style={{ background: s.color }}
            />
            {s.label}
          </span>
        ))}
      </div>
      <p className="mt-1 min-h-[1rem] text-xs text-muted tabular-nums">
        {shown
          ? `${shown.band}, ${shown.n.toLocaleString("en-US")} stones: fixed ${pct(
              shown.fixed
            )}, CQR ${pct(shown.cqr)}, calculator ${pct(shown.calculator)}`
          : "Hover a band for the numbers."}
      </p>
    </div>
  );
}

const CARAT_COLORS = ["#b8cfc4", "#7fa392", "#3f6f5c", "#1b3f32"];

export function ClarityByCaratChart({
  rows,
  carats,
  ceiling,
}: {
  rows: ClarityRow[];
  carats: string[];
  ceiling: number;
}) {
  const [hover, setHover] = useState<number | null>(null);

  const yMax = 20000;
  const leftPad = 44;
  const rightPad = 44;
  const topPad = 10;
  const bottomPad = 30;
  const chartW = 400;
  const chartH = 220;
  const plotW = chartW - leftPad - rightPad;
  const plotH = chartH - topPad - bottomPad;
  const xStep = plotW / (rows.length - 1);

  function px(i: number) {
    return leftPad + i * xStep;
  }
  function py(v: number) {
    return topPad + plotH - (v / yMax) * plotH;
  }

  const shown = hover !== null ? rows[hover] : null;

  return (
    <div>
      <svg
        viewBox={`0 0 ${chartW} ${chartH}`}
        className="h-auto w-full"
        role="img"
        aria-label="Fitted price by clarity grade at 0.5, 1.0, 1.5 and 2.0 carats"
      >
        {[0, 5000, 10000, 15000, 20000].map((tick) => {
          const y = py(tick);
          return (
            <g key={tick}>
              <line
                x1={leftPad}
                x2={chartW - rightPad}
                y1={y}
                y2={y}
                stroke="#e3d9cb"
                strokeDasharray="3 3"
              />
              <text
                x={leftPad - 4}
                y={y}
                textAnchor="end"
                dominantBaseline="central"
                fontSize="9"
                fill="#5f584f"
              >
                {tick === 0 ? "$0" : `$${tick / 1000}k`}
              </text>
            </g>
          );
        })}
        <line
          x1={leftPad}
          x2={chartW - rightPad}
          y1={py(ceiling)}
          y2={py(ceiling)}
          stroke="#1c1915"
          strokeWidth="1"
          strokeDasharray="6 4"
        />
        <text
          x={leftPad + 4}
          y={py(ceiling) - 5}
          fontSize="9"
          fill="#1c1915"
        >
          Highest price in the catalog, {formatDollar(ceiling)}
        </text>
        {carats.map((c, k) => {
          const path = rows
            .map(
              (r, i) =>
                `${i === 0 ? "M" : "L"}${px(i).toFixed(1)},${py(
                  r[c] as number
                ).toFixed(1)}`
            )
            .join(" ");
          const last = rows[rows.length - 1][c] as number;
          return (
            <g key={c}>
              <path d={path} fill="none" stroke={CARAT_COLORS[k]} strokeWidth="2" />
              {rows.map((r, i) => (
                <circle
                  key={r.clarity}
                  cx={px(i)}
                  cy={py(r[c] as number)}
                  r={hover === i ? 4.5 : 3}
                  fill={CARAT_COLORS[k]}
                />
              ))}
              <text
                x={chartW - rightPad + 6}
                y={py(last)}
                dominantBaseline="central"
                fontSize="10"
                fontWeight={600}
                fill={CARAT_COLORS[k] === "#b8cfc4" ? "#5f584f" : CARAT_COLORS[k]}
              >
                {c} ct
              </text>
            </g>
          );
        })}
        {rows.map((r, i) => (
          <g
            key={r.clarity}
            onMouseEnter={() => setHover(i)}
            onMouseLeave={() => setHover(null)}
            style={{ cursor: "default" }}
          >
            <rect
              x={px(i) - xStep / 2}
              y={topPad}
              width={xStep}
              height={plotH + bottomPad}
              fill="transparent"
            />
            <text
              x={px(i)}
              y={topPad + plotH + 16}
              textAnchor="middle"
              fontSize="10"
              fill="#5f584f"
              fontWeight={hover === i ? 600 : 400}
            >
              {r.clarity}
            </text>
          </g>
        ))}
      </svg>
      <p className="mt-2 min-h-[1rem] text-xs text-muted tabular-nums">
        {shown
          ? `${shown.clarity}: ` +
            carats
              .map((c) => `${c} ct ${formatDollar(shown[c] as number)}`)
              .join(", ")
          : "Hover a grade for the numbers."}
      </p>
    </div>
  );
}
