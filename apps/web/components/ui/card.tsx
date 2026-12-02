import { cn } from "@/lib/cn";

export function Card({ className, ...props }: React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      className={cn(
        "rounded-[var(--radius)] border bg-[var(--color-surface)] p-5 shadow-sm",
        className
      )}
      {...props}
    />
  );
}

export function Badge({
  tone = "default",
  className,
  ...props
}: React.HTMLAttributes<HTMLSpanElement> & { tone?: "default" | "success" | "danger" | "accent" }) {
  const tones: Record<string, string> = {
    default: "bg-[var(--color-surface-2)] text-[var(--color-muted)]",
    success: "bg-[var(--color-success)]/15 text-[var(--color-success)]",
    danger: "bg-[var(--color-danger)]/15 text-[var(--color-danger)]",
    accent: "bg-[var(--color-accent)]/15 text-[var(--color-accent)]",
  };
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium",
        tones[tone],
        className
      )}
      {...props}
    />
  );
}

export function Spinner({ label }: { label?: string }) {
  return (
    <span className="inline-flex items-center gap-2 text-sm text-[var(--color-muted)]">
      <span className="h-4 w-4 animate-spin rounded-full border-2 border-[var(--color-border)] border-t-[var(--color-primary)]" />
      {label}
    </span>
  );
}
