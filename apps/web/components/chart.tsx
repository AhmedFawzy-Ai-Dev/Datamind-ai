"use client";

import dynamic from "next/dynamic";

import type { Figure } from "@/components/plotly-inner";

const PlotlyInner = dynamic(() => import("@/components/plotly-inner"), {
  ssr: false,
  loading: () => <div className="py-8 text-center text-sm text-[var(--color-muted)]">Rendering chart…</div>,
});

/** Build a sensible chart from tabular results: a categorical label column +
 * the first numeric column -> bar chart. Returns null when no chart fits. */
export function buildFigure(columns: string[], rows: unknown[][]): Figure | null {
  if (!columns.length || !rows.length) return null;
  const numericCol = columns.findIndex((_, i) => rows.every((r) => typeof r[i] === "number"));
  if (numericCol === -1) return null;
  const labelCol = columns.findIndex((_, i) => i !== numericCol);
  if (labelCol === -1) return null;

  const x = rows.map((r) => String(r[labelCol]));
  const y = rows.map((r) => Number(r[numericCol]));
  return {
    data: [{ type: "bar", x, y, marker: { color: "#6366f1" } }],
    layout: {
      xaxis: { title: { text: columns[labelCol] } },
      yaxis: { title: { text: columns[numericCol] } },
    },
  };
}

export function Chart({ columns, rows }: { columns: string[]; rows: unknown[][] }) {
  const figure = buildFigure(columns, rows);
  if (!figure) return null;
  return <PlotlyInner figure={figure} />;
}
