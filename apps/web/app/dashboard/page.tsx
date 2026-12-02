"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useState } from "react";

import { Nav } from "@/components/nav";
import { Protected } from "@/components/protected";
import { Button } from "@/components/ui/button";
import { Badge, Card, Spinner } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { api } from "@/lib/api";

function Dashboard() {
  const qc = useQueryClient();
  const [name, setName] = useState("");
  const workspaces = useQuery({ queryKey: ["workspaces"], queryFn: api.listWorkspaces });
  const create = useMutation({
    mutationFn: () => api.createWorkspace(name.trim()),
    onSuccess: () => {
      setName("");
      qc.invalidateQueries({ queryKey: ["workspaces"] });
    },
  });

  return (
    <>
      <Nav crumbs={[{ label: "Dashboard" }]} />
      <main className="mx-auto max-w-5xl px-6 py-8">
        <div className="flex items-end justify-between">
          <div>
            <h1 className="text-2xl font-semibold">Workspaces</h1>
            <p className="text-sm text-[var(--color-muted)]">
              Organize datasets, documents, and analyses.
            </p>
          </div>
        </div>

        <Card className="mt-6">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              if (name.trim()) create.mutate();
            }}
            className="flex gap-3"
          >
            <Input
              placeholder="New workspace name"
              value={name}
              onChange={(e) => setName(e.target.value)}
            />
            <Button type="submit" disabled={create.isPending || !name.trim()}>
              {create.isPending ? "Creating…" : "Create"}
            </Button>
          </form>
        </Card>

        <div className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {workspaces.isLoading && <Spinner label="Loading workspaces…" />}
          {workspaces.data?.length === 0 && (
            <p className="text-sm text-[var(--color-muted)]">No workspaces yet — create one above.</p>
          )}
          {workspaces.data?.map((ws) => (
            <Link key={ws.id} href={`/workspaces/${ws.id}`}>
              <Card className="transition hover:border-[var(--color-primary)]">
                <div className="flex items-center justify-between">
                  <h3 className="font-semibold">{ws.name}</h3>
                  <Badge tone="accent">open</Badge>
                </div>
                <p className="mt-2 text-xs text-[var(--color-muted)]">
                  Created {new Date(ws.created_at).toLocaleDateString()}
                </p>
              </Card>
            </Link>
          ))}
        </div>
      </main>
    </>
  );
}

export default function Page() {
  return (
    <Protected>
      <Dashboard />
    </Protected>
  );
}
