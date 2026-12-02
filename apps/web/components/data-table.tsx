export function DataTable({ columns, rows }: { columns: string[]; rows: unknown[][] }) {
  if (!columns.length) return null;
  return (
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
  );
}
