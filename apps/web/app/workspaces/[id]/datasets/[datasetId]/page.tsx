"use client";

import { useQuery } from "@tanstack/react-query";
import { useParams } from "next/navigation";

import { DataTable } from "@/components/data-table";
import { Nav } from "@/components/nav";
import { Protected } from "@/components/protected";
import { Badge, Card, Spinner } from "@/components/ui/card";
import { api } from "@/lib/api";

function DatasetDetailView({ ws, id }: { ws: string; id: string }) {
  const q = useQuery({ queryKey: ["ds", ws, id], queryFn: () => api.getDataset(ws, id) });

  if (q.isLoading) {
    return (
      <main className="mx-auto max-w-5xl px-6 py-8">
        <Spinner label="Loading dataset…" />
      </main>
    );
  }
  if (!q.data) return <main className="mx-auto max-w-5xl px-6 py-8">Not found.</main>;
  const d = q.data;
  const previewCols = Object.keys(d.schema_);
  const previewRows = d.preview.map((row) => previewCols.map((c) => row[c]));

  return (
    <main className="mx-auto max-w-5xl px-6 py-8">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold">{d.name}</h1>
        <Badge tone={d.data_quality_score >= 80 ? "success" : "accent"}>
          Quality {d.data_quality_score.toFixed(0)}/100
        </Badge>
      </div>
      <p className="mt-1 text-sm text-[var(--color-muted)]">
        {d.row_count} rows · {d.column_count} columns · {d.duplicate_rows} duplicate rows
      </p>

      <h2 className="mt-8 text-lg font-semibold">Column profile</h2>
      <Card className="mt-3 overflow-x-auto p-0">
        <table className="w-full text-left text-sm">
          <thead className="bg-[var(--color-surface-2)]">
            <tr>
              {["Column", "Type", "Nulls", "Unique"].map((h) => (
                <th key={h} className="px-3 py-2 font-medium text-[var(--color-muted)]">
                  {h}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {Object.entries(d.columns).map(([name, c]) => (
              <tr key={name} className="border-t">
                <td className="px-3 py-1.5 font-medium">{name}</td>
                <td className="px-3 py-1.5">
                  <Badge>{c.semantic_type}</Badge>
                </td>
                <td className="px-3 py-1.5">{c.null_pct}%</td>
                <td className="px-3 py-1.5">{c.unique_count}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </Card>

      <h2 className="mt-8 text-lg font-semibold">Preview</h2>
      <div className="mt-3">
        <DataTable columns={previewCols} rows={previewRows} />
      </div>
    </main>
  );
}

export default function Page() {
  const params = useParams<{ id: string; datasetId: string }>();
  return (
    <Protected>
      <Nav crumbs={[{ label: "Workspace", href: `/workspaces/${params.id}` }, { label: "Dataset" }]} />
      <DatasetDetailView ws={params.id} id={params.datasetId} />
    </Protected>
  );
}
