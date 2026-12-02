"use client";

function toCsvCell(value: unknown): string {
  if (value === null || value === undefined) return "";
  const s = String(value);
  // Quote when the value contains a delimiter, quote, or newline; escape quotes.
  return /[",\n\r]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
}

function buildCsv(columns: string[], rows: unknown[][]): string {
  const lines = [columns.map(toCsvCell).join(",")];
  for (const row of rows) lines.push(row.map(toCsvCell).join(","));
  // CRLF line endings + a UTF-8 BOM so Excel opens it cleanly.
  return "﻿" + lines.join("\r\n");
}

function downloadCsv(columns: string[], rows: unknown[][], filename: string): void {
  const blob = new Blob([buildCsv(columns, rows)], { type: "text/csv;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

export function DataTable({
  columns,
  rows,
  filename = "results.csv",
}: {
  columns: string[];
  rows: unknown[][];
  filename?: string;
}) {
  if (!columns.length) return null;
  return (
    <div className="space-y-2">
      <div className="flex items-center justify-between">
        <span className="text-xs text-[var(--color-muted)]">
          {rows.length} {rows.length === 1 ? "row" : "rows"}
        </span>
        {rows.length > 0 && (
          <button
            type="button"
            onClick={() => downloadCsv(columns, rows, filename)}
            className="rounded-[var(--radius)] border px-2.5 py-1 text-xs font-medium text-[var(--color-muted)] transition-colors hover:bg-[var(--color-surface-2)] hover:text-[var(--color-fg)]"
          >
            Download CSV
          </button>
        )}
      </div>
      <div className="max-h-80 overflow-auto rounded-[var(--radius)] border">
        <table className="w-full text-left text-sm">
          <thead className="sticky top-0 bg-[var(--color-surface-2)]">
            <tr>
              {columns.map((c) => (
                <th key={c} className="px-3 py-2 font-medium text-[var(--color-muted)]">
                  {c}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((r, i) => (
              <tr key={i} className="border-t">
                {r.map((cell, j) => (
                  <td key={j} className="px-3 py-1.5 text-[var(--color-fg)]">
                    {cell === null || cell === undefined ? "—" : String(cell)}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
