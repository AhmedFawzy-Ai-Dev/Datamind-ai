"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useRef, useState } from "react";

import { Nav } from "@/components/nav";
import { Protected } from "@/components/protected";
import { Button } from "@/components/ui/button";
import { Badge, Card, Spinner } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { api, ApiError } from "@/lib/api";

function qualityTone(score: number): "success" | "accent" | "danger" {
  if (score >= 80) return "success";
  if (score >= 50) return "accent";
  return "danger";
}

function WorkspaceView({ id }: { id: string }) {
  const qc = useQueryClient();
  const router = useRouter();
  const fileRef = useRef<HTMLInputElement>(null);
  const [uploadError, setUploadError] = useState("");
  const [title, setTitle] = useState("New analysis");
  const [datasetId, setDatasetId] = useState<string>("");

  const workspace = useQuery({ queryKey: ["ws", id], queryFn: () => api.getWorkspace(id) });
  const datasets = useQuery({ queryKey: ["ws", id, "datasets"], queryFn: () => api.listDatasets(id) });
  const sessions = useQuery({ queryKey: ["ws", id, "sessions"], queryFn: () => api.listSessions(id) });

  const upload = useMutation({
    mutationFn: (file: File) => api.uploadDataset(id, file),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["ws", id, "datasets"] }),
    onError: (e) => setUploadError(e instanceof ApiError ? e.message : "Upload failed"),
  });

  const createSession = useMutation({
    mutationFn: () => api.createSession(id, title.trim(), datasetId || null),
    onSuccess: (s) => router.push(`/workspaces/${id}/sessions/${s.id}`),
  });

  return (
    <>
      <Nav crumbs={[{ label: workspace.data?.name ?? "Workspace" }]} />
      <main className="mx-auto max-w-5xl px-6 py-8">
        <h1 className="text-2xl font-semibold">{workspace.data?.name ?? "Workspace"}</h1>

        {/* Datasets */}
        <section className="mt-8">
          <div className="flex items-center justify-between">
            <h2 className="text-lg font-semibold">Datasets</h2>
            <div>
              <input
                ref={fileRef}
                type="file"
                accept=".csv"
                hidden
                onChange={(e) => {
                  const f = e.target.files?.[0];
                  setUploadError("");
                  if (f) upload.mutate(f);
                  e.target.value = "";
                }}
              />
              <Button onClick={() => fileRef.current?.click()} disabled={upload.isPending}>
                {upload.isPending ? "Uploading…" : "Upload CSV"}
              </Button>
            </div>
          </div>
          {uploadError && <p className="mt-2 text-sm text-[var(--color-danger)]">{uploadError}</p>}

          <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {datasets.isLoading && <Spinner label="Loading datasets…" />}
            {datasets.data?.length === 0 && (
              <p className="text-sm text-[var(--color-muted)]">No datasets yet — upload a CSV.</p>
            )}
            {datasets.data?.map((d) => (
              <Link key={d.id} href={`/workspaces/${id}/datasets/${d.id}`}>
                <Card className="transition hover:border-[var(--color-primary)]">
                  <div className="flex items-center justify-between">
                    <h3 className="truncate font-medium">{d.name}</h3>
                    <Badge tone={qualityTone(d.data_quality_score)}>
                      {d.data_quality_score.toFixed(0)}
                    </Badge>
                  </div>
                  <p className="mt-2 text-xs text-[var(--color-muted)]">
                    {d.row_count} rows · {d.column_count} cols
                  </p>
                </Card>
              </Link>
            ))}
          </div>
        </section>

        {/* New analysis */}
        <section className="mt-10">
          <h2 className="text-lg font-semibold">Start an analysis</h2>
          <Card className="mt-3">
            <form
              onSubmit={(e) => {
                e.preventDefault();
                createSession.mutate();
              }}
              className="flex flex-col gap-3 sm:flex-row"
            >
              <Input
                className="sm:flex-1"
                placeholder="Analysis title"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
              />
              <select
                className="rounded-[var(--radius)] border bg-[var(--color-surface-2)] px-3 py-2 text-sm"
                value={datasetId}
                onChange={(e) => setDatasetId(e.target.value)}
              >
                <option value="">Select a dataset…</option>
                {datasets.data?.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.name}
                  </option>
                ))}
              </select>
              <Button type="submit" disabled={!datasetId || createSession.isPending}>
                {createSession.isPending ? "Starting…" : "Open chat"}
              </Button>
            </form>
          </Card>
        </section>

        {/* Recent sessions */}
        <section className="mt-10">
          <h2 className="text-lg font-semibold">Recent analyses</h2>
          <div className="mt-3 space-y-2">
            {sessions.data?.length === 0 && (
              <p className="text-sm text-[var(--color-muted)]">No analyses yet.</p>
            )}
            {sessions.data?.map((s) => (
              <Link key={s.id} href={`/workspaces/${id}/sessions/${s.id}`}>
                <Card className="flex items-center justify-between py-3 transition hover:border-[var(--color-primary)]">
                  <span className="font-medium">{s.title}</span>
                  <span className="text-xs text-[var(--color-muted)]">
                    {new Date(s.created_at).toLocaleString()}
                  </span>
                </Card>
              </Link>
            ))}
          </div>
        </section>
      </main>
    </>
  );
}

export default function Page() {
  const params = useParams<{ id: string }>();
  return (
    <Protected>
      <WorkspaceView id={params.id} />
    </Protected>
  );
}
