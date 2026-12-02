"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";

import { Button } from "@/components/ui/button";
import { clearTokens } from "@/lib/auth";

export function Nav({ crumbs = [] }: { crumbs?: { label: string; href?: string }[] }) {
  const router = useRouter();
  return (
    <header className="sticky top-0 z-10 flex items-center justify-between border-b bg-[var(--color-surface)]/80 px-6 py-3 backdrop-blur">
      <div className="flex items-center gap-3 text-sm">
        <Link href="/dashboard" className="font-semibold text-[var(--color-fg)]">
          DataMind<span className="text-[var(--color-primary)]"> AI</span>
        </Link>
        {crumbs.map((c, i) => (
          <span key={i} className="text-[var(--color-muted)]">
            /{" "}
            {c.href ? (
              <Link href={c.href} className="hover:text-[var(--color-fg)]">
                {c.label}
              </Link>
            ) : (
              <span className="text-[var(--color-fg)]">{c.label}</span>
            )}
          </span>
        ))}
      </div>
      <Button
        variant="ghost"
        onClick={() => {
          clearTokens();
          router.replace("/login");
        }}
      >
        Sign out
      </Button>
    </header>
  );
}
