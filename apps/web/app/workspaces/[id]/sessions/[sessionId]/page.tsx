"use client";

import { useQuery } from "@tanstack/react-query";
import { useParams } from "next/navigation";
import { useEffect, useRef, useState } from "react";

import { Chart } from "@/components/chart";
import { DataTable } from "@/components/data-table";
import { Nav } from "@/components/nav";
import { Protected } from "@/components/protected";
import { Button } from "@/components/ui/button";
import { Badge, Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { api, ApiError, streamChat } from "@/lib/api";
import type { ChatResponse } from "@/lib/types";

interface Turn {
  question: string;
  answer?: ChatResponse;
  error?: string;
}

function StageMonitor({ stages, cost }: { stages: string[]; cost: number }) {
  if (!stages.length) return null;
  return (
    <Card className="bg-[var(--color-surface-2)]">
      <p className="mb-2 text-xs font-medium uppercase tracking-wide text-[var(--color-muted)]">
        Agent execution
      </p>
      <div className="flex flex-wrap gap-2">
        {stages.map((s, i) => (
          <Badge key={i} tone="accent">
            {s}
          </Badge>
        ))}
      </div>
      <p className="mt-2 text-xs text-[var(--color-muted)]">Est. cost ${cost.toFixed(5)}</p>
    </Card>
  );
}

function AnswerCard({ a }: { a: ChatResponse }) {
  return (
    <Card className="space-y-3">
      <div className="flex items-center gap-2">
        {a.validation && (
          <Badge tone={a.validation.grounded ? "success" : "danger"}>
            {a.validation.grounded ? "✓ grounded" : "⚠ ungrounded"}
          </Badge>
        )}
        <Badge>{a.status}</Badge>
        <span className="text-xs text-[var(--color-muted)]">
          {a.tokens_in + a.tokens_out} tokens · ${a.cost_usd.toFixed(5)}
        </span>
      </div>
      <p className="whitespace-pre-wrap text-[var(--color-fg)]">{a.answer}</p>
      {a.sql && (
        <details className="rounded-[var(--radius)] border bg-[var(--color-surface-2)] p-3">
          <summary className="cursor-pointer text-sm text-[var(--color-muted)]">
            SQL executed
          </summary>
          <pre className="mt-2 overflow-x-auto text-xs text-[var(--color-accent)]">{a.sql}</pre>
        </details>
      )}
      {a.columns.length > 0 && <Chart columns={a.columns} rows={a.rows} />}
      {a.columns.length > 0 && (
        <DataTable
          columns={a.columns}
          rows={a.rows}
          filename={`datamind-${a.run_id || "results"}.csv`}
        />
      )}
    </Card>
  );
}

function ChatView({ ws, sid }: { ws: string; sid: string }) {
  const [turns, setTurns] = useState<Turn[]>([]);
  const [question, setQuestion] = useState("");
  const [busy, setBusy] = useState(false);
  const [stages, setStages] = useState<string[]>([]);
  const [liveCost, setLiveCost] = useState(0);
  const bottom = useRef<HTMLDivElement>(null);

  // Load prior messages once.
  const history = useQuery({ queryKey: ["msgs", ws, sid], queryFn: () => api.listMessages(ws, sid) });
  useEffect(() => {
    if (history.data && turns.length === 0 && history.data.length > 0) {
      const restored: Turn[] = [];
      for (const m of history.data) {
        if (m.role === "user") restored.push({ question: m.content });
        else if (m.role === "assistant" && restored.length) {
          const last = restored[restored.length - 1];
          last.answer = {
            run_id: m.run_id ?? "",
            status: "succeeded",
            answer: m.content,
            intent: null,
            needs_clarification: false,
            sql: (m.extra.sql as string) ?? null,
            sql_explanation: null,
            columns: (m.extra.columns as string[]) ?? [],
            rows: [],
            row_count: (m.extra.row_count as number) ?? 0,
            validation: (m.extra.validation as ChatResponse["validation"]) ?? null,
            citations: [],
            tokens_in: 0,
            tokens_out: 0,
            cost_usd: 0,
          };
        }
      }
      setTurns(restored);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [history.data]);

  useEffect(() => {
    bottom.current?.scrollIntoView({ behavior: "smooth" });
  }, [turns, stages]);

  async function ask(e: React.FormEvent) {
    e.preventDefault();
    const q = question.trim();
    if (!q || busy) return;
    setQuestion("");
    setBusy(true);
    setStages([]);
    setLiveCost(0);
    setTurns((t) => [...t, { question: q }]);

    try {
      // Live progress via SSE, then fetch the full structured result.
      await streamChat(ws, sid, q, (ev) => {
        if (ev.event === "node_completed") {
          setStages((s) => [...s, String(ev.data.node)]);
          setLiveCost(Number(ev.data.cost_usd) || 0);
        }
      });
      const full = await api.chat(ws, sid, q);
      setTurns((t) => {
        const copy = [...t];
        copy[copy.length - 1].answer = full;
        return copy;
      });
    } catch (err) {
      setTurns((t) => {
        const copy = [...t];
        copy[copy.length - 1].error = err instanceof ApiError ? err.message : "Request failed";
        return copy;
      });
    } finally {
      setBusy(false);
      setStages([]);
    }
  }

  return (
    <main className="mx-auto flex h-[calc(100vh-57px)] max-w-3xl flex-col px-6 py-6">
      <div className="flex-1 space-y-6 overflow-y-auto pb-4">
        {turns.length === 0 && (
          <p className="text-sm text-[var(--color-muted)]">
            Ask a question about your dataset — e.g. “What are total sales by region?”
          </p>
        )}
        {turns.map((t, i) => (
          <div key={i} className="space-y-3">
            <div className="flex justify-end">
              <div className="max-w-[80%] rounded-[var(--radius)] bg-[var(--color-primary)] px-4 py-2 text-sm text-[var(--color-primary-fg)]">
                {t.question}
              </div>
            </div>
            {t.answer && <AnswerCard a={t.answer} />}
            {t.error && (
              <Card className="border-[var(--color-danger)]">
                <p className="text-sm text-[var(--color-danger)]">{t.error}</p>
              </Card>
            )}
          </div>
        ))}
        {busy && <StageMonitor stages={stages} cost={liveCost} />}
        <div ref={bottom} />
      </div>

      <form onSubmit={ask} className="flex gap-2 border-t pt-4">
        <Input
          placeholder="Ask about your data…"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          disabled={busy}
        />
        <Button type="submit" disabled={busy || !question.trim()}>
          {busy ? "Analyzing…" : "Ask"}
        </Button>
      </form>
    </main>
  );
}

export default function Page() {
  const params = useParams<{ id: string; sessionId: string }>();
  return (
    <Protected>
      <Nav crumbs={[{ label: "Workspace", href: `/workspaces/${params.id}` }, { label: "Analysis" }]} />
      <ChatView ws={params.id} sid={params.sessionId} />
    </Protected>
  );
}
