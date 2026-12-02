import Link from "next/link";

import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";

const FEATURES = [
  ["Grounded answers", "Every number is cross-checked against real query results — never fabricated."],
  ["Secure SQL", "Natural language becomes AST-validated, read-only SQL with row and time limits."],
  ["Multi-agent", "A LangGraph supervisor routes to the minimal set of specialized agents."],
  ["Observable", "Live, streamed execution progress — real backend events, not simulated."],
];

export default function Landing() {
  return (
    <main className="mx-auto max-w-5xl px-6 py-20">
      <nav className="mb-16 flex items-center justify-between">
        <span className="text-lg font-semibold">
          DataMind<span className="text-[var(--color-primary)]"> AI</span>
        </span>
        <div className="flex gap-2">
          <Link href="/login">
            <Button variant="ghost">Sign in</Button>
          </Link>
          <Link href="/register">
            <Button>Get started</Button>
          </Link>
        </div>
      </nav>

      <section className="max-w-2xl">
        <h1 className="text-5xl font-bold leading-tight tracking-tight">
          Ask your data anything. Get answers you can trust.
        </h1>
        <p className="mt-5 text-lg text-[var(--color-muted)]">
          An autonomous AI data analyst that profiles your data, writes validated SQL, runs
          statistics, and explains results with evidence — built so numbers are always grounded in
          real query output.
        </p>
        <div className="mt-8 flex gap-3">
          <Link href="/register">
            <Button className="px-6 py-3 text-base">Create an account</Button>
          </Link>
          <Link href="/login">
            <Button variant="secondary" className="px-6 py-3 text-base">
              Sign in
            </Button>
          </Link>
        </div>
      </section>

      <section className="mt-20 grid gap-4 sm:grid-cols-2">
        {FEATURES.map(([title, body]) => (
          <Card key={title}>
            <h3 className="font-semibold">{title}</h3>
            <p className="mt-1 text-sm text-[var(--color-muted)]">{body}</p>
          </Card>
        ))}
      </section>
    </main>
  );
}
